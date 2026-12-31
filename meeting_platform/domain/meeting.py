# Features: Defines the Meeting entity and its root issue invariant.

"""Meeting domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.errors import (
    ConflictError,
    PermissionDenied,
    ValidationError,
)
from meeting_platform.domain.events import (
    DomainEvent,
    MeetingCreated,
    MeetingMemberAdded,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Meeting:
    """A meeting session with one root issue."""

    id: str
    title: str
    description: str
    scheduled_start: str
    location: str
    duration_minutes: int
    member_ids: set[str]
    root_issue_id: str
    created_by: str
    created_at: str = field(default_factory=now_utc)
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Checks meeting information and root membership."""

        if not self.title.strip() or not self.scheduled_start.strip():
            raise ValidationError("会议标题和开始时间为必填项。")
        if self.duration_minutes <= 0:
            raise ValidationError("会议时长必须大于 0 分钟。")
        if self.created_by not in self.member_ids:
            raise ConflictError("会议创建者必须是会议成员。")
        if not self.root_issue_id:
            raise ConflictError("每个会议必须有一个根议题。")

    @classmethod
    def create(
        cls,
        title: str,
        description: str,
        scheduled_start: str,
        location: str,
        duration_minutes: int,
        creator_id: str,
        root_issue_id: str,
        meeting_id: str | None = None,
    ) -> "Meeting":
        """Creates a meeting and records its creation event.

        Example:
            meeting = Meeting.create(
                "Plan", "Kickoff", "2026-01-01T09:00:00Z",
                "Room A", 60, creator_id, root_id
            )
        """

        meeting: Meeting = cls(
            id=meeting_id or new_id(),
            title=title.strip(),
            description=description.strip(),
            scheduled_start=scheduled_start.strip(),
            location=location.strip(),
            duration_minutes=duration_minutes,
            member_ids={creator_id},
            root_issue_id=root_issue_id,
            created_by=creator_id,
        )
        meeting._events.append(
            MeetingCreated(
                actor_id=creator_id,
                occurred_at=now_utc(),
                meeting_id=meeting.id,
                root_issue_id=root_issue_id,
                title=meeting.title,
            )
        )
        return meeting

    def add_member(self, actor_id: str, member_id: str) -> None:
        """Adds a member and records the change."""

        self.require_owner(actor_id)
        if member_id in self.member_ids:
            return
        self.member_ids.add(member_id)
        self._events.append(
            MeetingMemberAdded(
                actor_id=actor_id,
                occurred_at=now_utc(),
                meeting_id=self.id,
                member_id=member_id,
            )
        )

    def require_owner(self, member_id: str) -> None:
        """Rejects anyone other than the meeting creator."""

        if member_id != self.created_by:
            raise PermissionDenied("只有会议创建者可以执行此操作。")

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
