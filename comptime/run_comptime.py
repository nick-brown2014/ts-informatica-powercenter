"""Run the migrated wf_COMPTIME workflow."""

import csv
import logging
import os
import smtplib
import sys
from contextlib import closing
from dataclasses import dataclass
from email.message import EmailMessage
from itertools import islice
from pathlib import Path

LOG = logging.getLogger(__name__)
FEED_COLUMNS = 12
BATCH_SIZE = 1000
STAGE_INSERT = """
    INSERT INTO comptime_feed_stage (
        field_count, ssn, name, current_acct, current_org, flsa_status,
        comp_time_cur_bal, comp_time_year_earned, pp_end_date, daily_date_earned,
        comp_time_rate, comp_time_hours, comp_time_undef
    ) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13)
"""


@dataclass(frozen=True)
class Settings:
    root: Path
    filename: str
    dsn: str
    user: str
    password: str
    repository_service: str
    smtp_host: str
    smtp_port: int
    sender: str
    recipients: tuple[str, ...]

    @classmethod
    def from_env(cls):
        filename = os.environ["COMPTIME_FILENAME"]
        if Path(filename).name != filename or filename in {"", ".", ".."}:
            raise ValueError("COMPTIME_FILENAME must be a basename")
        recipients = tuple(
            address.strip()
            for address in os.environ["COMPTIME_EMAIL_LIST"].split(",")
            if address.strip()
        )
        if not recipients:
            raise ValueError("COMPTIME_EMAIL_LIST must contain at least one address")
        return cls(
            root=Path(os.environ["COMPTIME_ROOT_DIR"]),
            filename=filename,
            dsn=os.environ["COMPTIME_ORACLE_DSN"],
            user=os.environ["COMPTIME_ORACLE_USER"],
            password=os.environ["COMPTIME_ORACLE_PASSWORD"],
            repository_service=os.environ["COMPTIME_REPOSITORY_SERVICE"],
            smtp_host=os.environ["COMPTIME_SMTP_HOST"],
            smtp_port=int(os.environ.get("COMPTIME_SMTP_PORT", "25")),
            sender=os.environ["COMPTIME_EMAIL_FROM"],
            recipients=recipients,
        )


def feed_rows(path):
    with path.open(encoding="cp1252", newline="") as source:
        for row in csv.reader(source, delimiter=",", quotechar='"', strict=True):
            yield (len(row), *(row + [""] * FEED_COLUMNS)[:FEED_COLUMNS])


def stage_feed(cursor, source):
    with closing(feed_rows(source)) as rows:
        while batch := list(islice(rows, BATCH_SIZE)):
            cursor.executemany(STAGE_INSERT, batch)


def format_completion(repository_service, year, period, count):
    prefix = {"Dev_": "Dev: ", "Test": "Test: ", "Prod": "Prod: "}.get(
        repository_service[:4], ""
    )
    subject = f"{prefix}Comp Time File loaded successfully for Pay Period:  {year}-{period:02d}"
    body = f"Number of Detail Records from Comp Time file\t= {count}"
    return subject, body


def send_completion(settings, subject, body):
    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = ", ".join(settings.recipients)
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        if smtp.send_message(message):
            LOG.warning("SMTP refused some completion recipients; check relay logs")


def run(settings, connect):
    source = settings.root / "data" / "int" / "in" / "COMPTIME" / settings.filename
    LOG.info("Opening Oracle connection")
    with connect(user=settings.user, password=settings.password, dsn=settings.dsn) as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute("ALTER SESSION SET NLS_NUMERIC_CHARACTERS = '.,'")
                cursor.execute("ALTER SESSION SET NLS_CALENDAR = 'GREGORIAN'")
                LOG.info("Resolving current pay period")
                year = cursor.var(int)
                period = cursor.var(int)
                year_period = cursor.var(str, size=10)
                cursor.callproc("comptime_etl.current_pay_period", [year, period, year_period])
                LOG.info("Staging U0287D01 snapshot")
                stage_feed(cursor, source)
                LOG.info("Loading COMP_TIME_DAILY_TBL")
                loaded = cursor.var(int)
                cursor.callproc(
                    "comptime_etl.load_daily",
                    [year.getvalue(), period.getvalue(), year_period.getvalue(), loaded],
                )
                LOG.info("Building COUNTER_TBL entry for %d loaded rows", loaded.getvalue())
                details = cursor.var(int)
                cursor.callproc("comptime_etl.build_counters", [loaded.getvalue(), details])
                period_key = year_period.getvalue()
                subject, body = format_completion(
                    settings.repository_service, year.getvalue(), period.getvalue(), details.getvalue()
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise

    LOG.info("Committed daily rows and counter; archiving U0287D01")
    archive = settings.root / "data" / "archive" / "COMPTIME" / f"u0827d01_P{period_key}.txt"
    try:
        source.replace(archive)
    except OSError as error:
        LOG.warning("Archive did not complete (errno=%s); inspect source and archive before retrying", error.errno)

    LOG.info("Sending completion notification")
    try:
        send_completion(settings, subject, body)
    except (OSError, ValueError) as error:
        LOG.warning("Completion notification failed (%s); data was committed", type(error).__name__)


def main():
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        import oracledb

        run(Settings.from_env(), oracledb.connect)
    except KeyError as error:
        LOG.error("Missing required setting %s", error.args[0])
        return 1
    except Exception as error:
        code = getattr(error.args[0], "full_code", None) if error.args else None
        LOG.error("Workflow failed (%s%s); check the last logged step", type(error).__name__,
                  f", {code}" if code else "")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
