# Features: Sends and verifies expiring one-time email codes.

"""Email verification code service."""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from meeting_platform.application.ports import EmailSender, PasswordHasher
from meeting_platform.domain.entities import VerificationCode
from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.errors import ConflictError, ValidationError
from meeting_platform.domain.repositories import VerificationCodeRepository


class VerificationCodeService:
    """Creates, sends, and checks one-time email codes."""

    EXPIRE_MINUTES: int = 10
    RESEND_SECONDS: int = 60

    def __init__(
        self,
        codes: VerificationCodeRepository,
        hasher: PasswordHasher,
        sender: EmailSender,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Stores code dependencies and an optional test clock."""

        self._codes: VerificationCodeRepository = codes
        self._hasher: PasswordHasher = hasher
        self._sender: EmailSender = sender
        self._clock: Callable[[], datetime] = clock or self._current_time

    def send_code(self, email: str, purpose: VerificationPurpose) -> None:
        """Sends a new six-digit code when the resend delay has passed.

        Example:
            service.send_code("alice@example.com", VerificationPurpose.REGISTER)
        """

        clean_email: str = email.strip().casefold()
        now: datetime = self._clock()
        previous: VerificationCode | None = self._latest(clean_email, purpose)
        # Limit resends for each email and purpose to one per minute.
        if previous is not None:
            created_at: datetime = datetime.fromisoformat(previous.created_at)
            if (now - created_at).total_seconds() < self.RESEND_SECONDS:
                raise ConflictError("请等待 1 分钟后再重新发送验证码。")
        # Use a zero-padded six-digit code with a fixed expiry window.
        code: str = f"{secrets.randbelow(1_000_000):06d}"
        created_at_text: str = now.isoformat()
        expires_at_text: str = (
            now + timedelta(minutes=self.EXPIRE_MINUTES)
        ).isoformat()
        subject: str
        body: str
        if purpose is VerificationPurpose.REGISTER:
            subject = "注册邮箱验证码"
            body = f"你的注册验证码是 {code}，10 分钟内有效。"
        else:
            subject = "重置密码验证码"
            body = f"你的密码重置验证码是 {code}，10 分钟内有效。"
        # Send first so a failed email does not start the resend cooldown.
        self._sender.send(clean_email, subject, body)
        record: VerificationCode = VerificationCode.create(
            email=clean_email,
            purpose=purpose,
            # Store only the salted code hash and timing metadata.
            code_hash=self._hasher.hash(code),
            created_at=created_at_text,
            expires_at=expires_at_text,
        )
        self._codes.save(record)

    def verify_code(
        self,
        email: str,
        purpose: VerificationPurpose,
        code: str,
    ) -> VerificationCode:
        """Checks a code once and marks it as used."""

        clean_email: str = email.strip().casefold()
        clean_code: str = code.strip()
        record: VerificationCode | None = self._latest(clean_email, purpose)
        # Missing and previously accepted codes are both invalid.
        if record is None or record.used_at is not None:
            raise ValidationError("验证码不存在或已使用。")
        now: datetime = self._clock()
        # Reject the code as soon as its ten-minute window ends.
        if now >= datetime.fromisoformat(record.expires_at):
            raise ValidationError("验证码已过期，请重新发送。")
        if not self._hasher.verify(clean_code, record.code_hash):
            raise ValidationError("验证码错误。")
        # Mark accepted codes so they cannot be replayed.
        record.used_at = now.isoformat()
        self._codes.save(record)
        return record

    def _latest(
        self,
        email: str,
        purpose: VerificationPurpose,
    ) -> VerificationCode | None:
        """Returns the latest code record for one email and purpose."""

        matches: list[VerificationCode] = [
            record
            for record in self._codes.list()
            if record.email == email and record.purpose is purpose
        ]
        if not matches:
            return None
        return max(matches, key=lambda record: record.created_at)

    @staticmethod
    def _current_time() -> datetime:
        """Returns the current UTC time."""

        return datetime.now(timezone.utc)
