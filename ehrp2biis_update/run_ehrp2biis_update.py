"""Run the Oracle replacement for wf_EHRP2BIIS_UPDATE."""

from email.message import EmailMessage
import io
import logging
import os
import smtplib
import sys

import oracledb


SESSION = "s_m_EHRP2BIIS_UPDATE"
PROCEDURE = "NKNIGHT.EHRP2BIIS_UPDATE.RUN_SESSION"
SUCCESS_RECIPIENT = "Chingchiuan.Chen@hhs.gov"
TARGETS = ("EHRP_RECS_TRACKING_TBL", "NWK_ACTION_PRIMARY_TBL", "NWK_ACTION_SECONDARY_TBL")
LOGGER = logging.getLogger(SESSION)


def build_success_email(sender, recipients, session_log):
    message = EmailMessage()
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message["Subject"] = f"{SESSION}-Succeeded"
    message.set_content("")
    message.add_attachment(session_log, filename=f"{SESSION}.log")
    return message


def send_success_email(env, session_log):
    host = env.get("EHRP2BIIS_SMTP_HOST")
    if not host:
        LOGGER.info("SMTP relay not configured; success email not sent")
        return
    recipients = [
        address.strip()
        for address in env.get("EHRP2BIIS_MAIL_TO", SUCCESS_RECIPIENT).split(",")
        if address.strip()
    ]
    if not recipients:
        raise ValueError("No success email recipients configured")
    message = build_success_email(env["EHRP2BIIS_MAIL_FROM"], recipients, session_log)
    with smtplib.SMTP(host, int(env.get("EHRP2BIIS_SMTP_PORT", "25")), timeout=15) as relay:
        rejected = relay.send_message(message)
        if rejected:
            LOGGER.warning("SMTP relay rejected %d success email recipient(s)", len(rejected))


def execute_session(env):
    connection = oracledb.connect(
        user=env["EHRP2BIIS_ORACLE_USER"],
        password=env["EHRP2BIIS_ORACLE_PASSWORD"],
        dsn=env["EHRP2BIIS_ORACLE_DSN"],
    )
    try:
        with connection.cursor() as cursor:
            counts = [cursor.var(oracledb.DB_TYPE_NUMBER) for _ in TARGETS]
            cursor.callproc(PROCEDURE, counts)
            rows = [int(count.getvalue()) for count in counts]
        connection.commit()
    except Exception:
        try:
            connection.rollback()
        except Exception as error:
            LOGGER.error("Rollback failed (%s)", type(error).__name__)
        raise
    finally:
        try:
            connection.close()
        except Exception as error:
            LOGGER.warning("Could not close Oracle connection (%s)", type(error).__name__)
    return rows


def main(env=None):
    env = os.environ if env is None else env
    session_log = io.StringIO()
    handlers = [logging.StreamHandler(sys.stdout), logging.StreamHandler(session_log)]
    for handler in handlers:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False

    try:
        LOGGER.info("Starting %s", SESSION)
        try:
            rows = execute_session(env)
        except KeyError as error:
            LOGGER.error("%s failed: missing setting %s", SESSION, error.args[0])
            return 1
        except oracledb.Error as error:
            LOGGER.error("%s failed: %s", SESSION, getattr(error.args[0], "full_code", "Oracle error"))
            return 1
        except Exception as error:
            LOGGER.error("%s failed (%s)", SESSION, type(error).__name__)
            return 1

        for target, count in zip(TARGETS, rows):
            LOGGER.info("%s: %d inserted", target, count)
        LOGGER.info("%s succeeded; committed", SESSION)
        try:
            send_success_email(env, session_log.getvalue())
        except (OSError, KeyError, ValueError) as error:
            LOGGER.warning("Success email not sent (%s); changes are already committed", type(error).__name__)
        return 0
    finally:
        for handler in handlers:
            LOGGER.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    sys.exit(main())
