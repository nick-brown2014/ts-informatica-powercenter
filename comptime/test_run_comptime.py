import smtplib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from run_comptime import STAGE_INSERT, Settings, format_completion, run, send_completion


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.settings = Settings(
            self.root, "feed.csv", "unused", "unused", "unused", "Test_PC",
            "unused", 25, "etl@example.test", ("ops@example.test",),
        )
        self.source = self.root / "data/int/in/COMPTIME/feed.csv"
        self.archive = self.root / "data/archive/COMPTIME/u0827d01_P202607.txt"
        self.source.parent.mkdir(parents=True)
        self.archive.parent.mkdir(parents=True)
        self.fixture = (
            'HEADER\r\n'
            '000000001,"Zoë, ""Z"" € ",001234,,*,10.25,2026,20260404,20260401,1.75,-2.5,0\r\n'
            'TRAILER,1\r\n'
        ).encode("cp1252")
        self.source.write_bytes(self.fixture)
        self.events = []
        self.connection = MagicMock()
        self.connection.__enter__.return_value = self.connection
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.cursor.var.side_effect = lambda *a, **k: MagicMock()
        self.cursor.callproc.side_effect = self.callproc
        self.cursor.executemany.side_effect = lambda *args: self.events.append("stage")
        self.connection.commit.side_effect = self.commit
        self.connection.rollback.side_effect = lambda: self.events.append("rollback")

    def commit(self):
        self.assertTrue(self.source.is_file())
        self.assertFalse(self.archive.exists())
        self.events.append("commit")

    def callproc(self, procedure, args):
        self.events.append(procedure.rsplit(".", 1)[-1])
        if procedure.endswith(".current_pay_period"):
            for var, value in zip(args, (2026, 7, "202607")):
                var.getvalue.return_value = value
        elif procedure.endswith(".load_daily"):
            self.assertEqual(args[:3], [2026, 7, "202607"])
            self.assertTrue(self.source.is_file())
            args[3].getvalue.return_value = 1
        elif procedure.endswith(".build_counters"):
            self.assertEqual(args[0], 1)
            self.assertTrue(self.source.is_file())
            self.assertFalse(self.archive.exists())
            args[1].getvalue.return_value = 1

    def run_workflow(self):
        run(self.settings, lambda **kwargs: self.connection)

    @patch("run_comptime.send_completion")
    def test_snapshot_counters_commit_archive_then_email(self, send):
        def mail(*args):
            self.events.append("email")
            self.assertFalse(self.source.exists())
            self.assertEqual(self.archive.read_bytes(), self.fixture)

        send.side_effect = mail
        self.run_workflow()
        self.assertEqual(
            self.events, ["current_pay_period", "stage", "load_daily", "build_counters", "commit", "email"]
        )
        self.cursor.executemany.assert_called_once_with(
            STAGE_INSERT,
            [(1, "HEADER", *("",) * 11),
             (12, "000000001", 'Zoë, "Z" € ', "001234", "", "*", "10.25",
              "2026", "20260404", "20260401", "1.75", "-2.5", "0"),
             (2, "TRAILER", "1", *("",) * 10)],
        )
        send.assert_called_once_with(
            self.settings,
            "Test: Comp Time File loaded successfully for Pay Period:  2026-07",
            "Number of Detail Records from Comp Time file\t= 1",
        )

    @patch("run_comptime.send_completion")
    def test_counter_failure_rolls_back_without_archive_or_email(self, send):
        def fail_counters(procedure, args):
            self.callproc(procedure, args)
            if procedure.endswith(".build_counters"):
                raise RuntimeError("synthetic Oracle validation failure")

        self.cursor.callproc.side_effect = fail_counters
        with self.assertRaises(RuntimeError):
            self.run_workflow()
        self.assertEqual(
            self.events, ["current_pay_period", "stage", "load_daily", "build_counters", "rollback"]
        )
        self.assertEqual(self.source.read_bytes(), self.fixture)
        self.assertFalse(self.archive.exists())
        send.assert_not_called()

    @patch("run_comptime.send_completion")
    def test_archive_failure_does_not_suppress_completion(self, send):
        self.archive.parent.rmdir()
        with self.assertLogs("run_comptime", level="WARNING") as logs:
            self.run_workflow()
        self.assertIn("Archive did not complete", logs.output[0])
        self.connection.commit.assert_called_once()
        send.assert_called_once()
        self.assertEqual(self.source.read_bytes(), self.fixture)

    @patch("run_comptime.send_completion", side_effect=smtplib.SMTPException("relay rejected"))
    def test_smtp_failure_does_not_undo_successful_load(self, send):
        with self.assertLogs("run_comptime", level="WARNING") as logs:
            self.run_workflow()
        self.assertIn("Completion notification failed", logs.output[0])
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()
        self.assertEqual(self.archive.read_bytes(), self.fixture)

    @patch("run_comptime.smtplib.SMTP")
    def test_message_layout(self, smtp):
        smtp_context = smtp.return_value.__enter__.return_value
        smtp_context.send_message.return_value = {}
        for service, prefix in (("Dev_PC", "Dev: "), ("Test_PC", "Test: "),
                                ("Prod_PC", "Prod: "), ("Other", "")):
            with self.subTest(service=service):
                subject, body = format_completion(service, 2026, 12, 42)
                self.assertEqual(
                    subject, f"{prefix}Comp Time File loaded successfully for Pay Period:  2026-12"
                )
                self.assertEqual(body, "Number of Detail Records from Comp Time file\t= 42")
        send_completion(self.settings, subject, body)
        message = smtp_context.send_message.call_args.args[0]
        self.assertEqual(message["Subject"], subject)
        self.assertEqual(message["From"], self.settings.sender)
        self.assertEqual(message["To"], ", ".join(self.settings.recipients))
        self.assertEqual(message.get_content(), body + "\n")


if __name__ == "__main__":
    unittest.main()
