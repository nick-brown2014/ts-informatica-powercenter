import contextlib
import importlib
import io
import smtplib
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch


class OracleError(Exception):
    pass


ORACLE = Mock(Error=OracleError)
with patch.dict(sys.modules, {"oracledb": ORACLE}):
    runner = importlib.import_module("run_ehrp2biis_update")

ENV = {
    "EHRP2BIIS_ORACLE_USER": "fixture_user",
    "EHRP2BIIS_ORACLE_PASSWORD": "fixture_password",
    "EHRP2BIIS_ORACLE_DSN": "fixture_db",
    "EHRP2BIIS_SMTP_HOST": "fixture_relay",
    "EHRP2BIIS_MAIL_FROM": "sender@example.test",
    "EHRP2BIIS_MAIL_TO": " first@example.test,second@example.test ",
}


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.stdout = io.StringIO()
        self.stdout_context = contextlib.redirect_stdout(self.stdout)
        self.stdout_context.__enter__()
        self.addCleanup(self.stdout_context.__exit__, None, None, None)
        self.oracle = self.enter_patcher(patch.object(runner, "oracledb", Mock(Error=OracleError)))
        self.smtp = self.enter_patcher(patch.object(runner.smtplib, "SMTP"))
        self.connection = self.oracle.connect.return_value
        self.cursor = self.connection.cursor.return_value = MagicMock()
        self.cursor.__enter__.return_value = self.cursor
        self.counts = [Mock(**{"getvalue.return_value": 2}) for _ in runner.TARGETS]
        self.cursor.var.side_effect = self.counts
        self.relay = self.smtp.return_value.__enter__.return_value
        self.relay.send_message.return_value = {}

    def enter_patcher(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_formats_exported_success_message_and_log_attachment(self):
        message = runner.build_success_email("sender@example.test", ["to@example.test"], "test log\n")
        self.assertEqual(message["Subject"], "s_m_EHRP2BIIS_UPDATE-Succeeded")
        self.assertEqual(message.get_body().get_content(), "\n")
        attachment, = message.iter_attachments()
        self.assertEqual(attachment.get_filename(), "s_m_EHRP2BIIS_UPDATE.log")
        self.assertEqual(attachment.get_content(), "test log\n")

    def test_commits_before_success_email(self):
        self.relay.send_message.side_effect = lambda _: self.connection.commit.assert_called_once()
        self.assertEqual(runner.main(ENV), 0)
        self.oracle.connect.assert_called_once_with(user="fixture_user", password="fixture_password", dsn="fixture_db")
        self.cursor.callproc.assert_called_once_with("NKNIGHT.EHRP2BIIS_UPDATE.RUN_SESSION", self.counts)
        self.connection.rollback.assert_not_called()
        self.connection.close.assert_called_once()
        self.smtp.assert_called_once_with("fixture_relay", 25, timeout=15)
        message = self.relay.send_message.call_args.args[0]
        self.assertEqual(message["To"], "first@example.test, second@example.test")
        attachment, = message.iter_attachments()
        self.assertIn("NWK_ACTION_SECONDARY_TBL: 2 inserted", attachment.get_content())

    def test_oracle_failure_rolls_back_without_sending_mail(self):
        self.cursor.callproc.side_effect = OracleError(Mock(full_code="ORA-01400"))
        self.assertEqual(runner.main(ENV), 1)
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()
        self.connection.close.assert_called_once()
        self.smtp.assert_not_called()
        self.assertIn("ORA-01400", self.stdout.getvalue())

    def test_commit_failure_never_sends_success_email(self):
        self.connection.commit.side_effect = OracleError(Mock(full_code="DPY-4011"))
        self.assertEqual(runner.main(ENV), 1)
        self.connection.rollback.assert_called_once()
        self.smtp.assert_not_called()

    def test_failed_mail_does_not_fail_committed_load(self):
        self.smtp.side_effect = smtplib.SMTPException("fixture")
        self.assertEqual(runner.main(ENV), 0)
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()
        self.assertIn("Success email not sent", self.stdout.getvalue())

    def test_success_without_relay_is_logged(self):
        env = {key: value for key, value in ENV.items() if key != "EHRP2BIIS_SMTP_HOST"}
        self.assertEqual(runner.main(env), 0)
        self.smtp.assert_not_called()
        self.assertIn("SMTP relay not configured", self.stdout.getvalue())
