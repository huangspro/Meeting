# Features: Defines issue conclusions and confirmation rules.

"""Conclusion domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import ConclusionStatus
from meeting_platform.domain.errors import (
    ConflictError,
    PermissionDenied,
    ValidationError,
)
from meeting_platform.domain.events import (
    ConclusionConfirmed,
    ConclusionProposed,
    DomainEvent,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Conclusion:
    """A proposed or confirmed textual summary of an issue."""

    id: str
    issue_id: str
    text: str
    proposed_by: str
    status: ConclusionStatus = ConclusionStatus.PROPOSED
    confirmed_by: set[str] = field(default_factory=set)
    created_at: str = field(default_factory=now_utc)
    confirmed_at: str | None = None
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    @classmethod
    def propose(cls, issue_id: str, proposer_id: str, text: str) -> "Conclusion":
        """Creates a pending conclusion and records its event.

        Example:
            conclusion = Conclusion.propose(issue_id, member_id, "Proceed.")
        """

        clean_text: str = text.strip()
        if not clean_text:
            raise ValidationError("结论内容不能为空。")
        conclusion: Conclusion = cls(
            id=new_id(),
            issue_id=issue_id,
            text=clean_text,
            proposed_by=proposer_id,
        )
        conclusion._events.append(
            ConclusionProposed(
                actor_id=proposer_id,
                occurred_at=now_utc(),
                issue_id=issue_id,
                conclusion_id=conclusion.id,
            )
        )
        return conclusion

    def confirm(self, member_id: str, issue_member_ids: set[str]) -> None:
        """Confirms a conclusion through an eligible issue member.

        With multiple issue members, a different member must confirm the
        proposer's conclusion. A sole member may confirm their own proposal.

        Example:
            conclusion.confirm(confirming_member_id, issue.member_ids)
        """

        if member_id not in issue_member_ids:
            raise PermissionDenied("该成员未加入此议题。")
        if self.status is not ConclusionStatus.PROPOSED:
            raise ConflictError("结论已经确认。")
        needs_second_member: bool = len(issue_member_ids) > 1
        if needs_second_member and member_id == self.proposed_by:
            raise PermissionDenied("需要由另一位议题成员确认结论。")
        self.confirmed_by.add(member_id)
        self.status = ConclusionStatus.CONFIRMED
        self.confirmed_at = now_utc()
        self._events.append(
            ConclusionConfirmed(
                actor_id=member_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                conclusion_id=self.id,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
