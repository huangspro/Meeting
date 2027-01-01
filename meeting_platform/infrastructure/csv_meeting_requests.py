# Features: Stores meeting entry requests in a CSV file.

"""CSV meeting request repository."""

from meeting_platform.domain.entities import MeetingJoinRequest
from meeting_platform.domain.enums import JoinRequestStatus
from meeting_platform.domain.repositories import MeetingJoinRequestRepository
from meeting_platform.infrastructure.csv_table import CsvTable


class CsvMeetingJoinRequestRepository(MeetingJoinRequestRepository):
    """Stores requests to enter meetings."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the request table."""

        self._table: CsvTable = table

    def get(self, request_id: str) -> MeetingJoinRequest | None:
        """Returns a meeting request by id."""

        for row in self._table.read():
            if row["id"] == request_id:
                return self._from_row(row)
        return None

    def list(self) -> list[MeetingJoinRequest]:
        """Returns all meeting requests."""

        return [self._from_row(row) for row in self._table.read()]

    def save(self, request: MeetingJoinRequest) -> None:
        """Creates or updates a meeting request."""

        row: dict[str, str] = {
            "id": request.id,
            "meeting_id": request.meeting_id,
            "requester_id": request.requester_id,
            "status": request.status.value,
            "created_at": request.created_at,
            "resolved_at": request.resolved_at or "",
            "resolved_by": request.resolved_by or "",
        }
        self._table.upsert(request.id, row)

    def delete(self, request_id: str) -> None:
        """Deletes a meeting join request."""

        self._table.delete(request_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> MeetingJoinRequest:
        """Builds a meeting request from a CSV row."""

        return MeetingJoinRequest(
            id=row["id"],
            meeting_id=row["meeting_id"],
            requester_id=row["requester_id"],
            status=JoinRequestStatus(row["status"]),
            created_at=row["created_at"],
            resolved_at=row["resolved_at"] or None,
            resolved_by=row["resolved_by"] or None,
        )
