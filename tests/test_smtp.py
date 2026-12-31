# Features: Tests SMTP connection modes, defaults, and error messages.

"""SMTP email sender tests."""

import smtplib
import unittest
from email.message import EmailMessage
from unittest.mock import MagicMock, patch

from meeting_platform.domain.errors import EmailDeliveryError
from meeting_platform.infrastructure.smtp_email import SmtpEmailSender


class SmtpEmailSenderTests(unittest.TestCase):
    """Checks SMTP setup without connecting to a real server."""

    @patch("meeting_platform.infrastructure.smtp_email.smtplib.SMTP_SSL")
    def test_port_465_uses_ssl_and_username_as_sender(
        self, smtp_ssl: MagicMock
    ) -> None:
        """Uses implicit SSL for port 465 when security is omitted."""

        print("[test_smtp] port 465 SSL defaults")
        server: MagicMock = smtp_ssl.return_value
        sender: SmtpEmailSender = SmtpEmailSender(
            "smtp.example.com",
            465,
            "user@example.com",
            "secret",
            "",
            "",
        )
        sender.send("to@example.com", "Subject", "Body")
        smtp_ssl.assert_called_once_with("smtp.example.com", 465, timeout=10)
        server.login.assert_called_once_with("user@example.com", "secret")
        message: EmailMessage = server.send_message.call_args.args[0]
        self.assertEqual(message["From"], "user@example.com")

    @patch("meeting_platform.infrastructure.smtp_email.smtplib.SMTP")
    def test_port_587_uses_starttls(self, smtp: MagicMock) -> None:
        """Uses STARTTLS for a standard SMTP connection."""

        print("[test_smtp] port 587 STARTTLS")
        server: MagicMock = smtp.return_value
        sender: SmtpEmailSender = SmtpEmailSender(
            "smtp.example.com",
            587,
            "user@example.com",
            "secret",
            "sender@example.com",
            "",
        )
        sender.send("to@example.com", "Subject", "Body")
        smtp.assert_called_once_with("smtp.example.com", 587, timeout=10)
        server.starttls.assert_called_once_with()
        self.assertEqual(server.ehlo.call_count, 2)

    def test_missing_config_lists_environment_variables(self) -> None:
        """Reports the exact missing SMTP variables."""

        print("[test_smtp] missing configuration")
        sender: SmtpEmailSender = SmtpEmailSender("", 587, "", "", "", "")
        with self.assertRaisesRegex(
            EmailDeliveryError, "MEETING_SMTP_HOST"
        ):
            sender.send("to@example.com", "Subject", "Body")

    @patch("meeting_platform.infrastructure.smtp_email.smtplib.SMTP")
    def test_authentication_failure_has_clear_message(
        self, smtp: MagicMock
    ) -> None:
        """Explains SMTP username, password, and authorization-code errors."""

        print("[test_smtp] authentication failure")
        server: MagicMock = smtp.return_value
        server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"denied")
        sender: SmtpEmailSender = SmtpEmailSender(
            "smtp.example.com",
            587,
            "user@example.com",
            "secret",
            "sender@example.com",
            "starttls",
        )
        with self.assertRaisesRegex(EmailDeliveryError, "授权码"):
            sender.send("to@example.com", "Subject", "Body")
