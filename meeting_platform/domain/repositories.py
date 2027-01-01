# Features: Defines storage interfaces used by the application layer.

"""Repository interfaces for domain entities."""

from abc import ABC, abstractmethod

from meeting_platform.domain.entities import (
    Activity,
    Attachment,
    Comment,
    Conclusion,
    Issue,
    JoinRequest,
    Meeting,
    MeetingJoinRequest,
    Member,
    Poll,
    VerificationCode,
)


class MemberRepository(ABC):
    """Stores platform members."""

    @abstractmethod
    def get(self, member_id: str) -> Member | None:
        """Returns a member by id."""

    @abstractmethod
    def list(self) -> list[Member]:
        """Returns all members."""

    @abstractmethod
    def save(self, member: Member) -> None:
        """Creates or updates a member."""


class VerificationCodeRepository(ABC):
    """Stores emailed one-time verification codes."""

    @abstractmethod
    def list(self) -> list[VerificationCode]:
        """Returns all verification codes."""

    @abstractmethod
    def save(self, code: VerificationCode) -> None:
        """Creates or updates a verification code."""


class MeetingRepository(ABC):
    """Stores meetings."""

    @abstractmethod
    def get(self, meeting_id: str) -> Meeting | None:
        """Returns a meeting by id."""

    @abstractmethod
    def list(self) -> list[Meeting]:
        """Returns all meetings."""

    @abstractmethod
    def save(self, meeting: Meeting) -> None:
        """Creates or updates a meeting."""

    @abstractmethod
    def delete(self, meeting_id: str) -> None:
        """Deletes a meeting."""


class MeetingJoinRequestRepository(ABC):
    """Stores requests from members to enter meetings."""

    @abstractmethod
    def get(self, request_id: str) -> MeetingJoinRequest | None:
        """Returns a meeting request by id."""

    @abstractmethod
    def list(self) -> list[MeetingJoinRequest]:
        """Returns all meeting requests."""

    @abstractmethod
    def save(self, request: MeetingJoinRequest) -> None:
        """Creates or updates a meeting request."""

    @abstractmethod
    def delete(self, request_id: str) -> None:
        """Deletes a meeting request."""


class IssueRepository(ABC):
    """Stores issues."""

    @abstractmethod
    def get(self, issue_id: str) -> Issue | None:
        """Returns an issue by id."""

    @abstractmethod
    def list(self) -> list[Issue]:
        """Returns all issues."""

    @abstractmethod
    def save(self, issue: Issue) -> None:
        """Creates or updates an issue."""

    @abstractmethod
    def delete(self, issue_id: str) -> None:
        """Deletes an issue."""


class CommentRepository(ABC):
    """Stores comments."""

    @abstractmethod
    def get(self, comment_id: str) -> Comment | None:
        """Returns a comment by id."""

    @abstractmethod
    def list(self) -> list[Comment]:
        """Returns all comments."""

    @abstractmethod
    def save(self, comment: Comment) -> None:
        """Creates or updates a comment."""

    @abstractmethod
    def delete(self, comment_id: str) -> None:
        """Deletes a comment."""


class PollRepository(ABC):
    """Stores polls."""

    @abstractmethod
    def get(self, poll_id: str) -> Poll | None:
        """Returns a poll by id."""

    @abstractmethod
    def list(self) -> list[Poll]:
        """Returns all polls."""

    @abstractmethod
    def save(self, poll: Poll) -> None:
        """Creates or updates a poll."""

    @abstractmethod
    def delete(self, poll_id: str) -> None:
        """Deletes a poll."""


class JoinRequestRepository(ABC):
    """Stores requests from meeting members to join issues."""

    @abstractmethod
    def get(self, request_id: str) -> JoinRequest | None:
        """Returns a join request by id."""

    @abstractmethod
    def list(self) -> list[JoinRequest]:
        """Returns all join requests."""

    @abstractmethod
    def save(self, join_request: JoinRequest) -> None:
        """Creates or updates a join request."""

    @abstractmethod
    def delete(self, request_id: str) -> None:
        """Deletes a join request."""


class AttachmentRepository(ABC):
    """Stores attachment metadata."""

    @abstractmethod
    def get(self, attachment_id: str) -> Attachment | None:
        """Returns attachment metadata by id."""

    @abstractmethod
    def list(self) -> list[Attachment]:
        """Returns all attachment metadata."""

    @abstractmethod
    def save(self, attachment: Attachment) -> None:
        """Creates or updates attachment metadata."""

    @abstractmethod
    def delete(self, attachment_id: str) -> None:
        """Deletes attachment metadata."""


class ConclusionRepository(ABC):
    """Stores issue conclusions."""

    @abstractmethod
    def get(self, conclusion_id: str) -> Conclusion | None:
        """Returns a conclusion by id."""

    @abstractmethod
    def list(self) -> list[Conclusion]:
        """Returns all conclusions."""

    @abstractmethod
    def save(self, conclusion: Conclusion) -> None:
        """Creates or updates a conclusion."""

    @abstractmethod
    def delete(self, conclusion_id: str) -> None:
        """Deletes a conclusion."""


class ActivityRepository(ABC):
    """Stores activity records."""

    @abstractmethod
    def list_for_actor(self, actor_id: str) -> list[Activity]:
        """Returns activity records for one actor."""

    @abstractmethod
    def save(self, activity: Activity) -> None:
        """Adds an activity record."""
