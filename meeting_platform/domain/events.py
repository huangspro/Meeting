# Features: Defines immutable domain events for important state changes.

"""Domain events."""

from dataclasses import asdict, dataclass

from meeting_platform.utils import utc_now


def now_utc() -> str:
    """Returns the current UTC time in ISO format."""

    return utc_now()


@dataclass(frozen=True)
class DomainEvent:
    """Base event with an actor and timestamp."""

    actor_id: str
    occurred_at: str

    @property
    def event_type(self) -> str:
        """Returns the event class name."""

        event_name: str = type(self).__name__
        return event_name

    def payload(self) -> dict[str, str]:
        """Returns event fields as string values for activity records."""

        values: dict[str, object] = asdict(self)
        ignored_names: set[str] = {"actor_id", "occurred_at"}
        payload: dict[str, str] = {
            name: str(value)
            for name, value in values.items()
            if name not in ignored_names
        }
        return payload


@dataclass(frozen=True)
class MemberRegistered(DomainEvent):
    """Raised after a member account is created."""

    member_id: str


@dataclass(frozen=True)
class MemberSignedIn(DomainEvent):
    """Raised after a member signs in."""

    member_id: str


@dataclass(frozen=True)
class MemberSignedOut(DomainEvent):
    """Raised after a member signs out."""

    member_id: str


@dataclass(frozen=True)
class MemberPasswordChanged(DomainEvent):
    """Raised after a member changes or resets their password."""

    member_id: str


@dataclass(frozen=True)
class MeetingCreated(DomainEvent):
    """Raised after a meeting and its root issue are created."""

    meeting_id: str
    root_issue_id: str
    title: str


@dataclass(frozen=True)
class MeetingMemberAdded(DomainEvent):
    """Raised after a member joins a meeting."""

    meeting_id: str
    member_id: str


@dataclass(frozen=True)
class MeetingJoinRequested(DomainEvent):
    """Raised after a member requests access to a meeting."""

    meeting_id: str
    request_id: str
    requester_id: str


@dataclass(frozen=True)
class MeetingJoinRequestResolved(DomainEvent):
    """Raised after a meeting owner approves or rejects an entry request."""

    meeting_id: str
    request_id: str
    requester_id: str
    action: str


@dataclass(frozen=True)
class IssueCreated(DomainEvent):
    """Raised after an issue is created."""

    issue_id: str
    meeting_id: str
    parent_issue_id: str
    title: str


@dataclass(frozen=True)
class IssueUpdated(DomainEvent):
    """Raised after issue details or child links change."""

    issue_id: str
    action: str


@dataclass(frozen=True)
class IssueMemberChanged(DomainEvent):
    """Raised after an issue member is added or removed."""

    issue_id: str
    member_id: str
    action: str


@dataclass(frozen=True)
class JoinRequestCreated(DomainEvent):
    """Raised after a meeting member asks to join an issue."""

    issue_id: str
    request_id: str
    requester_id: str


@dataclass(frozen=True)
class JoinRequestResolved(DomainEvent):
    """Raised after an issue owner approves or rejects a join request."""

    issue_id: str
    request_id: str
    requester_id: str
    action: str


@dataclass(frozen=True)
class CommentAdded(DomainEvent):
    """Raised after a structured comment is posted."""

    issue_id: str
    comment_id: str
    comment_type: str


@dataclass(frozen=True)
class CommentDeleted(DomainEvent):
    """Raised after a message is withdrawn or removed by the owner."""

    issue_id: str
    comment_id: str
    action: str


@dataclass(frozen=True)
class PollCreated(DomainEvent):
    """Raised after a poll is opened."""

    issue_id: str
    poll_id: str
    question: str


@dataclass(frozen=True)
class PollVoteCast(DomainEvent):
    """Raised after a member votes in a poll."""

    issue_id: str
    poll_id: str
    option_id: str


@dataclass(frozen=True)
class PollClosed(DomainEvent):
    """Raised after a poll is closed."""

    issue_id: str
    poll_id: str


@dataclass(frozen=True)
class PollDeleted(DomainEvent):
    """Raised after an issue owner deletes a poll."""

    issue_id: str
    poll_id: str


@dataclass(frozen=True)
class ConclusionProposed(DomainEvent):
    """Raised after a conclusion is proposed."""

    issue_id: str
    conclusion_id: str


@dataclass(frozen=True)
class ConclusionConfirmed(DomainEvent):
    """Raised after a conclusion is confirmed."""

    issue_id: str
    conclusion_id: str


@dataclass(frozen=True)
class IssueConcluded(DomainEvent):
    """Raised when an issue reaches its final conclusion."""

    issue_id: str
    conclusion_id: str


@dataclass(frozen=True)
class IssueClosed(DomainEvent):
    """Raised when an issue is closed."""

    issue_id: str


@dataclass(frozen=True)
class IssueReopened(DomainEvent):
    """Raised when a concluded or closed issue is reopened."""

    issue_id: str
