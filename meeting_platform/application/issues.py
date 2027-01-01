# Features: Implements issue hierarchy, permissions, and lifecycle workflows.

"""Issue application service."""

from dataclasses import dataclass

from meeting_platform.application.access import (
    ensure_issue_access,
    ensure_meeting_member,
    ensure_parent_open,
    load_child_statuses,
    require_issue,
    require_meeting,
    require_member,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.domain.entities import Issue, JoinRequest, Meeting, Member
from meeting_platform.domain.enums import (
    IssuePermission,
    IssueStatus,
    JoinRequestStatus,
)
from meeting_platform.domain.errors import (
    ConflictError,
    NotFoundError,
    PermissionDenied,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    IssueRepository,
    JoinRequestRepository,
    MeetingRepository,
    MemberRepository,
)


@dataclass
class IssueTreeNode:
    """One visible issue and its visible child nodes."""

    issue: Issue
    children: list["IssueTreeNode"]


class IssueService:
    """Coordinates issue operations."""

    def __init__(
        self,
        members: MemberRepository,
        meetings: MeetingRepository,
        issues: IssueRepository,
        dispatcher: EventDispatcher,
        join_requests: JoinRequestRepository | None = None,
    ) -> None:
        """Stores issue dependencies."""

        self._members: MemberRepository = members
        self._meetings: MeetingRepository = meetings
        self._issues: IssueRepository = issues
        self._dispatcher: EventDispatcher = dispatcher
        self._join_requests: JoinRequestRepository | None = join_requests

    def create_sub_issue(
        self,
        actor_id: str,
        meeting_id: str,
        parent_issue_id: str,
        title: str,
        description: str,
    ) -> Issue:
        """Creates a child issue under an open parent.

        Example:
            child = issues.create_sub_issue(
                actor_id, meeting_id, root_id, "Budget", "Set limits."
            )
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        ensure_meeting_member(meeting, actor_id)
        parent: Issue = require_issue(self._issues, parent_issue_id)
        if parent.meeting_id != meeting_id:
            raise NotFoundError("父议题属于其他会议。")
        ensure_issue_access(parent, actor_id, IssuePermission.CREATE_SUB_ISSUE)
        parent.require_open()

        child: Issue = Issue.create(
            meeting_id=meeting_id,
            parent_issue_id=parent.id,
            title=title,
            description=description,
            creator_id=actor_id,
        )
        parent.add_child(actor_id, child.id)
        self._issues.save(child)
        self._issues.save(parent)
        events: list[DomainEvent] = child.pull_events()
        events.extend(parent.pull_events())
        self._dispatcher.dispatch(events)
        return child

    def get(self, actor_id: str, issue_id: str) -> Issue:
        """Returns an issue to a member with view permission."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        return issue

    def get_if_visible(self, actor_id: str, issue_id: str) -> Issue | None:
        """Returns an issue only when the actor can view it."""

        issue: Issue | None = self._issues.get(issue_id)
        if issue is None or not self._can_view(issue, actor_id):
            return None
        return issue

    def has_permission(
        self, actor_id: str, issue_id: str, permission: IssuePermission
    ) -> bool:
        """Checks one permission without raising an authorization error."""

        issue: Issue | None = self._issues.get(issue_id)
        if issue is None or actor_id not in issue.member_ids:
            return False
        granted: set[IssuePermission] = issue.permissions.get(actor_id, set())
        return permission in granted

    def tree_for_issue(self, actor_id: str, issue_id: str) -> IssueTreeNode:
        """Builds the visible tree using the highest accessible ancestor.

        Example:
            tree = issues.tree_for_issue(member_id, selected_issue.id)
        """

        selected: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(selected, actor_id, IssuePermission.VIEW)
        root: Issue = selected
        current: Issue = selected
        while current.parent_issue_id is not None:
            parent: Issue = require_issue(self._issues, current.parent_issue_id)
            if not self._can_view(parent, actor_id):
                break
            root = parent
            current = parent
        return self._build_tree(actor_id, root)

    def update(
        self, actor_id: str, issue_id: str, title: str, description: str
    ) -> Issue:
        """Updates the title and description of an open issue."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_parent_open(self._issues, issue)
        issue.update_details(actor_id, title, description)
        self._issues.save(issue)
        events: list[DomainEvent] = issue.pull_events()
        self._dispatcher.dispatch(events)
        return issue

    def add_member(
        self,
        actor_id: str,
        issue_id: str,
        member_id: str,
        permissions: set[IssuePermission] | None = None,
    ) -> Issue:
        """Adds a meeting member to an issue with explicit permissions.

        Example:
            issues.add_member(
                owner_id, issue_id, member_id, {IssuePermission.VIEW,
                IssuePermission.COMMENT}
            )
        """

        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        issue.require_open()
        require_member(self._members, member_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        ensure_meeting_member(meeting, member_id)
        default_permissions: set[IssuePermission] = self._default_member_permissions()
        effective_permissions: set[IssuePermission] = (
            set(permissions) if permissions is not None else default_permissions
        )
        effective_permissions.add(IssuePermission.VIEW)
        issue.add_member(actor_id, member_id, effective_permissions)
        self._issues.save(issue)
        events: list[DomainEvent] = issue.pull_events()
        self._dispatcher.dispatch(events)
        return issue

    def add_member_by_username(
        self, actor_id: str, issue_id: str, username: str
    ) -> Issue:
        """Adds a registered user to the meeting and current issue.

        Existing issue permissions are preserved when the user already
        belongs to the issue.

        Example:
            issues.add_member_by_username(owner_id, issue.id, "alice")
        """

        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        issue.require_open()
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        ensure_meeting_member(meeting, actor_id)
        clean_username: str = username.strip().casefold()
        target: Member | None = None
        for member in self._members.list():
            if member.username.casefold() == clean_username:
                target = member
                break
        if target is None:
            raise NotFoundError("未找到该用户名对应的成员。")

        events: list[DomainEvent] = []
        if target.id not in meeting.member_ids:
            meeting.add_member(actor_id, target.id)
            self._meetings.save(meeting)
            events.extend(meeting.pull_events())
        if target.id not in issue.member_ids:
            issue.add_member(
                actor_id,
                target.id,
                self._default_member_permissions(),
            )
            self._issues.save(issue)
            events.extend(issue.pull_events())
        self._dispatcher.dispatch(events)
        return issue

    def request_join(self, actor_id: str, issue_id: str) -> JoinRequest:
        """Creates a join request for a member of the issue's meeting."""

        repository: JoinRequestRepository = self._require_join_requests()
        issue: Issue = require_issue(self._issues, issue_id)
        require_member(self._members, actor_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        ensure_meeting_member(meeting, actor_id)
        issue.require_open()
        if actor_id in issue.member_ids:
            raise ConflictError("你已经加入此议题。")
        has_pending: bool = any(
            request.issue_id == issue.id
            and request.requester_id == actor_id
            and request.status is JoinRequestStatus.PENDING
            for request in repository.list()
        )
        if has_pending:
            raise ConflictError("你已提交过加入申请，请等待议题创建者处理。")
        request: JoinRequest = JoinRequest.create(issue.id, actor_id)
        repository.save(request)
        events: list[DomainEvent] = request.pull_events()
        self._dispatcher.dispatch(events)
        return request

    def get_join_target(self, actor_id: str, issue_id: str) -> Issue:
        """Returns an issue to a meeting member who may request access."""

        issue: Issue = require_issue(self._issues, issue_id)
        require_member(self._members, actor_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        if actor_id not in meeting.member_ids:
            raise PermissionDenied("该成员不属于此会议。")
        return issue

    def latest_join_request(
        self,
        actor_id: str,
        issue_id: str,
    ) -> JoinRequest | None:
        """Returns the member's most recent request for a join target."""

        repository: JoinRequestRepository = self._require_join_requests()
        issue: Issue = require_issue(self._issues, issue_id)
        require_member(self._members, actor_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        ensure_meeting_member(meeting, actor_id)
        matching: list[JoinRequest] = [
            request
            for request in repository.list()
            if request.issue_id == issue.id and request.requester_id == actor_id
        ]
        if not matching:
            return None
        return max(matching, key=lambda request: request.created_at)

    def list_join_requests(self, actor_id: str, issue_id: str) -> list[JoinRequest]:
        """Lists join requests for an issue visible to an issue member."""

        repository: JoinRequestRepository = self._require_join_requests()
        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        return [
            request for request in repository.list() if request.issue_id == issue.id
        ]

    def approve_join_request(
        self,
        actor_id: str,
        issue_id: str,
        request_id: str,
    ) -> Issue:
        """Approves a pending request and adds the requester to the issue."""

        repository: JoinRequestRepository = self._require_join_requests()
        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        request: JoinRequest = self._require_join_request(issue, request_id)
        request.require_pending()
        target: Member = require_member(self._members, request.requester_id)
        meeting: Meeting = require_meeting(self._meetings, issue.meeting_id)
        ensure_meeting_member(meeting, target.id)
        issue.add_member(actor_id, target.id, self._default_member_permissions())
        request.approve(actor_id)
        self._issues.save(issue)
        repository.save(request)
        events: list[DomainEvent] = issue.pull_events()
        events.extend(request.pull_events())
        self._dispatcher.dispatch(events)
        return issue

    def reject_join_request(
        self,
        actor_id: str,
        issue_id: str,
        request_id: str,
    ) -> JoinRequest:
        """Rejects a pending request when requested by the issue owner."""

        repository: JoinRequestRepository = self._require_join_requests()
        issue: Issue = require_issue(self._issues, issue_id)
        issue.require_owner(actor_id)
        request: JoinRequest = self._require_join_request(issue, request_id)
        request.reject(actor_id)
        repository.save(request)
        events: list[DomainEvent] = request.pull_events()
        self._dispatcher.dispatch(events)
        return request

    def remove_member(self, actor_id: str, issue_id: str, member_id: str) -> Issue:
        """Removes a non-creator member from an issue."""

        issue: Issue = require_issue(self._issues, issue_id)
        issue.remove_member(actor_id, member_id)
        self._issues.save(issue)
        events: list[DomainEvent] = issue.pull_events()
        self._dispatcher.dispatch(events)
        return issue

    def close(self, actor_id: str, issue_id: str) -> Issue:
        """Closes a concluded issue after all children are closed."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_parent_open(self._issues, issue)
        statuses: dict[str, IssueStatus] = load_child_statuses(self._issues, issue)
        issue.close(actor_id, statuses)
        self._issues.save(issue)
        events: list[DomainEvent] = issue.pull_events()
        self._dispatcher.dispatch(events)
        return issue

    def reopen(self, actor_id: str, issue_id: str) -> Issue:
        """Reopens an issue when its parent hierarchy allows it.

        Example:
            reopened = issues.reopen(owner_id, closed_issue_id)
        """

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_parent_open(self._issues, issue)
        issue.reopen(actor_id)
        self._issues.save(issue)
        events: list[DomainEvent] = issue.pull_events()
        self._dispatcher.dispatch(events)
        return issue

    def list_children(self, actor_id: str, issue_id: str) -> list[Issue]:
        """Returns child issues visible to an issue member."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        children: list[Issue] = [
            require_issue(self._issues, child_id) for child_id in issue.child_ids
        ]
        for child in children:
            ensure_issue_access(child, actor_id, IssuePermission.VIEW)
        return children

    def _build_tree(self, actor_id: str, issue: Issue) -> IssueTreeNode:
        """Builds one branch of the visible issue tree."""

        children: list[IssueTreeNode] = []
        for child_id in issue.child_ids:
            child: Issue | None = self._issues.get(child_id)
            if child is None or not self._can_view(child, actor_id):
                continue
            children.append(self._build_tree(actor_id, child))
        return IssueTreeNode(issue=issue, children=children)

    def _require_join_requests(self) -> JoinRequestRepository:
        """Returns the configured join request repository."""

        if self._join_requests is None:
            raise RuntimeError("加入申请存储尚未配置。")
        return self._join_requests

    def _require_join_request(
        self,
        issue: Issue,
        request_id: str,
    ) -> JoinRequest:
        """Returns a join request belonging to one issue."""

        request: JoinRequest | None = self._require_join_requests().get(request_id)
        if request is None or request.issue_id != issue.id:
            raise NotFoundError("未在该议题中找到加入申请。")
        return request

    @staticmethod
    def _default_member_permissions() -> set[IssuePermission]:
        """Returns permissions assigned to a newly added issue member."""

        return {
            IssuePermission.VIEW,
            IssuePermission.COMMENT,
            IssuePermission.VOTE,
            IssuePermission.CONFIRM_CONCLUSION,
        }

    @staticmethod
    def _can_view(issue: Issue, actor_id: str) -> bool:
        """Checks issue membership and view permission."""

        if actor_id not in issue.member_ids:
            return False
        granted: set[IssuePermission] = issue.permissions.get(actor_id, set())
        return IssuePermission.VIEW in granted
