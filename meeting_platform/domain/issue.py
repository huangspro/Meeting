# Features: Defines the Issue entity with hierarchy and lifecycle rules.

"""Issue domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import (
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
)
from meeting_platform.domain.errors import (
    ConflictError,
    PermissionDenied,
    ValidationError,
)
from meeting_platform.domain.events import (
    DomainEvent,
    IssueClosed,
    IssueConcluded,
    IssueCreated,
    IssueMemberChanged,
    IssueReopened,
    IssueUpdated,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Issue:
    """An issue with its own members, permissions, and lifecycle."""

    id: str
    meeting_id: str
    parent_issue_id: str | None
    title: str
    description: str
    status: IssueStatus
    member_ids: set[str]
    permissions: dict[str, set[IssuePermission]]
    child_ids: list[str] = field(default_factory=list)
    conclusion_id: str | None = None
    created_by: str = ""
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Checks required issue fields and creator ownership."""

        if not self.id or not self.meeting_id or not self.title.strip():
            raise ValidationError("议题 ID、所属会议和标题为必填项。")
        if self.parent_issue_id == self.id:
            raise ValidationError("议题不能将自身设为父议题。")
        if self.created_by not in self.member_ids:
            raise ConflictError("议题创建者必须是议题成员。")

    @classmethod
    def create(
        cls,
        meeting_id: str,
        parent_issue_id: str | None,
        title: str,
        description: str,
        creator_id: str,
    ) -> "Issue":
        """Creates an issue where the creator receives all permissions.

        Example:
            issue = Issue.create(
                meeting_id, None, "Budget", "Set the budget.", creator_id
            )
        """

        permissions: set[IssuePermission] = set(IssuePermission)
        issue: Issue = cls(
            id=new_id(),
            meeting_id=meeting_id,
            parent_issue_id=parent_issue_id,
            title=title.strip(),
            description=description.strip(),
            status=IssueStatus.OPEN,
            member_ids={creator_id},
            permissions={creator_id: permissions},
            created_by=creator_id,
        )
        issue._events.append(
            IssueCreated(
                actor_id=creator_id,
                occurred_at=now_utc(),
                issue_id=issue.id,
                meeting_id=meeting_id,
                parent_issue_id=parent_issue_id or "",
                title=issue.title,
            )
        )
        return issue

    def require_member(self, member_id: str) -> None:
        """Rejects a member who does not belong to this issue."""

        if member_id not in self.member_ids:
            raise PermissionDenied("该成员未加入此议题。")

    def require_owner(self, member_id: str) -> None:
        """Rejects anyone other than the issue creator for owner-only actions."""

        # Ownership checks are independent of the configurable permission map.
        if member_id != self.created_by:
            raise PermissionDenied("只有议题创建者可以执行此操作。")

    def require_permission(self, member_id: str, permission: IssuePermission) -> None:
        """Checks issue membership and one operation permission."""

        self.require_member(member_id)
        granted: set[IssuePermission] = self.permissions.get(member_id, set())
        if permission not in granted:
            raise PermissionDenied("缺少执行此操作所需的权限。")

    def require_open(self) -> None:
        """Rejects changes on an issue that is not open."""

        if self.status is not IssueStatus.OPEN:
            raise ConflictError("议题必须处于开放状态才能执行此操作。")

    def update_details(self, actor_id: str, title: str, description: str) -> None:
        """Updates an open issue while enforcing edit permission.

        Example:
            issue.update_details(member_id, "New title", "New description")
        """

        self.require_permission(actor_id, IssuePermission.EDIT)
        self.require_open()
        if not title.strip():
            raise ValidationError("议题标题为必填项。")
        self.title = title.strip()
        self.description = description.strip()
        self.updated_at = now_utc()
        self._events.append(
            IssueUpdated(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
                action="details_updated",
            )
        )

    def add_child(self, actor_id: str, child_issue_id: str) -> None:
        """Links a new child to an open issue.

        Example:
            parent.add_child(member_id, child.id)
        """

        self.require_permission(actor_id, IssuePermission.CREATE_SUB_ISSUE)
        self.require_open()
        if child_issue_id in self.child_ids:
            raise ConflictError("子议题已关联。")
        self.child_ids.append(child_issue_id)
        self.updated_at = now_utc()
        self._events.append(
            IssueUpdated(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
                action="sub_issue_added",
            )
        )

    def add_member(
        self,
        actor_id: str,
        member_id: str,
        member_permissions: set[IssuePermission],
    ) -> None:
        """Assigns an issue member and their permissions.

        Example:
            issue.add_member(owner_id, member_id, {IssuePermission.VIEW})
        """

        # Only the creator can add members to an open issue.
        self.require_owner(actor_id)
        self.require_open()
        self.member_ids.add(member_id)
        self.permissions[member_id] = set(member_permissions)
        self.updated_at = now_utc()
        self._events.append(
            IssueMemberChanged(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
                member_id=member_id,
                action="added",
            )
        )

    def remove_member(self, actor_id: str, member_id: str) -> None:
        """Removes an issue member while preserving the creator."""

        # Only the creator may remove issue members.
        self.require_owner(actor_id)
        if member_id == self.created_by:
            raise ConflictError("无法移除议题创建者。")
        if member_id not in self.member_ids:
            raise ConflictError("该成员未加入此议题。")
        self.member_ids.remove(member_id)
        self.permissions.pop(member_id, None)
        self.updated_at = now_utc()
        self._events.append(
            IssueMemberChanged(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
                member_id=member_id,
                action="removed",
            )
        )

    def set_active_conclusion(self, actor_id: str, conclusion_id: str) -> None:
        """Sets the conclusion currently proposed for confirmation."""

        self.require_owner(actor_id)
        self.require_open()
        self.conclusion_id = conclusion_id
        self.updated_at = now_utc()

    def _check_children_closed(self, child_statuses: dict[str, IssueStatus]) -> None:
        """Checks that every linked child exists and is closed."""

        has_all_children: bool = all(
            child_id in child_statuses for child_id in self.child_ids
        )
        all_closed: bool = all(
            child_statuses.get(child_id) is IssueStatus.CLOSED
            for child_id in self.child_ids
        )
        if not has_all_children or not all_closed:
            raise ConflictError("必须先完成并关闭所有子议题。")

    def mark_concluded(
        self,
        actor_id: str,
        conclusion_id: str,
        conclusion_status: ConclusionStatus,
        child_statuses: dict[str, IssueStatus],
    ) -> None:
        """Moves an issue to concluded after child and conclusion checks.

        Example:
            issue.mark_concluded(
                member_id,
                active_conclusion_id,
                ConclusionStatus.CONFIRMED,
                child_statuses,
            )
        """

        self.require_permission(actor_id, IssuePermission.CONFIRM_CONCLUSION)
        self.require_open()
        if self.conclusion_id != conclusion_id:
            raise ConflictError("该结论不是此议题当前提议的结论。")
        if conclusion_status is not ConclusionStatus.CONFIRMED:
            raise ConflictError("结论必须先经过确认。")
        self._check_children_closed(child_statuses)
        self.status = IssueStatus.CONCLUDED
        self.updated_at = now_utc()
        self._events.append(
            IssueConcluded(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
                conclusion_id=conclusion_id,
            )
        )

    def close(self, actor_id: str, child_statuses: dict[str, IssueStatus]) -> None:
        """Closes a concluded issue when all children remain closed.

        Example:
            issue.close(member_id, {"child-id": IssueStatus.CLOSED})
        """

        self.require_permission(actor_id, IssuePermission.CLOSE)
        if self.status is not IssueStatus.CONCLUDED:
            raise ConflictError("议题必须先形成结论才能关闭。")
        if not self.conclusion_id:
            raise ConflictError("需要已确认的结论。")
        self._check_children_closed(child_statuses)
        self.status = IssueStatus.CLOSED
        self.updated_at = now_utc()
        self._events.append(
            IssueClosed(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
            )
        )

    def reopen(self, actor_id: str) -> None:
        """Reopens an issue and removes its active conclusion reference."""

        self.require_permission(actor_id, IssuePermission.REOPEN)
        if self.status is IssueStatus.OPEN:
            raise ConflictError("议题已经处于开放状态。")
        self.status = IssueStatus.OPEN
        self.conclusion_id = None
        self.updated_at = now_utc()
        self._events.append(
            IssueReopened(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.id,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
