#!/usr/bin/env python3
"""Oracle-native replacement for the PowerCenter workflow wf_Pay_Calendar.

Runs the four steps of the workflow in order against PAY_PERIOD and emails the result:

    Start
      -> s_Pay_Calendar_Reset_Pay_Calendar   (sql/01_reset_current.sql)
      -> s_Pay_Calendar_Set_Pay_Calendar     (sql/02_set_current_by_param.sql | sql/02_set_current_by_date.sql)
      -> s_Pay_Calendar_Verify_Pay_Calendar  (sql/03_verify_current.sql)
      -> s_Pay_Calendar_Build_Message        (sql/04_build_message.sql)
      -> Email_Pay_Calendar

Configuration comes from environment variables, optionally seeded from an INI file
(see README.md). See README.md for the full mapping to the original objects.
"""

from __future__ import annotations

import argparse
import configparser
import logging
import os
import smtplib
import sys
from dataclasses import dataclass
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Optional, Sequence

import oracledb

SQL_DIR = Path(__file__).resolve().parent / "sql"

# Failure email subjects of the on_failure_mail tasks, keyed by workflow step.
FAILURE_SUBJECTS = {
    "reset": "Error Resetting Pay Period",
    "set": "Error Setting Pay Period",
    "verify": "Error Verifying Pay Period",
}

NO_PAY_PERIOD = "!!!! There is no pay period set."
MULTIPLE_PAY_PERIODS = "!!!! There are more than one pay periods set to current."

log = logging.getLogger("pay_calendar")


class PayCalendarError(Exception):
    """Raised when a step fails; carries the workflow step whose failure mail applies."""

    def __init__(self, step: str, message: str) -> None:
        super().__init__(message)
        self.step = step


@dataclass(frozen=True)
class Config:
    dsn: str
    user: str
    password: str
    smtp_host: str
    smtp_port: int
    mail_from: str
    email_list: Sequence[str]
    pp_num: Optional[int]
    pp_end_year: Optional[int]
    env_prefix: str


def _int_or_none(value: Optional[str]) -> Optional[int]:
    """Mirror IS_NUMBER()/TO_DECIMAL() handling of $$PP_NUM and $$PP_END_YEAR."""
    if value is None or value.strip() == "":
        return None
    try:
        return int(value.strip())
    except ValueError:
        return None


def load_config(config_file: Optional[str]) -> Config:
    values = dict(os.environ)
    if config_file:
        parser = configparser.ConfigParser()
        if not parser.read(config_file):
            raise PayCalendarError("reset", f"Config file not readable: {config_file}")
        if parser.has_section("pay_calendar"):
            # Environment wins over the file so scheduled runs can override parameters.
            for key, value in parser.items("pay_calendar"):
                values.setdefault(key.upper(), value)

    missing = [
        name
        for name in ("ORACLE_DSN", "ORACLE_USER", "ORACLE_PASSWORD", "SMTP_HOST", "PAY_CALENDAR_EMAIL_LIST")
        if not values.get(name)
    ]
    if missing:
        raise PayCalendarError("reset", f"Missing required configuration: {', '.join(missing)}")

    recipients = [addr.strip() for addr in values["PAY_CALENDAR_EMAIL_LIST"].replace(";", ",").split(",")]
    recipients = [addr for addr in recipients if addr]
    if not recipients:
        raise PayCalendarError("reset", "PAY_CALENDAR_EMAIL_LIST contains no addresses")

    return Config(
        dsn=values["ORACLE_DSN"],
        user=values["ORACLE_USER"],
        password=values["ORACLE_PASSWORD"],
        smtp_host=values["SMTP_HOST"],
        smtp_port=int(values.get("SMTP_PORT", "25")),
        mail_from=values.get("MAIL_FROM", "pay_calendar@localhost"),
        email_list=recipients,
        pp_num=_int_or_none(values.get("PP_NUM")),
        pp_end_year=_int_or_none(values.get("PP_END_YEAR")),
        env_prefix=values.get("PAY_CALENDAR_ENV_PREFIX", ""),
    )


def read_sql(name: str) -> str:
    return (SQL_DIR / name).read_text().strip().rstrip(";")


