# Features: Stores issue join requests in a CSV file.

"""CSV join request repository."""

from meeting_platform.domain.entities import JoinRequest
from meeting_platform.domain.enums import JoinRequestStatus
from meeting_platform.domain.repositories import JoinRequestRepository
from meeting_platform.infrastructure.csv_table import CsvTable


class CsvJoinRequestRepository(JoinRequestRepository):
    """Stores issue membership requests in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the join request table."""

        self._table: CsvTable = table

    def get(self, request_id: str) -> JoinRequest | None:
        """Returns a join request by id."""

        for row in self._table.read():
            if row["id"] == request_id:
                return self._from_row(row)
        return None

    def list(self) -> list[JoinRequest]:
        """Returns all join requests."""

        return [self._from_row(row) for row in self._table.read()]

    def save(self, join_request: JoinRequest) -> None:
        """Creates or updates a join request."""

        row: dict[str, str] = {
            "id": join_request.id,
            "issue_id": join_request.issue_id,
            "requester_id": join_request.requester_id,
            "status": join_request.status.value,
            "created_at": join_request.created_at,
            "resolved_at": join_request.resolved_at or "",
            "resolved_by": join_request.resolved_by or "",
        }
        self._table.upsert(join_request.id, row)

    def delete(self, request_id: str) -> None:
        """Deletes an issue join request."""

        self._table.delete(request_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> JoinRequest:
        """Builds a join request from a CSV row."""

        return JoinRequest(
            id=row["id"],
            issue_id=row["issue_id"],
            requester_id=row["requester_id"],
            status=JoinRequestStatus(row["status"]),
            created_at=row["created_at"],
            resolved_at=row["resolved_at"] or None,
            resolved_by=row["resolved_by"] or None,
        )
