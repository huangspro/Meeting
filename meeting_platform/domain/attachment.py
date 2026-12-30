# Features: Defines metadata for files attached to issue messages.

"""Attachment domain entity."""

import re
from dataclasses import dataclass, field

from meeting_platform.domain.errors import ValidationError
from meeting_platform.domain.events import now_utc
from meeting_platform.utils import new_id


@dataclass
class Attachment:
    """A stored file linked to one comment in an issue."""

    id: str
    issue_id: str
    comment_id: str
    uploader_id: str
    original_name: str
    stored_name: str
    content_type: str
    size: int
    created_at: str = field(default_factory=now_utc)

    def __post_init__(self) -> None:
        """Checks the fields required to locate and display a file."""

        self.original_name = self.original_name.strip()
        normalized_type: str = self.content_type.split(";", 1)[0].strip().lower()
        if not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", normalized_type):
            normalized_type = "application/octet-stream"
        self.content_type = normalized_type
        required: tuple[str, ...] = (
            self.id,
            self.issue_id,
            self.comment_id,
            self.uploader_id,
            self.original_name,
            self.stored_name,
        )
        if not all(required):
            raise ValidationError("附件信息不完整。")
        if self.size < 0:
            raise ValidationError("附件大小不能为负数。")

    @classmethod
    def create(
        cls,
        issue_id: str,
        comment_id: str,
        uploader_id: str,
        original_name: str,
        stored_name: str,
        content_type: str,
        size: int,
    ) -> "Attachment":
        """Creates attachment metadata for a file already written to storage."""

        return cls(
            id=new_id(),
            issue_id=issue_id,
            comment_id=comment_id,
            uploader_id=uploader_id,
            original_name=original_name.strip(),
            stored_name=stored_name,
            content_type=content_type,
            size=size,
        )
