# Features: Defines the Member entity and its account state operations.

"""Member domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import PlatformPermission
from meeting_platform.domain.errors import ValidationError
from meeting_platform.domain.events import (
    DomainEvent,
    MemberPasswordChanged,
    MemberRegistered,
    MemberSignedIn,
    MemberSignedOut,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Member:
    """A platform user with permissions and activity history."""

    id: str
    username: str
    display_name: str
    email: str
    password_hash: str
    permissions: set[PlatformPermission] = field(default_factory=set)
    activity_ids: list[str] = field(default_factory=list)
    online: bool = False
    created_at: str = field(default_factory=now_utc)
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Checks required member fields."""

        required_values: list[str] = [
            self.id,
            self.username,
            self.display_name,
            self.email,
            self.password_hash,
        ]
        if not all(required_values):
            raise ValidationError("成员信息不能为空。")

    @classmethod
    def create(
        cls,
        username: str,
        display_name: str,
        email: str,
        password_hash: str,
    ) -> "Member":
        """Creates a member with basic platform permission.

        Example:
            member = Member.create(
                "alice", "Alice", "alice@example.com", "hash"
            )
        """

        member: Member = cls(
            id=new_id(),
            username=username.strip(),
            display_name=display_name.strip(),
            email=email.strip().lower(),
            password_hash=password_hash,
            permissions={PlatformPermission.CREATE_MEETING},
        )
        member._events.append(
            MemberRegistered(
                actor_id=member.id,
                occurred_at=now_utc(),
                member_id=member.id,
            )
        )
        return member

    def has_permission(self, permission: PlatformPermission) -> bool:
        """Checks a platform permission."""

        allowed: bool = permission in self.permissions
        return allowed

    def sign_in(self) -> None:
        """Marks the member online and records the event."""

        self.online = True
        self._events.append(
            MemberSignedIn(
                actor_id=self.id,
                occurred_at=now_utc(),
                member_id=self.id,
            )
        )

    def sign_out(self) -> None:
        """Marks the member offline and records the event."""

        self.online = False
        self._events.append(
            MemberSignedOut(
                actor_id=self.id,
                occurred_at=now_utc(),
                member_id=self.id,
            )
        )

    def add_activity(self, activity_id: str) -> None:
        """Appends an activity identifier without duplicating it."""

        if activity_id not in self.activity_ids:
            self.activity_ids.append(activity_id)

    def change_password(self, password_hash: str) -> None:
        """Replaces the password hash and records the change."""

        if not password_hash.strip():
            raise ValidationError("密码哈希不能为空。")
        self.password_hash = password_hash.strip()
        self._events.append(
            MemberPasswordChanged(
                actor_id=self.id,
                occurred_at=now_utc(),
                member_id=self.id,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
