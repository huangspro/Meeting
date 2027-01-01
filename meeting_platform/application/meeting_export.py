# Features: Builds downloadable JSON archives without changing stored data.

"""Meeting archive JSON service."""

from meeting_platform.application.access import require_meeting
from meeting_platform.domain.entities import Issue, Meeting, Member
from meeting_platform.domain.repositories import (
    AttachmentRepository,
    CommentRepository,
    ConclusionRepository,
    IssueRepository,
    MeetingRepository,
    MemberRepository,
    PollRepository,
)
from meeting_platform.utils import utc_now


class MeetingArchiveService:
    """Builds a nested meeting archive from current repository records."""

    def __init__(
        self,
        members: MemberRepository,
        meetings: MeetingRepository,
        issues: IssueRepository,
        comments: CommentRepository,
        polls: PollRepository,
        conclusions: ConclusionRepository,
        attachments: AttachmentRepository,
    ) -> None:
        """Stores archive dependencies."""

        self._members: MemberRepository = members
        self._meetings: MeetingRepository = meetings
        self._issues: IssueRepository = issues
        self._comments: CommentRepository = comments
        self._polls: PollRepository = polls
        self._conclusions: ConclusionRepository = conclusions
        self._attachments: AttachmentRepository = attachments

    def build(self, actor_id: str, meeting_id: str) -> dict[str, object]:
        """Returns a complete JSON-ready archive for one meeting.

        Example:
            archive = archives.build(owner.id, meeting.id)
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        meeting.require_owner(actor_id)
        issues: list[Issue] = [
            issue for issue in self._issues.list() if issue.meeting_id == meeting.id
        ]
        issues_by_id: dict[str, Issue] = {issue.id: issue for issue in issues}
        member_ids: set[str] = set(meeting.member_ids)
        for issue in issues:
            member_ids.update(issue.member_ids)
        members: list[dict[str, str]] = []
        for member_id in sorted(member_ids):
            member: Member | None = self._members.get(member_id)
            if member is not None:
                members.append(
                    {
                        "id": member.id,
                        "username": member.username,
                        "display_name": member.display_name,
                        "email": member.email,
                    }
                )
        root: Issue | None = issues_by_id.get(meeting.root_issue_id)
        return {
            "format": "meeting-archive",
            "version": 1,
            "exported_at": utc_now(),
            "meeting": {
                "id": meeting.id,
                "title": meeting.title,
                "description": meeting.description,
                "scheduled_start": meeting.scheduled_start,
                "location": meeting.location,
                "duration_minutes": meeting.duration_minutes,
                "member_ids": sorted(meeting.member_ids),
                "root_issue_id": meeting.root_issue_id,
                "created_by": meeting.created_by,
                "created_at": meeting.created_at,
            },
            "members": members,
            "issue_tree": self._tree_node(root, issues_by_id) if root else None,
            "issues": [self._issue_record(issue) for issue in issues],
        }

    def _tree_node(
        self,
        issue: Issue,
        issues_by_id: dict[str, Issue],
    ) -> dict[str, object]:
        """Builds the nested issue tree used by the archive."""

        children: list[dict[str, object]] = []
        for child_id in issue.child_ids:
            child: Issue | None = issues_by_id.get(child_id)
            if child is not None:
                children.append(self._tree_node(child, issues_by_id))
        return {
            "id": issue.id,
            "title": issue.title,
            "status": issue.status.value,
            "children": children,
        }

    def _issue_record(self, issue: Issue) -> dict[str, object]:
        """Returns one issue with all records owned by that issue."""

        comments: list[dict[str, object]] = [
            {
                "id": comment.id,
                "author_id": comment.author_id,
                "comment_type": comment.comment_type.value,
                "text": comment.text,
                "attachment_names": list(comment.attachment_names),
                "created_at": comment.created_at,
            }
            for comment in self._comments.list()
            if comment.issue_id == issue.id
        ]
        polls: list[dict[str, object]] = [
            {
                "id": poll.id,
                "created_by": poll.created_by,
                "question": poll.question,
                "options": dict(poll.options),
                "votes": dict(poll.votes),
                "status": poll.status.value,
                "created_at": poll.created_at,
                "closed_at": poll.closed_at,
            }
            for poll in self._polls.list()
            if poll.issue_id == issue.id
        ]
        conclusions: list[dict[str, object]] = [
            {
                "id": conclusion.id,
                "text": conclusion.text,
                "proposed_by": conclusion.proposed_by,
                "status": conclusion.status.value,
                "confirmed_by": sorted(conclusion.confirmed_by),
                "created_at": conclusion.created_at,
                "confirmed_at": conclusion.confirmed_at,
            }
            for conclusion in self._conclusions.list()
            if conclusion.issue_id == issue.id
        ]
        attachments: list[dict[str, object]] = [
            {
                "id": attachment.id,
                "comment_id": attachment.comment_id,
                "uploader_id": attachment.uploader_id,
                "original_name": attachment.original_name,
                "content_type": attachment.content_type,
                "size": attachment.size,
                "created_at": attachment.created_at,
                "download_path": (f"/issues/{issue.id}/attachments/{attachment.id}"),
            }
            for attachment in self._attachments.list()
            if attachment.issue_id == issue.id
        ]
        return {
            "id": issue.id,
            "meeting_id": issue.meeting_id,
            "parent_issue_id": issue.parent_issue_id,
            "title": issue.title,
            "description": issue.description,
            "status": issue.status.value,
            "member_ids": sorted(issue.member_ids),
            "permissions": {
                member_id: sorted(permission.value for permission in values)
                for member_id, values in issue.permissions.items()
            },
            "child_ids": list(issue.child_ids),
            "conclusion_id": issue.conclusion_id,
            "created_by": issue.created_by,
            "created_at": issue.created_at,
            "updated_at": issue.updated_at,
            "comments": comments,
            "polls": polls,
            "conclusions": conclusions,
            "attachments": attachments,
        }
