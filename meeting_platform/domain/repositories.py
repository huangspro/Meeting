# Features: Defines storage interfaces used by the application layer.

"""Repository interfaces for domain entities."""

from abc import ABC, abstractmethod

from meeting_platform.domain.entities import (
    Activity,
    Comment,
    Conclusion,
    Issue,
    Meeting,
    Member,
    Poll,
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


class ActivityRepository(ABC):
    """Stores activity records."""

    @abstractmethod
    def list_for_actor(self, actor_id: str) -> list[Activity]:
        """Returns activity records for one actor."""

    @abstractmethod
    def save(self, activity: Activity) -> None:
        """Adds an activity record."""
