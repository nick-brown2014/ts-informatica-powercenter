"""Create and seed the local HISTDBA.PAY_PERIOD test schema."""

from __future__ import annotations

import datetime as dt
import os
import time
from pathlib import Path

import oracledb


PASSWORD = os.environ.get("ORACLE_PASSWORD", "LocalOnlyPayCalendarPassword1")
DSN = os.environ.get("DB_DSN", "localhost:1521/FREEPDB1")
USER = os.environ.get("DB_USER", "HISTDBA")
SCHEMA_SQL = Path(__file__).parents[1] / "sql" / "schema.sql"


def connect(user: str, password: str, mode: int = oracledb.DEFAULT_AUTH) -> oracledb.Connection:
    return oracledb.connect(user=user, password=password, dsn=DSN, mode=mode)


def create_schema() -> None:
    with connect("SYS", PASSWORD, oracledb.SYSDBA) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"BEGIN EXECUTE IMMEDIATE 'DROP USER {USER} CASCADE'; "
                "EXCEPTION WHEN OTHERS THEN IF SQLCODE != -1918 THEN RAISE; END IF; END;"
            )
            cursor.execute(
                f"CREATE USER {USER} IDENTIFIED BY \"{PASSWORD}\" DEFAULT TABLESPACE USERS"
            )
            cursor.execute(f"GRANT CONNECT, RESOURCE TO {USER}")
            cursor.execute(f"ALTER USER {USER} QUOTA UNLIMITED ON USERS")
            connection.commit()
    with connect(USER, PASSWORD) as connection:
        with connection.cursor() as cursor:
            ddl = SCHEMA_SQL.read_text(encoding="utf-8").replace("HISTDBA.", "")
            cursor.execute(ddl)
            connection.commit()


def seed() -> None:
    start = dt.date(2024, 1, 1)
    rows = []
    for number in range(1, 27):
        period_start = start + dt.timedelta(days=(number - 1) * 14)
        period_end = period_start + dt.timedelta(days=13)
        rows.append(
            (
                number,
                2024,
                period_start,
                period_end,
                number,
                2024,
                period_end,
                "Y" if number == 1 else None,
                None,
                None,
            )
        )
    with connect(USER, PASSWORD) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO PAY_PERIOD
                (PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE, LV_NUM, LV_YEAR,
                 PAY_DTE, CURR_PP_FLAG, HOLIDAY_1, HOLIDAY_2)
                VALUES (:1,:2,:3,:4,:5,:6,:7,:8,:9,:10)""",
                rows,
            )
            connection.commit()


def main() -> None:
    for attempt in range(60):
        try:
            create_schema()
            seed()
            print("Created HISTDBA.PAY_PERIOD and seeded 26 synthetic periods.")
            return
        except oracledb.Error as error:
            if attempt == 59:
                raise
            print(f"Waiting for Oracle ({attempt + 1}/60): {error}")
            time.sleep(5)


if __name__ == "__main__":
    main()
