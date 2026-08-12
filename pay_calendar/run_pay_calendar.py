#!/usr/bin/env python3
"""Thin runner for the pay calendar process (replaces wf_Pay_Calendar).

All data logic lives in the PAY_CALENDAR PL/SQL package (pay_calendar.sql).
This script only opens the connection, controls the transaction, passes the
optional parameters through and sends the notification email.

Required environment variables:
    PAY_CALENDAR_DB_USER        Oracle user
    PAY_CALENDAR_DB_PASSWORD    Oracle password
    PAY_CALENDAR_DB_DSN         Oracle DSN, e.g. host:1521/service_name
    PAY_CALENDAR_EMAIL_LIST     Comma separated recipients ($$WF_PAY_CALENDAR_EMAIL_LIST)
    PAY_CALENDAR_EMAIL_FROM     Envelope/From address
    PAY_CALENDAR_SMTP_HOST      SMTP relay host

Optional environment variables:
    PAY_CALENDAR_SMTP_PORT      SMTP port (default 25)
    PAY_CALENDAR_ENV            Environment label used in the subject (default "Prod")

Usage:
    python run_pay_calendar.py [--pp-num 17] [--pp-end-year 2019]
"""

import argparse
import logging
import os
import smtplib
import sys
from email.message import EmailMessage

import oracledb

LOG = logging.getLogger("pay_calendar")

SUCCESS_SUBJECT = "{env}: Pay Calendar Process Completed Successfully for: {year}-{pp_num}"
FAILURE_SUBJECT = "{env}: Error Setting Pay Period"


def env_or_die(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit("Missing required environment variable %s" % name)
    return value


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Set the current pay period and notify.")
    parser.add_argument("--pp-num", type=int, default=None, help="Pay period number ($$PP_NUM)")
    parser.add_argument(
        "--pp-end-year", type=int, default=None, help="Pay period end year ($$PP_END_YEAR)"
    )
    return parser.parse_args(argv)


def send_email(subject, body):
    recipients = [addr.strip() for addr in env_or_die("PAY_CALENDAR_EMAIL_LIST").split(",")]
    recipients = [addr for addr in recipients if addr]

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = env_or_die("PAY_CALENDAR_EMAIL_FROM")
    message["To"] = ", ".join(recipients)
    message.set_content(body)

    host = env_or_die("PAY_CALENDAR_SMTP_HOST")
    port = int(os.environ.get("PAY_CALENDAR_SMTP_PORT", "25"))

    LOG.info("Sending mail to %s via %s:%s", ", ".join(recipients), host, port)
    with smtplib.SMTP(host, port) as smtp:
        smtp.send_message(message)


def build_message(pp_num, pp_end_year, pp_start_dte, pp_end_dte, environment):
    padded_pp_num = "%02d" % int(pp_num)
    subject = SUCCESS_SUBJECT.format(env=environment, year=int(pp_end_year), pp_num=padded_pp_num)
    body = "\n".join(
        [
            "Current Pay Period = %s" % padded_pp_num,
            "Begin Date         = %s" % pp_start_dte.strftime("%m/%d/%Y"),
            "End Date           = %s" % pp_end_dte.strftime("%m/%d/%Y"),
        ]
    )
    return subject, body


def run(connection, pp_num, pp_end_year, environment):
    cursor = connection.cursor()

    rows_reset = cursor.var(oracledb.NUMBER)
    cursor.callproc("pay_calendar.reset_current", [rows_reset])
    LOG.info("Reset %s row(s) with CURR_PP_FLAG = 'Y'", int(rows_reset.getvalue() or 0))

    source = cursor.var(str)
    rows_set = cursor.var(oracledb.NUMBER)
    cursor.callproc("pay_calendar.set_current", [pp_num, pp_end_year, source, rows_set])
    LOG.info(
        "Set %s row(s) current using the %s path",
        int(rows_set.getvalue() or 0),
        source.getvalue(),
    )

    cursor.callproc("pay_calendar.verify_current")
    LOG.info("Verified exactly one current pay period")

    out_pp_num = cursor.var(oracledb.NUMBER)
    out_pp_end_year = cursor.var(oracledb.NUMBER)
    out_pp_start_dte = cursor.var(oracledb.DATETIME)
    out_pp_end_dte = cursor.var(oracledb.DATETIME)
    out_pay_dte = cursor.var(oracledb.DATETIME)
    cursor.callproc(
        "pay_calendar.get_current",
        [out_pp_num, out_pp_end_year, out_pp_start_dte, out_pp_end_dte, out_pay_dte],
    )

    return build_message(
        out_pp_num.getvalue(),
        out_pp_end_year.getvalue(),
        out_pp_start_dte.getvalue(),
        out_pp_end_dte.getvalue(),
        environment,
    )


def main(argv=None):
    logging.basicConfig(
        stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    args = parse_args(argv)
    environment = os.environ.get("PAY_CALENDAR_ENV", "Prod")

    user = env_or_die("PAY_CALENDAR_DB_USER")
    password = env_or_die("PAY_CALENDAR_DB_PASSWORD")
    dsn = env_or_die("PAY_CALENDAR_DB_DSN")

    try:
        with oracledb.connect(user=user, password=password, dsn=dsn) as connection:
            LOG.info("Connected to %s as %s", dsn, user)
            try:
                subject, body = run(connection, args.pp_num, args.pp_end_year, environment)
            except Exception:
                connection.rollback()
                LOG.exception("Pay calendar run failed; transaction rolled back")
                raise
            connection.commit()
            LOG.info("Committed pay calendar changes")
    except Exception as exc:  # noqa: BLE001 - mirrors on_failure_mail for any failure
        try:
            send_email(
                FAILURE_SUBJECT.format(env=environment),
                "The pay calendar process completed with errors.\n\n%s: %s" % (type(exc).__name__, exc),
            )
        except Exception:
            LOG.exception("Could not send the failure notification")
        return 1

    LOG.info("Subject: %s", subject)
    LOG.info("Body:\n%s", body)
    try:
        send_email(subject, body)
    except Exception:
        LOG.exception("Pay period was set but the notification could not be sent")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
