# Features: Defines issue membership requests and owner decisions.

"""Join request domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import JoinRequestStatus
from meeting_platform.domain.errors import ConflictError, ValidationError
from meeting_platform.domain.events import (
    DomainEvent,
    JoinRequestCreated,
    JoinRequestResolved,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class JoinRequest:
    """A meeting member's request to join an issue."""

    id: str
    issue_id: str
    requester_id: str
    status: JoinRequestStatus = JoinRequestStatus.PENDING
    created_at: str = field(default_factory=now_utc)
    resolved_at: str | None = None
    resolved_by: str | None = None
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Validates the request fields."""

        if not self.id or not self.issue_id or not self.requester_id:
            raise ValidationError("加入申请必须关联议题和成员。")
        if not isinstance(self.status, JoinRequestStatus):
            raise ValidationError("加入申请状态无效。")

    @classmethod
    def create(cls, issue_id: str, requester_id: str) -> "JoinRequest":
        """Opens a pending membership request."""

        request: JoinRequest = cls(
            id=new_id(),
            issue_id=issue_id,
            requester_id=requester_id,
        )
        request._events.append(
            JoinRequestCreated(
                actor_id=requester_id,
                occurred_at=now_utc(),
                issue_id=issue_id,
                request_id=request.id,
                requester_id=requester_id,
            )
        )
        return request

    def require_pending(self) -> None:
        """Rejects a decision when the request was already resolved."""

        if self.status is not JoinRequestStatus.PENDING:
            raise ConflictError("该加入申请已经处理。")

    def approve(self, actor_id: str) -> None:
        """Marks the request approved and records the owner decision."""

        self._resolve(actor_id, JoinRequestStatus.APPROVED, "approved")

    def reject(self, actor_id: str) -> None:
        """Marks the request rejected and records the owner decision."""

        self._resolve(actor_id, JoinRequestStatus.REJECTED, "rejected")

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events

    def _resolve(
        self,
        actor_id: str,
        status: JoinRequestStatus,
        action: str,
    ) -> None:
        """Applies one terminal decision exactly once."""

        self.require_pending()
        self.status = status
        self.resolved_at = now_utc()
        self.resolved_by = actor_id
        self._events.append(
            JoinRequestResolved(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                request_id=self.id,
                requester_id=self.requester_id,
                action=action,
            )
        )
