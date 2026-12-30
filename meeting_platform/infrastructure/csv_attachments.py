# Features: Stores issue attachment metadata in a CSV file.

"""CSV attachment repository."""

from meeting_platform.domain.entities import Attachment
from meeting_platform.domain.repositories import AttachmentRepository
from meeting_platform.infrastructure.csv_table import CsvTable


class CsvAttachmentRepository(AttachmentRepository):
    """Stores metadata for files kept under issue-specific folders."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the attachment metadata table."""

        self._table: CsvTable = table

    def get(self, attachment_id: str) -> Attachment | None:
        """Returns attachment metadata by id."""

        for row in self._table.read():
            if row["id"] == attachment_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Attachment]:
        """Returns all attachment metadata."""

        return [self._from_row(row) for row in self._table.read()]

    def save(self, attachment: Attachment) -> None:
        """Creates or updates attachment metadata."""

        row: dict[str, str] = {
            "id": attachment.id,
            "issue_id": attachment.issue_id,
            "comment_id": attachment.comment_id,
            "uploader_id": attachment.uploader_id,
            "original_name": attachment.original_name,
            "stored_name": attachment.stored_name,
            "content_type": attachment.content_type,
            "size": str(attachment.size),
            "created_at": attachment.created_at,
        }
        self._table.upsert(attachment.id, row)

    def delete(self, attachment_id: str) -> None:
        """Deletes attachment metadata."""

        self._table.delete(attachment_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Attachment:
        """Builds attachment metadata from a CSV row."""

        return Attachment(
            id=row["id"],
            issue_id=row["issue_id"],
            comment_id=row["comment_id"],
            uploader_id=row["uploader_id"],
            original_name=row["original_name"],
            stored_name=row["stored_name"],
            content_type=row["content_type"],
            size=int(row["size"]),
            created_at=row["created_at"],
        )
