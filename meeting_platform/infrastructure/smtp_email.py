# Features: Sends verification emails through configured SMTP settings.

"""SMTP email sender."""

import smtplib
from email.message import EmailMessage

from meeting_platform.application.ports import EmailSender
from meeting_platform.domain.errors import EmailDeliveryError


class SmtpEmailSender(EmailSender):
    """Sends plain-text emails with Python's built-in SMTP client."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        security: str,
    ) -> None:
        """Stores SMTP settings from the application environment."""

        self._host: str = host.strip()
        self._port: int = port
        self._username: str = username.strip()
        self._password: str = password
        self._sender: str = sender.strip()
        self._security: str = security.strip().lower() or "starttls"

    def send(self, to: str, subject: str, body: str) -> None:
        """Sends one plain-text email.

        Example:
            sender.send("alice@example.com", "Code", "Your code is 123456")
        """

        if not self._host or not self._sender:
            raise EmailDeliveryError("SMTP 尚未配置，请设置环境变量。")
        if self._security not in {"starttls", "ssl", "none"}:
            raise EmailDeliveryError("SMTP_SECURITY 配置无效。")
        # Build a plain-text message from the environment-backed sender.
        message: EmailMessage = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        try:
            # Choose implicit SSL or a standard SMTP connection.
            if self._security == "ssl":
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    self._host, self._port, timeout=10
                )
            else:
                server = smtplib.SMTP(self._host, self._port, timeout=10)
            with server:
                # Upgrade the plain connection when STARTTLS is configured.
                if self._security == "starttls":
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                # Authenticate only when SMTP credentials were provided.
                if self._username:
                    server.login(self._username, self._password)
                server.send_message(message)
        # Convert delivery failures into a user-facing domain error.
        except (OSError, smtplib.SMTPException) as error:
            raise EmailDeliveryError("验证码邮件发送失败，请稍后再试。") from error
