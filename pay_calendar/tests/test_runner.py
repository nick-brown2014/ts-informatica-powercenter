from __future__ import annotations

import datetime as dt
import os
import unittest

import oracledb

from pay_calendar.notifier import Notifier
from pay_calendar.runner import PayCalendarError, run


class CaptureNotifier(Notifier):
    def __init__(self):
        self.messages = []

    def notify(self, recipients, subject, body, failure=False):
        self.messages.append((list(recipients), subject, body, failure))


def query_flags():
    with oracledb.connect(
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], dsn=os.environ["DB_DSN"]
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT PP_NUM, CURR_PP_FLAG FROM HISTDBA.PAY_PERIOD "
                "WHERE CURR_PP_FLAG = 'Y' ORDER BY PP_NUM"
            )
            return cursor.fetchall()


def reset_seed(current_numbers=()):
    with oracledb.connect(
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], dsn=os.environ["DB_DSN"]
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE HISTDBA.PAY_PERIOD SET CURR_PP_FLAG = NULL")
            for number in current_numbers:
                cursor.execute(
                    "UPDATE HISTDBA.PAY_PERIOD SET CURR_PP_FLAG = 'Y' "
                    "WHERE PP_NUM = :1 AND PP_END_YEAR = 2024",
                    [number],
                )
            connection.commit()


class PayCalendarTests(unittest.TestCase):
    def test_happy_path_and_exact_single_digit_messages(self):
        reset_seed(())
        notifier = CaptureNotifier()
        subject, body = run(as_of=dt.date(2024, 1, 10), environment="Dev_repo", notifier=notifier)
        self.assertEqual(subject, "Dev: Pay Calendar Process Completed Successfully for: 2024-01")
        self.assertEqual(
            body,
            "Current Pay Period = 01\n"
            "Begin Date         = 01/01/2024\n"
            "End Date           = 01/14/2024",
        )
        self.assertEqual(query_flags(), [(1, "Y")])
        self.assertFalse(notifier.messages[0][3])

    def test_double_digit_and_each_environment_prefix(self):
        expected = {"Dev_repo": "Dev: ", "Test_repo": "Test: ", "Prod_repo": "Prod: ", "Other": ""}
        for environment, prefix in expected.items():
            reset_seed(())
            subject, body = run(as_of=dt.date(2024, 5, 10), environment=environment)
            self.assertEqual(
                subject, f"{prefix}Pay Calendar Process Completed Successfully for: 2024-10"
            )
            self.assertEqual(
                body,
                "Current Pay Period = 10\n"
                "Begin Date         = 05/06/2024\n"
                "End Date           = 05/19/2024",
            )

    def test_existing_override_wins_over_run_date(self):
        reset_seed(())
        run(pp_num="2", pp_end_year="2024", as_of=dt.date(2024, 5, 1))
        self.assertEqual(query_flags(), [(2, "Y")])

    def test_final_day_boundary_is_inclusive(self):
        reset_seed(())
        run(as_of=dt.date(2024, 1, 14))
        self.assertEqual(query_flags(), [(1, "Y")])

    def test_missing_override_falls_back_to_run_date(self):
        for pp_num, year in [("99", "2024"), ("abc", "2024"), ("", "2024"), (None, None)]:
            reset_seed(())
            run(pp_num=pp_num, pp_end_year=year, as_of=dt.date(2024, 5, 10))
            self.assertEqual(query_flags(), [(10, "Y")])

    def test_zero_and_two_current_rows_are_replaced_atomically(self):
        for initial in [(), (3, 4)]:
            reset_seed(initial)
            run(as_of=dt.date(2024, 3, 1))
            self.assertEqual(query_flags(), [(5, "Y")])

    def test_outside_window_rolls_back_reset(self):
        reset_seed((3,))
        notifier = CaptureNotifier()
        with self.assertRaises(PayCalendarError):
            run(as_of=dt.date(2026, 1, 1), notifier=notifier)
        self.assertEqual(query_flags(), [(3, "Y")])
        self.assertTrue(notifier.messages[0][3])
        self.assertEqual(notifier.messages[0][1], "Error Resetting Pay Period")


if __name__ == "__main__":
    unittest.main()
