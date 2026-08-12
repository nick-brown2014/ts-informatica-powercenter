"""Oracle-native replacement for Informatica workflow wf_Pay_Calendar."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path
from typing import Optional

import oracledb

try:
    from .notifier import Notifier, StdoutNotifier, parse_recipients
except ImportError:
    from notifier import Notifier, StdoutNotifier, parse_recipients


SQL_DIR = Path(__file__).with_name("sql")


class PayCalendarError(RuntimeError):
    """A business-rule failure that must leave the table unchanged."""


def _sql(name: str) -> str:
    return (SQL_DIR / name).read_text(encoding="utf-8")


def _numeric_param(value: Optional[str], max_value: int) -> Optional[int]:
    if value is None or not re.fullmatch(r"\d+", value.strip()):
        return None
    result = int(value.strip())
    return result if 0 <= result <= max_value else None


def environment_prefix(environment: Optional[str]) -> str:
    value = environment or ""
    if value.startswith("Dev_"):
        return "Dev: "
    if value.startswith("Test"):
        return "Test: "
    if value.startswith("Prod"):
        return "Prod: "
    return ""


def format_message(row: tuple, environment: Optional[str]) -> tuple[str, str]:
    pp_num, pp_end_year, start_date, end_date = row
    number = f"{int(pp_num):02d}"
    subject = (
        f"{environment_prefix(environment)}Pay Calendar Process Completed Successfully "
        f"for: {int(pp_end_year)}-{number}"
    )
    body = (
        f"Current Pay Period = {number}\n"
        f"Begin Date         = {start_date:%m/%d/%Y}\n"
        f"End Date           = {end_date:%m/%d/%Y}"
    )
    return subject, body


def _connection() -> oracledb.Connection:
    required = ("DB_USER", "DB_PASSWORD", "DB_DSN")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise PayCalendarError(f"Missing connection environment variable(s): {', '.join(missing)}")
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=os.environ["DB_DSN"],
    )


def run(
    pp_num: Optional[str] = None,
    pp_end_year: Optional[str] = None,
    as_of: Optional[dt.date] = None,
    environment: Optional[str] = None,
    recipients: Optional[list[str]] = None,
    notifier: Optional[Notifier] = None,
) -> tuple[str, str]:
    """Perform reset, choose, set, verify and commit as one transaction.

    Unlike the four-session PowerCenter flow, reset and set remain atomic:
    verification happens before commit and every business-rule failure rolls
    back the reset as well as the attempted set.
    """
    as_of = as_of or dt.date.today()
    if isinstance(as_of, dt.datetime):
        as_of = as_of.date()
    notifier = notifier or StdoutNotifier()
    recipients = recipients or []
    chosen = None
    try:
        with _connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(_sql("reset_current.sql"))
                requested_num = _numeric_param(pp_num, 99)
                requested_year = _numeric_param(pp_end_year, 9999)
                if requested_num is not None and requested_year is not None:
                    cursor.execute(
                        _sql("select_target.sql"),
                        pp_num=requested_num,
                        pp_end_year=requested_year,
                    )
                    chosen = cursor.fetchone()
                if chosen is None:
                    cursor.execute(_sql("select_by_date.sql"), as_of_date=as_of)
                    chosen = cursor.fetchone()
                if chosen is None:
                    raise PayCalendarError(f"No pay period matches as-of date {as_of:%Y-%m-%d}")
                cursor.execute(
                    _sql("set_current.sql"), pp_num=chosen[0], pp_end_year=chosen[1]
                )
                cursor.execute(_sql("verify_current.sql"))
                count = cursor.fetchone()[0]
                if count != 1:
                    raise PayCalendarError(f"Expected exactly one current pay period; found {count}")
                cursor.execute(_sql("current_period.sql"))
                current = cursor.fetchone()
                subject, body = format_message(current, environment)
            connection.commit()
        notifier.notify(recipients, subject, body)
        return subject, body
    except Exception as error:
        if not isinstance(error, PayCalendarError):
            error = PayCalendarError(str(error))
        notifier.notify(
            recipients,
            "Error Resetting Pay Period",
            str(error),
            failure=True,
        )
        raise error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pp-num")
    parser.add_argument("--pp-end-year")
    parser.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--environment", default=os.environ.get("PAY_CALENDAR_ENVIRONMENT", ""))
    parser.add_argument(
        "--recipients",
        default=os.environ.get("WF_PAY_CALENDAR_EMAIL_LIST", ""),
        help="Comma- or semicolon-separated addresses",
    )
    args = parser.parse_args()
    try:
        run(
            args.pp_num,
            args.pp_end_year,
            args.as_of,
            args.environment,
            parse_recipients(args.recipients),
        )
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