def send_mail(config: Config, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = config.mail_from
    message["To"] = ", ".join(config.email_list)
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(config.smtp_host, config.smtp_port) as smtp:
        smtp.send_message(message)
    log.info("Sent email %r to %s", subject, ", ".join(config.email_list))


def send_failure_mail(config: Config, step: str, error: str, started_at: datetime) -> None:
    subject = FAILURE_SUBJECTS[step]
    body = (
        "Session completed with errors.\n"
        f"Session name: {step}\n"
        f"Session start time: {started_at:%m/%d/%Y %H:%M:%S}\n"
        f"Session completion time: {datetime.now():%m/%d/%Y %H:%M:%S}\n"
        "\n"
        f"{error}\n"
    )
    try:
        send_mail(config, subject, body)
    except Exception:
        log.exception("Could not send failure email %r", subject)


def reset_current(cursor: oracledb.Cursor) -> None:
    cursor.execute(read_sql("01_reset_current.sql"))
    log.info("Reset step cleared CURR_PP_FLAG on %d row(s)", cursor.rowcount)


def set_current(cursor: oracledb.Cursor, config: Config, run_date: date) -> None:
    if config.pp_num is not None and config.pp_end_year is not None:
        log.info("Using parameter path: PP_NUM=%d, PP_END_YEAR=%d", config.pp_num, config.pp_end_year)
        cursor.execute(
            read_sql("02_set_current_by_param.sql"),
            pp_num=config.pp_num,
            pp_end_year=config.pp_end_year,
        )
    else:
        log.info("Using date path: run date %s", run_date.isoformat())
        cursor.execute(read_sql("02_set_current_by_date.sql"), run_date=run_date)
    log.info("Set step marked %d row(s) current", cursor.rowcount)


def verify_current(cursor: oracledb.Cursor) -> None:
    cursor.execute(read_sql("03_verify_current.sql"))
    (count_current,) = cursor.fetchone()
    count_current = int(count_current or 0)
    log.info("Verify step found %d row(s) with CURR_PP_FLAG = 'Y'", count_current)
    if count_current == 1:
        return
    raise PayCalendarError("verify", NO_PAY_PERIOD if count_current == 0 else MULTIPLE_PAY_PERIODS)


def build_message(cursor: oracledb.Cursor, config: Config) -> tuple[str, str]:
    cursor.execute(read_sql("04_build_message.sql"))
    row = cursor.fetchone()
    if row is None:
        raise PayCalendarError("verify", NO_PAY_PERIOD)
    pp_num, pp_end_year, pp_start_dte, pp_end_dte = row

    v_pp_num = f"{int(pp_num):02d}" if int(pp_num) < 10 else str(int(pp_num))
    subject = (
        f"{config.env_prefix}Pay Calendar Process Completed Successfully for: "
        f"{int(pp_end_year)}-{v_pp_num}"
    )
    body = "\n".join(
        (
            f"Current Pay Period = {v_pp_num}",
            f"Begin Date         = {pp_start_dte:%m/%d/%Y}",
            f"End Date           = {pp_end_dte:%m/%d/%Y}",
        )
    )
    return subject, body


def run(config: Config) -> None:
    started_at = datetime.now()
    step = "reset"
    with oracledb.connect(user=config.user, password=config.password, dsn=config.dsn) as connection:
        cursor = connection.cursor()
        try:
            reset_current(cursor)
            step = "set"
            set_current(cursor, config, started_at.date())
            step = "verify"
            verify_current(cursor)
        except PayCalendarError as error:
            connection.rollback()
            send_failure_mail(config, error.step, str(error), started_at)
            raise
        except Exception as error:
            connection.rollback()
            send_failure_mail(config, step, str(error), started_at)
            raise PayCalendarError(step, str(error)) from error
        connection.commit()
        subject, body = build_message(cursor, config)
    send_mail(config, subject, body)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run the pay calendar process (replaces wf_Pay_Calendar).")
    parser.add_argument(
        "--config",
        default=os.environ.get("PAY_CALENDAR_CONFIG"),
        help="Optional INI file with a [pay_calendar] section; environment variables take precedence.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = load_config(args.config)
        run(config)
    except PayCalendarError as error:
        log.error("%s", error)
        return 1
    log.info("Pay calendar process completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
