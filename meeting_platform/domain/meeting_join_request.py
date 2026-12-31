# Features: Defines requests from members to enter a meeting.

"""Meeting entry request entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import JoinRequestStatus
from meeting_platform.domain.errors import ConflictError, ValidationError
from meeting_platform.domain.events import (
    DomainEvent,
    MeetingJoinRequested,
    MeetingJoinRequestResolved,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class MeetingJoinRequest:
    """A registered member's request to join a meeting."""

    id: str
    meeting_id: str
    requester_id: str
    status: JoinRequestStatus = JoinRequestStatus.PENDING
    created_at: str = field(default_factory=now_utc)
    resolved_at: str | None = None
    resolved_by: str | None = None
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Checks required fields and the request status."""

        if not self.id or not self.meeting_id or not self.requester_id:
            raise ValidationError("会议申请必须关联会议和成员。")
        if not isinstance(self.status, JoinRequestStatus):
            raise ValidationError("会议申请状态无效。")

    @classmethod
    def create(cls, meeting_id: str, requester_id: str) -> "MeetingJoinRequest":
        """Creates a pending meeting request.

        Example:
            request = MeetingJoinRequest.create(meeting.id, member.id)
        """

        request: MeetingJoinRequest = cls(
            id=new_id(),
            meeting_id=meeting_id,
            requester_id=requester_id,
        )
        request._events.append(
            MeetingJoinRequested(
                actor_id=requester_id,
                occurred_at=now_utc(),
                meeting_id=meeting_id,
                request_id=request.id,
                requester_id=requester_id,
            )
        )
        return request

    def require_pending(self) -> None:
        """Rejects duplicate owner decisions."""

        if self.status is not JoinRequestStatus.PENDING:
            raise ConflictError("该会议申请已经处理。")

    def approve(self, actor_id: str) -> None:
        """Marks the request approved."""

        self._resolve(actor_id, JoinRequestStatus.APPROVED, "approved")

    def reject(self, actor_id: str) -> None:
        """Marks the request rejected."""

        self._resolve(actor_id, JoinRequestStatus.REJECTED, "rejected")

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events

    def _resolve(
        self,
        actor_id: str,
        status: JoinRequestStatus,
        action: str,
    ) -> None:
        """Stores one terminal decision."""

        self.require_pending()
        self.status = status
        self.resolved_at = now_utc()
        self.resolved_by = actor_id
        self._events.append(
            MeetingJoinRequestResolved(
                actor_id=actor_id,
                occurred_at=now_utc(),
                meeting_id=self.meeting_id,
                request_id=self.id,
                requester_id=self.requester_id,
                action=action,
            )
        )
