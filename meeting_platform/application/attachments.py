# Features: Implements issue-scoped attachment lookup and access checks.

"""Attachment application service."""

from pathlib import Path

from meeting_platform.application.access import (
    ensure_issue_access,
    require_issue,
)
from meeting_platform.application.ports import AttachmentStore
from meeting_platform.domain.entities import Attachment, Issue
from meeting_platform.domain.enums import IssuePermission
from meeting_platform.domain.errors import NotFoundError
from meeting_platform.domain.repositories import (
    AttachmentRepository,
    IssueRepository,
)


class AttachmentService:
    """Returns files belonging to an issue to authorized issue members."""

    def __init__(
        self,
        issues: IssueRepository,
        attachments: AttachmentRepository,
        store: AttachmentStore,
    ) -> None:
        """Stores attachment service dependencies."""

        self._issues: IssueRepository = issues
        self._attachments: AttachmentRepository = attachments
        self._store: AttachmentStore = store

    def list_for_issue(
        self,
        actor_id: str,
        issue_id: str,
    ) -> list[Attachment]:
        """Lists every attachment belonging to an issue."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        return [
            attachment
            for attachment in self._attachments.list()
            if attachment.issue_id == issue.id
        ]

    def get(self, actor_id: str, issue_id: str, attachment_id: str) -> Attachment:
        """Returns one attachment after checking issue membership."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        return self._require_attachment(issue, attachment_id)

    def file_for_view(
        self,
        actor_id: str,
        issue_id: str,
        attachment_id: str,
    ) -> tuple[Attachment, Path]:
        """Returns attachment metadata and its local file path."""

        attachment: Attachment = self.get(actor_id, issue_id, attachment_id)
        path: Path = self._store.path(attachment.issue_id, attachment.stored_name)
        if not path.is_file():
            raise NotFoundError("附件文件不存在。")
        return attachment, path

    def _require_attachment(self, issue: Issue, attachment_id: str) -> Attachment:
        """Returns an attachment that belongs to the requested issue."""

        attachment: Attachment | None = self._attachments.get(attachment_id)
        if attachment is None or attachment.issue_id != issue.id:
            raise NotFoundError("未在该议题中找到附件。")
        return attachment
