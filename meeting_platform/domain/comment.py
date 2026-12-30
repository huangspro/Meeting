# Features: Defines structured issue comments.

"""Comment domain entity."""

from dataclasses import dataclass, field

from meeting_platform.domain.enums import CommentType
from meeting_platform.domain.errors import PermissionDenied, ValidationError
from meeting_platform.domain.events import (
    CommentAdded,
    CommentDeleted,
    DomainEvent,
    now_utc,
)
from meeting_platform.utils import new_id


@dataclass
class Comment:
    """A structured contribution in an issue discussion."""

    id: str
    issue_id: str
    author_id: str
    comment_type: CommentType
    text: str
    attachment_names: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    _events: list[DomainEvent] = field(
        default_factory=list, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Checks comment type and content."""

        if not self.issue_id or not self.author_id:
            raise ValidationError("消息必须关联议题和作者。")
        if not isinstance(self.comment_type, CommentType):
            raise ValidationError("必须选择有效的消息类型。")
        if not self.text.strip():
            raise ValidationError("消息内容不能为空。")

    @classmethod
    def create(
        cls,
        issue_id: str,
        author_id: str,
        comment_type: CommentType,
        text: str,
        attachment_names: list[str] | None = None,
    ) -> "Comment":
        """Creates a typed comment and records its event.

        Example:
            comment = Comment.create(
                issue_id, member_id, CommentType.PROPOSAL, "Use option A"
            )
        """

        names: list[str] = [
            name.strip() for name in attachment_names or [] if name.strip()
        ]
        comment: Comment = cls(
            id=new_id(),
            issue_id=issue_id,
            author_id=author_id,
            comment_type=comment_type,
            text=text.strip(),
            attachment_names=names,
        )
        comment._events.append(
            CommentAdded(
                actor_id=author_id,
                occurred_at=now_utc(),
                issue_id=issue_id,
                comment_id=comment.id,
                comment_type=comment_type.value,
            )
        )
        return comment

    def withdraw(self, actor_id: str) -> None:
        """Records withdrawal of a message by its original author."""

        if actor_id != self.author_id:
            raise PermissionDenied("只能撤回自己发送的消息。")
        self._events.append(
            CommentDeleted(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                comment_id=self.id,
                action="withdrawn",
            )
        )

    def record_owner_deletion(self, actor_id: str) -> None:
        """Records deletion of any message by the issue owner."""

        self._events.append(
            CommentDeleted(
                actor_id=actor_id,
                occurred_at=now_utc(),
                issue_id=self.issue_id,
                comment_id=self.id,
                action="deleted",
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        """Returns pending events and clears the event list."""

        events: list[DomainEvent] = list(self._events)
        self._events.clear()
        return events
