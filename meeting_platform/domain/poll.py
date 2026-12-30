# Features: Defines issue polls and single-vote rules.

"""Poll domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import PollStatus
from meeting_platform.domain.errors import ConflictError, ValidationError
from meeting_platform.domain.events import (
    DomainEvent,
    PollClosed,
    PollCreated,
    PollDeleted,
    PollVoteCast,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Poll:
    """A poll with one vote per issue member."""

    id: str
    issue_id: str
    created_by: str
    question: str
    options: dict[str, str]
    votes: dict[str, str] = field(default_factory=dict)
    status: PollStatus = PollStatus.OPEN
    created_at: str = field(default_factory=now_utc)
    closed_at: str | None = None
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    @classmethod
    def create(
        cls,
        issue_id: str,
        creator_id: str,
        question: str,
        option_texts: list[str],
    ) -> "Poll":
        """Creates a poll with at least two unique options.

        Example:
            poll = Poll.create(issue_id, member_id, "Priority?", ["A", "B"])
        """

        clean_question: str = question.strip()
        clean_options: list[str] = [text.strip() for text in option_texts]
        if not clean_question:
            raise ValidationError("投票问题为必填项。")
        if len(clean_options) < 2 or any(not text for text in clean_options):
            raise ValidationError("投票至少需要两个选项。")
        if len(set(clean_options)) != len(clean_options):
            raise ValidationError("投票选项不能重复。")

        options: dict[str, str] = {
            f"option_{index}": text for index, text in enumerate(clean_options, start=1)
        }
        poll: Poll = cls(
            id=new_id(),
            issue_id=issue_id,
            created_by=creator_id,
            question=clean_question,
            options=options,
        )
        poll._events.append(
            PollCreated(
                actor_id=creator_id,
                occurred_at=now_utc(),
                issue_id=issue_id,
                poll_id=poll.id,
                question=clean_question,
            )
        )
        return poll

    def vote(self, member_id: str, option_id: str) -> None:
        """Records one vote for a valid option.

        Example:
            poll.vote(member_id, "option_1")
        """

        if self.status is not PollStatus.OPEN:
            raise ConflictError("投票已结束。")
        if option_id not in self.options:
            raise ValidationError("未知的投票选项。")
        if member_id in self.votes:
            raise ConflictError("该成员已经在此投票中投过票。")
        self.votes[member_id] = option_id
        self._events.append(
            PollVoteCast(
                actor_id=member_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                poll_id=self.id,
                option_id=option_id,
            )
        )

    def close(self, actor_id: str) -> None:
        """Closes an open poll and records the change."""

        if self.status is PollStatus.CLOSED:
            raise ConflictError("投票已经结束。")
        self.status = PollStatus.CLOSED
        self.closed_at = now_utc()
        self._events.append(
            PollClosed(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                poll_id=self.id,
            )
        )

    def record_owner_deletion(self, actor_id: str) -> None:
        """Records deletion of the poll by the issue owner."""

        self._events.append(
            PollDeleted(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                poll_id=self.id,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
