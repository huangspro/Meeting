# Features: Implements member registration, login, logout, and activity lookup.

"""Authentication application service."""

from meeting_platform.application.access import require_member
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.application.ports import PasswordHasher
from meeting_platform.application.verification import VerificationCodeService
from meeting_platform.domain.entities import Activity, Member
from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.errors import (
    AuthenticationError,
    NotFoundError,
    ValidationError,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    ActivityRepository,
    MemberRepository,
)


class AuthService:
    """Coordinates account operations."""

    def __init__(
        self,
        members: MemberRepository,
        activities: ActivityRepository,
        hasher: PasswordHasher,
        dispatcher: EventDispatcher,
        verification: VerificationCodeService | None = None,
    ) -> None:
        """Stores authentication dependencies."""

        self._members: MemberRepository = members
        self._activities: ActivityRepository = activities
        self._hasher: PasswordHasher = hasher
        self._dispatcher: EventDispatcher = dispatcher
        self._verification: VerificationCodeService | None = verification

    def register(
        self,
        username: str,
        display_name: str,
        email: str,
        password: str,
    ) -> Member:
        """Registers a new member.

        Example:
            member = auth.register(
                "alice", "Alice", "alice@example.com", "strong-password"
            )
        """

        # Normalize account identifiers before checking stored records.
        clean_username: str = username.strip().lower()
        clean_name: str = display_name.strip()
        clean_email: str = email.strip().lower()
        # Validate fields before hashing the password.
        self._validate_registration(clean_username, clean_name, clean_email, password)
        self._ensure_registration_available(clean_username, clean_email)

        # Store a salted hash instead of the plain password.
        password_hash: str = self._hasher.hash(password)
        member: Member = Member.create(
            clean_username, clean_name, clean_email, password_hash
        )
        # Save the member first, then record the registration event.
        self._members.save(member)
        events: list[DomainEvent] = member.pull_events()
        self._dispatcher.dispatch(events)
        return member

    def prepare_registration(
        self,
        username: str,
        display_name: str,
        email: str,
        password: str,
    ) -> str:
        """Validates registration details, sends a code, and returns a hash."""

        clean_username: str = username.strip().lower()
        clean_name: str = display_name.strip()
        clean_email: str = email.strip().lower()
        self._validate_registration(clean_username, clean_name, clean_email, password)
        self._ensure_registration_available(clean_username, clean_email)
        # Prepare the hash now so the plain password does not enter the session.
        password_hash: str = self._hasher.hash(password)
        # Send the registration code only after all form checks pass.
        self._require_verification().send_code(
            clean_email, VerificationPurpose.REGISTER
        )
        return password_hash

    def complete_registration(
        self,
        username: str,
        display_name: str,
        email: str,
        password_hash: str,
        code: str,
    ) -> Member:
        """Verifies the email code and creates the account."""

        clean_username: str = username.strip().lower()
        clean_name: str = display_name.strip()
        clean_email: str = email.strip().lower()
        # Validate the stored profile before consuming the one-time code.
        self._validate_profile(clean_username, clean_name, clean_email)
        # Recheck uniqueness in case another registration finished meanwhile.
        self._ensure_registration_available(clean_username, clean_email)
        # The code is consumed before the account is created.
        self._require_verification().verify_code(
            clean_email, VerificationPurpose.REGISTER, code
        )
        # Create the verified account using the session-held password hash.
        member: Member = Member.create(
            clean_username, clean_name, clean_email, password_hash
        )
        self._members.save(member)
        self._dispatcher.dispatch(member.pull_events())
        return member

    def request_password_reset(self, email: str) -> None:
        """Sends a password reset code to a registered email address."""

        member: Member = self._find_by_email(email)
        self._require_verification().send_code(
            member.email, VerificationPurpose.PASSWORD_RESET
        )

    def resend_code(self, email: str, purpose: VerificationPurpose) -> None:
        """Sends another code after the one-minute resend delay."""

        clean_email: str = email.strip().lower()
        if purpose is VerificationPurpose.PASSWORD_RESET:
            self._find_by_email(clean_email)
        self._require_verification().send_code(clean_email, purpose)

    def reset_password(
        self,
        email: str,
        code: str,
        new_password: str,
    ) -> Member:
        """Verifies a reset code and stores a new password."""

        self._validate_new_password(new_password)
        member: Member = self._find_by_email(email)
        self._require_verification().verify_code(
            member.email, VerificationPurpose.PASSWORD_RESET, code
        )
        # Replace the old hash only after the reset code is accepted.
        member.change_password(self._hasher.hash(new_password))
        self._members.save(member)
        self._dispatcher.dispatch(member.pull_events())
        return member

    def change_password(
        self,
        member_id: str,
        current_password: str,
        new_password: str,
    ) -> Member:
        """Changes a signed-in member's password after checking the old one."""

        member: Member = require_member(self._members, member_id)
        # Verify the current password before changing the stored hash.
        if not self._hasher.verify(current_password, member.password_hash):
            raise AuthenticationError("当前密码错误。")
        self._validate_new_password(new_password)
        # Replace the hash, then save and publish the change event.
        member.change_password(self._hasher.hash(new_password))
        self._members.save(member)
        self._dispatcher.dispatch(member.pull_events())
        return member

    def login(self, username: str, password: str) -> Member:
        """Authenticates a member and marks them online.

        Example:
            member = auth.login("alice", "strong-password")
        """

        clean_username: str = username.strip().casefold()
        all_members: list[Member] = self._members.list()
        matches: list[Member] = [
            item for item in all_members if item.username.casefold() == clean_username
        ]
        # Return the same error for unknown users and wrong passwords.
        if not matches:
            raise AuthenticationError("用户名或密码错误。")
        member: Member = matches[0]
        if not self._hasher.verify(password, member.password_hash):
            raise AuthenticationError("用户名或密码错误。")
        member.sign_in()
        self._members.save(member)
        events: list[DomainEvent] = member.pull_events()
        self._dispatcher.dispatch(events)
        return member

    def logout(self, member_id: str) -> None:
        """Marks a member offline."""

        member: Member = require_member(self._members, member_id)
        member.sign_out()
        self._members.save(member)
        events: list[DomainEvent] = member.pull_events()
        self._dispatcher.dispatch(events)

    def get_member(self, member_id: str) -> Member:
        """Returns a member by id."""

        return require_member(self._members, member_id)

    def find_by_username(self, username: str) -> Member:
        """Returns the member with a matching username."""

        clean_username: str = username.strip().casefold()
        all_members: list[Member] = self._members.list()
        for member in all_members:
            if member.username.casefold() == clean_username:
                return member
        raise NotFoundError("未找到该用户名对应的成员。")

    def find_by_email(self, email: str) -> Member:
        """Returns the member with a matching email address."""

        return self._find_by_email(email)

    def list_activities(self, member_id: str) -> list[Activity]:
        """Returns activity history for a member."""

        return self._activities.list_for_actor(member_id)

    @staticmethod
    def _validate_registration(
        username: str, display_name: str, email: str, password: str
    ) -> None:
        """Checks basic account field rules."""

        AuthService._validate_profile(username, display_name, email)
        if len(password) < 8:
            raise ValidationError("密码至少需要 8 个字符。")

    @staticmethod
    def _validate_profile(username: str, display_name: str, email: str) -> None:
        """Checks registration fields other than the plain password."""

        compact_username: str = username.replace("_", "")
        valid_username: bool = 3 <= len(username) <= 32 and compact_username.isalnum()
        if not valid_username:
            raise ValidationError("用户名需为 3-32 个字母、数字或下划线。")
        if not display_name or len(display_name) > 80:
            raise ValidationError("显示名称长度需为 1-80 个字符。")
        no_whitespace: bool = not any(character.isspace() for character in email)
        if email.count("@") != 1 or not no_whitespace or len(email) > 254:
            raise ValidationError("请输入有效的邮箱地址。")

    @staticmethod
    def _validate_new_password(password: str) -> None:
        """Checks the minimum password rule."""

        if len(password) < 8:
            raise ValidationError("密码至少需要 8 个字符。")

    def _ensure_registration_available(self, username: str, email: str) -> None:
        """Rejects a username or email already used by another account."""

        existing_members: list[Member] = self._members.list()
        taken: bool = any(
            member.username.casefold() == username.casefold()
            or member.email.casefold() == email.casefold()
            for member in existing_members
        )
        # Username and email must be unique across all accounts.
        if taken:
            raise ValidationError("用户名或邮箱已被注册。")

    def _find_by_email(self, email: str) -> Member:
        """Returns a member by normalized email address."""

        clean_email: str = email.strip().casefold()
        for member in self._members.list():
            if member.email.casefold() == clean_email:
                return member
        raise NotFoundError("未找到该邮箱对应的成员。")

    def _require_verification(self) -> VerificationCodeService:
        """Returns the configured verification code service."""

        if self._verification is None:
            raise RuntimeError("邮箱验证码服务尚未配置。")
        return self._verification
