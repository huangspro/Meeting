# Features: Deletes meetings and issue subtrees with related records.

"""Meeting and issue deletion service."""

from meeting_platform.application.access import require_issue, require_meeting
from meeting_platform.application.ports import AttachmentStore
from meeting_platform.domain.entities import Issue, Meeting
from meeting_platform.domain.errors import ConflictError, PermissionDenied
from meeting_platform.domain.repositories import (
    AttachmentRepository,
    CommentRepository,
    ConclusionRepository,
    IssueRepository,
    JoinRequestRepository,
    MeetingJoinRequestRepository,
    MeetingRepository,
    PollRepository,
)


class DeletionService:
    """Removes complete meetings or issue subtrees."""

    def __init__(
        self,
        meetings: MeetingRepository,
        issues: IssueRepository,
        comments: CommentRepository,
        polls: PollRepository,
        conclusions: ConclusionRepository,
        issue_requests: JoinRequestRepository,
        meeting_requests: MeetingJoinRequestRepository,
        attachments: AttachmentRepository,
        attachment_store: AttachmentStore,
    ) -> None:
        """Stores deletion dependencies."""

        self._meetings: MeetingRepository = meetings
        self._issues: IssueRepository = issues
        self._comments: CommentRepository = comments
        self._polls: PollRepository = polls
        self._conclusions: ConclusionRepository = conclusions
        self._issue_requests: JoinRequestRepository = issue_requests
        self._meeting_requests: MeetingJoinRequestRepository = meeting_requests
        self._attachments: AttachmentRepository = attachments
        self._attachment_store: AttachmentStore = attachment_store

    def delete_meeting(self, actor_id: str, meeting_id: str) -> None:
        """Deletes a meeting and every issue and record inside it.

        Example:
            deletion.delete_meeting(owner.id, meeting.id)
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        meeting.require_owner(actor_id)
        # Delete all issues first so child links cannot point to removed records.
        for issue in self._issues.list():
            if issue.meeting_id == meeting.id:
                self._delete_issue_records(issue)
        for request in self._meeting_requests.list():
            if request.meeting_id == meeting.id:
                self._meeting_requests.delete(request.id)
        self._meetings.delete(meeting.id)

    def delete_issue(self, actor_id: str, issue_id: str) -> None:
        """Deletes one non-root issue and its complete subtree.

        Example:
            deletion.delete_issue(owner.id, child.id)
        """

        issue: Issue = require_issue(self._issues, issue_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        allowed: set[str] = {issue.created_by, meeting.created_by}
        if actor_id not in allowed:
            raise PermissionDenied("只有议题创建者或会议创建者可以删除议题。")
        if issue.id == meeting.root_issue_id:
            raise ConflictError("不能单独删除根议题，请删除整个会议。")
        if issue.parent_issue_id is not None:
            parent: Issue | None = self._issues.get(issue.parent_issue_id)
            if parent is not None and issue.id in parent.child_ids:
                parent.child_ids.remove(issue.id)
                self._issues.save(parent)
        # Removing the root of this subtree removes every linked descendant.
        for current in self._subtree(issue):
            self._delete_issue_records(current)

    def _subtree(self, root: Issue) -> list[Issue]:
        """Returns one issue followed by all linked descendants."""

        result: list[Issue] = []
        pending: list[Issue] = [root]
        seen: set[str] = set()
        while pending:
            current: Issue = pending.pop()
            if current.id in seen:
                continue
            seen.add(current.id)
            result.append(current)
            for child_id in current.child_ids:
                child: Issue | None = self._issues.get(child_id)
                if child is not None:
                    pending.append(child)
        return result

    def _delete_issue_records(self, issue: Issue) -> None:
        """Deletes messages, files, polls, conclusions, requests, and issue data."""

        for attachment in self._attachments.list():
            if attachment.issue_id == issue.id:
                self._attachment_store.delete(
                    attachment.issue_id, attachment.stored_name
                )
                self._attachments.delete(attachment.id)
        for comment in self._comments.list():
            if comment.issue_id == issue.id:
                self._comments.delete(comment.id)
        for poll in self._polls.list():
            if poll.issue_id == issue.id:
                self._polls.delete(poll.id)
        for conclusion in self._conclusions.list():
            if conclusion.issue_id == issue.id:
                self._conclusions.delete(conclusion.id)
        for request in self._issue_requests.list():
            if request.issue_id == issue.id:
                self._issue_requests.delete(request.id)
        self._issues.delete(issue.id)
