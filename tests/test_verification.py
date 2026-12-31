# Features: Tests one-time email code expiry, reuse, and resend limits.

"""Email verification service tests."""

import unittest
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory

from meeting_platform.application.verification import VerificationCodeService
from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.errors import ConflictError, ValidationError
from meeting_platform.infrastructure.csv_repositories import CsvStorage
from meeting_platform.infrastructure.passwords import Pbkdf2PasswordHasher
from tests.fakes import RecordingEmailSender


class VerificationCodeTests(unittest.TestCase):
    """Checks code timing and one-time use."""

    def test_code_expires_after_ten_minutes_and_resend_waits_one_minute(self) -> None:
        """Checks resend delay and the ten-minute expiry window."""

        print("[test_verification] expiry and resend delay")
        with TemporaryDirectory() as data_directory:
            now: list[datetime] = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
            sender: RecordingEmailSender = RecordingEmailSender()
            service: VerificationCodeService = VerificationCodeService(
                CsvStorage(data_directory).verification_codes,
                Pbkdf2PasswordHasher(1_000),
                sender,
                lambda: now[0],
            )
            email: str = "alice@example.com"
            service.send_code(email, VerificationPurpose.REGISTER)
            with self.assertRaises(ConflictError):
                service.send_code(email, VerificationPurpose.REGISTER)
            now[0] = now[0] + timedelta(seconds=60)
            service.send_code(email, VerificationPurpose.REGISTER)
            second_code: str = sender.last_code()
            now[0] = now[0] + timedelta(minutes=10)
            with self.assertRaises(ValidationError):
                service.verify_code(email, VerificationPurpose.REGISTER, second_code)

    def test_code_can_be_used_once(self) -> None:
        """Checks that a valid code is accepted only once."""

        print("[test_verification] one-time use")
        with TemporaryDirectory() as data_directory:
            sender: RecordingEmailSender = RecordingEmailSender()
            now: datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)
            service: VerificationCodeService = VerificationCodeService(
                CsvStorage(data_directory).verification_codes,
                Pbkdf2PasswordHasher(1_000),
                sender,
                lambda: now,
            )
            email: str = "alice@example.com"
            service.send_code(email, VerificationPurpose.PASSWORD_RESET)
            code: str = sender.last_code()
            service.verify_code(email, VerificationPurpose.PASSWORD_RESET, code)
            with self.assertRaises(ValidationError):
                service.verify_code(email, VerificationPurpose.PASSWORD_RESET, code)
