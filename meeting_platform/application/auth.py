# Features: Implements member registration, login, logout, and activity lookup.

"""Authentication application service."""

from meeting_platform.application.access import require_member
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.application.ports import PasswordHasher
from meeting_platform.domain.entities import Activity, Member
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
    ) -> None:
        """Stores authentication dependencies."""

        self._members: MemberRepository = members
        self._activities: ActivityRepository = activities
        self._hasher: PasswordHasher = hasher
        self._dispatcher: EventDispatcher = dispatcher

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

        clean_username: str = username.strip().lower()
        clean_name: str = display_name.strip()
        clean_email: str = email.strip().lower()
        self._validate_registration(clean_username, clean_name, clean_email, password)
        existing_members: list[Member] = self._members.list()
        username_taken: bool = any(
            item.username.casefold() == clean_username.casefold()
            for item in existing_members
        )
        email_taken: bool = any(
            item.email.casefold() == clean_email.casefold() for item in existing_members
        )
        if username_taken or email_taken:
            raise ValidationError("用户名或邮箱已被注册。")

        password_hash: str = self._hasher.hash(password)
        member: Member = Member.create(
            clean_username, clean_name, clean_email, password_hash
        )
        self._members.save(member)
        events: list[DomainEvent] = member.pull_events()
        self._dispatcher.dispatch(events)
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

    def list_activities(self, member_id: str) -> list[Activity]:
        """Returns activity history for a member."""

        return self._activities.list_for_actor(member_id)

    @staticmethod
    def _validate_registration(
        username: str, display_name: str, email: str, password: str
    ) -> None:
        """Checks basic account field rules."""

        compact_username: str = username.replace("_", "")
        valid_username: bool = 3 <= len(username) <= 32 and compact_username.isalnum()
        if not valid_username:
            raise ValidationError("用户名需为 3-32 个字母、数字或下划线。")
        if not display_name or len(display_name) > 80:
            raise ValidationError("显示名称长度需为 1-80 个字符。")
        if "@" not in email or len(email) > 254:
            raise ValidationError("请输入有效的邮箱地址。")
        if len(password) < 8:
            raise ValidationError("密码至少需要 8 个字符。")
