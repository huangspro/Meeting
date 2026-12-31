# Features: Defines emailed one-time verification codes.

"""Email verification code entity."""

from dataclasses import dataclass

from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.errors import ValidationError
from meeting_platform.utils import new_id


@dataclass
class VerificationCode:
    """A hashed one-time code with an expiry time."""

    id: str
    email: str
    purpose: VerificationPurpose
    code_hash: str
    created_at: str
    expires_at: str
    used_at: str | None = None

    def __post_init__(self) -> None:
        """Checks required code fields."""

        required: tuple[str, ...] = (
            self.id,
            self.email,
            self.code_hash,
            self.created_at,
            self.expires_at,
        )
        if not all(required):
            raise ValidationError("验证码信息不完整。")
        if not isinstance(self.purpose, VerificationPurpose):
            raise ValidationError("验证码用途无效。")

    @classmethod
    def create(
        cls,
        email: str,
        purpose: VerificationPurpose,
        code_hash: str,
        created_at: str,
        expires_at: str,
    ) -> "VerificationCode":
        """Creates one unused verification code record."""

        return cls(
            id=new_id(),
            email=email,
            purpose=purpose,
            code_hash=code_hash,
            created_at=created_at,
            expires_at=expires_at,
        )
