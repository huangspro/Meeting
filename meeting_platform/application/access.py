# Features: Provides common lookup and authorization checks for services.

"""Application access helpers."""

from meeting_platform.domain.entities import Issue, Meeting, Member
from meeting_platform.domain.enums import IssuePermission, IssueStatus
from meeting_platform.domain.errors import ConflictError, NotFoundError
from meeting_platform.domain.repositories import (
    IssueRepository,
    MeetingRepository,
    MemberRepository,
)


def require_member(members: MemberRepository, member_id: str) -> Member:
    """Returns a member or raises a not-found error."""

    member: Member | None = members.get(member_id)
    if member is None:
        raise NotFoundError("未找到成员。")
    return member


def require_meeting(meetings: MeetingRepository, meeting_id: str) -> Meeting:
    """Returns a meeting or raises a not-found error."""

    meeting: Meeting | None = meetings.get(meeting_id)
    if meeting is None:
        raise NotFoundError("未找到会议。")
    return meeting


def require_issue(issues: IssueRepository, issue_id: str) -> Issue:
    """Returns an issue or raises a not-found error."""

    issue: Issue | None = issues.get(issue_id)
    if issue is None:
        raise NotFoundError("未找到议题。")
    return issue


def ensure_issue_access(
    issue: Issue,
    member_id: str,
    permission: IssuePermission | None = None,
) -> None:
    """Checks issue membership and an optional permission."""

    if permission is None:
        issue.require_member(member_id)
        return
    issue.require_permission(member_id, permission)


def ensure_meeting_member(meeting: Meeting, member_id: str) -> None:
    """Checks that a member belongs to a meeting."""

    if member_id not in meeting.member_ids:
        raise ConflictError("该成员不属于此会议。")


def ensure_parent_open(issues: IssueRepository, issue: Issue) -> None:
    """Rejects changes while the parent issue is concluded or closed."""

    if issue.parent_issue_id is None:
        return
    parent: Issue = require_issue(issues, issue.parent_issue_id)
    if parent.status is not IssueStatus.OPEN:
        raise ConflictError("父议题必须处于开放状态才能执行此操作。")


def load_child_statuses(
    issues: IssueRepository, issue: Issue
) -> dict[str, IssueStatus]:
    """Loads current statuses for every linked child issue."""

    statuses: dict[str, IssueStatus] = {}
    for child_id in issue.child_ids:
        child: Issue = require_issue(issues, child_id)
        statuses[child.id] = child.status
    return statuses
