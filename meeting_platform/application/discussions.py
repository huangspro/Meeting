# Features: Implements structured comments and polls inside issues.

"""Discussion application services."""

from meeting_platform.application.access import (
    ensure_issue_access,
    require_issue,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.domain.entities import Comment, Issue, Poll
from meeting_platform.domain.enums import CommentType, IssuePermission
from meeting_platform.domain.errors import NotFoundError, ValidationError
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    CommentRepository,
    IssueRepository,
    PollRepository,
)


class CommentService:
    """Coordinates issue comments."""

    def __init__(
        self,
        issues: IssueRepository,
        comments: CommentRepository,
        dispatcher: EventDispatcher,
    ) -> None:
        """Stores comment dependencies."""

        self._issues: IssueRepository = issues
        self._comments: CommentRepository = comments
        self._dispatcher: EventDispatcher = dispatcher

    def add(
        self,
        actor_id: str,
        issue_id: str,
        comment_type_value: str,
        text: str,
        attachment_names: list[str] | None = None,
    ) -> Comment:
        """Adds a typed comment to an open issue.

        Example:
            comment = comments.add(
                member_id, issue_id, "proposal", "Use plan A"
            )
        """

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.COMMENT)
        issue.require_open()
        try:
            comment_type: CommentType = CommentType(comment_type_value)
        except ValueError as error:
            raise ValidationError("未知的消息类型。") from error
        comment: Comment = Comment.create(
            issue_id=issue.id,
            author_id=actor_id,
            comment_type=comment_type,
            text=text,
            attachment_names=attachment_names,
        )
        self._comments.save(comment)
        events: list[DomainEvent] = comment.pull_events()
        self._dispatcher.dispatch(events)
        return comment

    def list_for_issue(self, actor_id: str, issue_id: str) -> list[Comment]:
        """Returns comments for an issue visible to a member."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        all_comments: list[Comment] = self._comments.list()
        result: list[Comment] = [
            comment for comment in all_comments if comment.issue_id == issue.id
        ]
        return result


class PollService:
    """Coordinates issue polls."""

    def __init__(
        self,
        issues: IssueRepository,
        polls: PollRepository,
        dispatcher: EventDispatcher,
    ) -> None:
        """Stores poll dependencies."""

        self._issues: IssueRepository = issues
        self._polls: PollRepository = polls
        self._dispatcher: EventDispatcher = dispatcher

    def create(
        self,
        actor_id: str,
        issue_id: str,
        question: str,
        option_texts: list[str],
    ) -> Poll:
        """Creates a poll in an open issue.

        Example:
            poll = polls.create(
                owner_id, issue_id, "Choose a date", ["Monday", "Tuesday"]
            )
        """

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.MANAGE_POLLS)
        issue.require_open()
        poll: Poll = Poll.create(issue_id, actor_id, question, option_texts)
        self._polls.save(poll)
        events: list[DomainEvent] = poll.pull_events()
        self._dispatcher.dispatch(events)
        return poll

    def vote(self, actor_id: str, issue_id: str, poll_id: str, option_id: str) -> Poll:
        """Casts one member vote in a poll."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VOTE)
        issue.require_open()
        poll: Poll = self._require_poll(issue, poll_id)
        poll.vote(actor_id, option_id)
        self._polls.save(poll)
        events: list[DomainEvent] = poll.pull_events()
        self._dispatcher.dispatch(events)
        return poll

    def close(self, actor_id: str, issue_id: str, poll_id: str) -> Poll:
        """Closes a poll for further voting."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.MANAGE_POLLS)
        issue.require_open()
        poll: Poll = self._require_poll(issue, poll_id)
        poll.close(actor_id)
        self._polls.save(poll)
        events: list[DomainEvent] = poll.pull_events()
        self._dispatcher.dispatch(events)
        return poll

    def list_for_issue(self, actor_id: str, issue_id: str) -> list[Poll]:
        """Returns polls for an issue visible to a member."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        all_polls: list[Poll] = self._polls.list()
        result: list[Poll] = [poll for poll in all_polls if poll.issue_id == issue.id]
        return result

    def _require_poll(self, issue: Issue, poll_id: str) -> Poll:
        """Returns a poll that belongs to an issue."""

        poll: Poll | None = self._polls.get(poll_id)
        if poll is None or poll.issue_id != issue.id:
            raise NotFoundError("未在该议题中找到投票。")
        return poll
