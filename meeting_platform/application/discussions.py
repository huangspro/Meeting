# Features: Implements structured comments and polls inside issues.

"""Discussion application services."""

import re
from pathlib import Path

from meeting_platform.application.access import (
    ensure_issue_access,
    require_issue,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.application.ports import AttachmentStore, IncomingAttachment
from meeting_platform.domain.entities import Attachment, Comment, Issue, Poll
from meeting_platform.domain.enums import CommentType, IssuePermission
from meeting_platform.domain.errors import (
    NotFoundError,
    ValidationError,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    AttachmentRepository,
    CommentRepository,
    IssueRepository,
    PollRepository,
)
from meeting_platform.utils import new_id


class CommentService:
    """Coordinates issue comments."""

    def __init__(
        self,
        issues: IssueRepository,
        comments: CommentRepository,
        dispatcher: EventDispatcher,
        attachments: AttachmentRepository | None = None,
        attachment_store: AttachmentStore | None = None,
    ) -> None:
        """Stores comment dependencies."""

        self._issues: IssueRepository = issues
        self._comments: CommentRepository = comments
        self._dispatcher: EventDispatcher = dispatcher
        self._attachments: AttachmentRepository | None = attachments
        self._attachment_store: AttachmentStore | None = attachment_store

    def add(
        self,
        actor_id: str,
        issue_id: str,
        comment_type_value: str,
        text: str,
        attachment_names: list[str] | None = None,
        attachments: list[IncomingAttachment] | None = None,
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
        self._validate_uploads(attachments or [])
        self._comments.save(comment)
        try:
            self._save_attachments(comment, attachments or [])
        except Exception:
            self._delete_attachments(comment.id)
            self._comments.delete(comment.id)
            raise
        events: list[DomainEvent] = comment.pull_events()
        self._dispatcher.dispatch(events)
        return comment

    def delete(self, actor_id: str, issue_id: str, comment_id: str) -> None:
        """Deletes any message when requested by the issue owner."""

        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        comment: Comment = self._require_comment(issue, comment_id)
        comment.record_owner_deletion(actor_id)
        self._delete_attachments(comment.id)
        self._comments.delete(comment.id)
        self._dispatcher.dispatch(comment.pull_events())

    def withdraw(self, actor_id: str, issue_id: str, comment_id: str) -> None:
        """Withdraws a message when requested by its original author."""

        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_member(actor_id)
        comment: Comment = self._require_comment(issue, comment_id)
        comment.withdraw(actor_id)
        self._delete_attachments(comment.id)
        self._comments.delete(comment.id)
        self._dispatcher.dispatch(comment.pull_events())

    def list_for_issue(self, actor_id: str, issue_id: str) -> list[Comment]:
        """Returns comments for an issue visible to a member."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        all_comments: list[Comment] = self._comments.list()
        result: list[Comment] = [
            comment for comment in all_comments if comment.issue_id == issue.id
        ]
        return result

    def _require_comment(self, issue: Issue, comment_id: str) -> Comment:
        """Returns a comment that belongs to an issue."""

        comment: Comment | None = self._comments.get(comment_id)
        if comment is None or comment.issue_id != issue.id:
            raise NotFoundError("未在该议题中找到消息。")
        return comment

    def _save_attachments(
        self,
        comment: Comment,
        uploads: list[IncomingAttachment],
    ) -> None:
        """Stores uploaded bytes and attachment metadata for one message."""

        if not uploads:
            return
        self._validate_uploads(uploads)
        if self._attachment_store is None or self._attachments is None:
            return
        for upload in uploads:
            original_name: str = self._safe_original_name(upload.name)
            stored_name: str = self._stored_name(original_name)
            content_type: str = upload.content_type or "application/octet-stream"
            # Write file bytes under the issue folder before saving metadata.
            self._attachment_store.save(comment.issue_id, stored_name, upload.content)
            attachment: Attachment = Attachment.create(
                issue_id=comment.issue_id,
                comment_id=comment.id,
                uploader_id=comment.author_id,
                original_name=original_name,
                stored_name=stored_name,
                content_type=content_type,
                size=len(upload.content),
            )
            try:
                self._attachments.save(attachment)
            # Remove the stored file if metadata persistence fails.
            except Exception:
                self._attachment_store.delete(comment.issue_id, stored_name)
                raise

    def _validate_uploads(self, uploads: list[IncomingAttachment]) -> None:
        """Validates attachment configuration and names before saving a message."""

        if not uploads:
            return
        if self._attachments is None or self._attachment_store is None:
            raise RuntimeError("附件存储尚未配置。")
        # Bound one message to keep local uploads predictable.
        if len(uploads) > 20:
            raise ValidationError("一条消息最多可包含 20 个附件。")
        for upload in uploads:
            self._safe_original_name(upload.name)

    def _delete_attachments(self, comment_id: str) -> None:
        """Deletes files and metadata linked to one withdrawn message."""

        if self._attachments is None or self._attachment_store is None:
            return
        attachments: list[Attachment] = [
            attachment
            for attachment in self._attachments.list()
            if attachment.comment_id == comment_id
        ]
        # Delete both the stored file and its CSV metadata.
        for attachment in attachments:
            self._attachment_store.delete(attachment.issue_id, attachment.stored_name)
            self._attachments.delete(attachment.id)

    @staticmethod
    def _safe_original_name(value: str) -> str:
        """Uses only the uploaded basename and enforces the display limit."""

        name: str = value.replace("\\", "/").rsplit("/", 1)[-1].strip()
        if not name or name in {".", ".."}:
            raise ValidationError("附件文件名无效。")
        if len(name) > 255:
            suffix: str = Path(name).suffix[:20]
            name = f"{name[: 255 - len(suffix)]}{suffix}"
        return name

    @staticmethod
    def _stored_name(original_name: str) -> str:
        """Generates a collision-free storage name with a safe extension."""

        suffix: str = Path(original_name).suffix
        safe_suffix: str = (
            suffix.lower() if re.fullmatch(r"\.[a-z0-9]{1,10}", suffix.lower()) else ""
        )
        return f"{new_id()}{safe_suffix}"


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

    def delete(self, actor_id: str, issue_id: str, poll_id: str) -> None:
        """Deletes any poll when requested by the issue owner."""

        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        poll: Poll = self._require_poll(issue, poll_id)
        poll.record_owner_deletion(actor_id)
        self._polls.delete(poll.id)
        events: list[DomainEvent] = poll.pull_events()
        self._dispatcher.dispatch(events)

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
