# Features: Stores uploaded attachment bytes in issue-specific directories.

"""Filesystem attachment store."""

from pathlib import Path

from meeting_platform.application.ports import AttachmentStore
from meeting_platform.domain.errors import ValidationError


class FilesystemAttachmentStore(AttachmentStore):
    """Stores each issue's files in its own folder under one root."""

    def __init__(self, root_directory: str | Path) -> None:
        """Stores the attachment root directory."""

        self._root: Path = Path(root_directory)

    def save(self, issue_id: str, stored_name: str, content: bytes) -> None:
        """Writes one file into the issue folder."""

        target: Path = self._safe_target(issue_id, stored_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path = target.with_name(f".{target.name}.tmp")
        temporary.write_bytes(content)
        temporary.replace(target)

    def delete(self, issue_id: str, stored_name: str) -> None:
        """Deletes one stored file when it exists."""

        target: Path = self._safe_target(issue_id, stored_name)
        target.unlink(missing_ok=True)

    def path(self, issue_id: str, stored_name: str) -> Path:
        """Returns the safe path of one stored file."""

        return self._safe_target(issue_id, stored_name)

    def _safe_target(self, issue_id: str, stored_name: str) -> Path:
        """Prevents folder traversal while resolving an attachment path."""

        if not issue_id or Path(issue_id).name != issue_id:
            raise ValidationError("议题附件目录无效。")
        if not stored_name or Path(stored_name).name != stored_name:
            raise ValidationError("附件文件名无效。")
        folder: Path = self._root / issue_id
        target: Path = folder / stored_name
        if target.parent.resolve() != folder.resolve():
            raise ValidationError("附件路径无效。")
        return target
