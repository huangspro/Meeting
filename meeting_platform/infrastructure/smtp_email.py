# Features: Sends verification emails through configured SMTP settings.

"""SMTP email sender."""

import smtplib
import ssl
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
        self._sender: str = sender.strip() or self._username
        self._security: str = security.strip().lower()
        # Match the standard provider behavior when security is not explicit.
        if not self._security:
            self._security = "ssl" if port == 465 else "starttls"

    def send(self, to: str, subject: str, body: str) -> None:
        """Sends one plain-text email.

        Example:
            sender.send("alice@example.com", "Code", "Your code is 123456")
        """

        missing: list[str] = []
        if not self._host:
            missing.append("MEETING_SMTP_HOST")
        if not self._sender:
            missing.append("MEETING_SMTP_FROM")
        if self._username and not self._password:
            missing.append("MEETING_SMTP_PASSWORD")
        if self._password and not self._username:
            missing.append("MEETING_SMTP_USERNAME")
        if missing:
            raise EmailDeliveryError("SMTP 配置缺少：" + "、".join(missing))
        if "@" not in self._sender:
            raise EmailDeliveryError("MEETING_SMTP_FROM 邮箱格式无效。")
        if self._port < 1 or self._port > 65535:
            raise EmailDeliveryError("MEETING_SMTP_PORT 必须在 1-65535 之间。")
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
        except smtplib.SMTPAuthenticationError as error:
            raise EmailDeliveryError(
                "SMTP 登录失败，请检查用户名和密码或邮箱授权码。"
            ) from error
        except ssl.SSLError as error:
            raise EmailDeliveryError(
                "SMTP SSL 连接失败，请检查端口和 MEETING_SMTP_SECURITY。"
            ) from error
        except TimeoutError as error:
            raise EmailDeliveryError(
                "SMTP 连接超时，请检查服务器地址、端口和网络。"
            ) from error
        except smtplib.SMTPConnectError as error:
            raise EmailDeliveryError(
                "无法连接 SMTP 服务器，请检查服务器地址和端口。"
            ) from error
        except (OSError, smtplib.SMTPException) as error:
            raise EmailDeliveryError(
                f"SMTP 发送失败：{type(error).__name__}: {error}"
            ) from error
