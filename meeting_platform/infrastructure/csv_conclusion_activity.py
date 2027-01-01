# Features: Stores conclusions and activity records in CSV files.

"""CSV conclusion and activity repositories."""

import json

from meeting_platform.domain.entities import Activity, Conclusion
from meeting_platform.domain.enums import ConclusionStatus
from meeting_platform.domain.repositories import (
    ActivityRepository,
    ConclusionRepository,
)
from meeting_platform.infrastructure.csv_table import (
    CsvTable,
    decode_list,
    encode_list,
)


class CsvConclusionRepository(ConclusionRepository):
    """Stores conclusions in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the conclusion table."""

        self._table: CsvTable = table

    def get(self, conclusion_id: str) -> Conclusion | None:
        """Returns a conclusion by id."""

        for row in self._table.read():
            if row["id"] == conclusion_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Conclusion]:
        """Returns all conclusions."""

        conclusions: list[Conclusion] = [
            self._from_row(row) for row in self._table.read()
        ]
        return conclusions

    def save(self, conclusion: Conclusion) -> None:
        """Creates or updates a conclusion."""

        row: dict[str, str] = {
            "id": conclusion.id,
            "issue_id": conclusion.issue_id,
            "text": conclusion.text,
            "proposed_by": conclusion.proposed_by,
            "status": conclusion.status.value,
            "confirmed_by": encode_list(conclusion.confirmed_by),
            "created_at": conclusion.created_at,
            "confirmed_at": conclusion.confirmed_at or "",
        }
        self._table.upsert(conclusion.id, row)

    def delete(self, conclusion_id: str) -> None:
        """Deletes a conclusion."""

        self._table.delete(conclusion_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Conclusion:
        """Builds a conclusion from a CSV row."""

        return Conclusion(
            id=row["id"],
            issue_id=row["issue_id"],
            text=row["text"],
            proposed_by=row["proposed_by"],
            status=ConclusionStatus(row["status"]),
            confirmed_by=set(decode_list(row["confirmed_by"])),
            created_at=row["created_at"],
            confirmed_at=row["confirmed_at"] or None,
        )


class CsvActivityRepository(ActivityRepository):
    """Stores activity records in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the activity table."""

        self._table: CsvTable = table

    def list_for_actor(self, actor_id: str) -> list[Activity]:
        """Returns activity records for one actor."""

        activities: list[Activity] = [
            self._from_row(row)
            for row in self._table.read()
            if row["actor_id"] == actor_id
        ]
        return activities

    def save(self, activity: Activity) -> None:
        """Adds an activity record."""

        row: dict[str, str] = {
            "id": activity.id,
            "actor_id": activity.actor_id,
            "event_type": activity.event_type,
            "payload": json.dumps(activity.payload, ensure_ascii=False),
            "occurred_at": activity.occurred_at,
        }
        self._table.upsert(activity.id, row)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Activity:
        """Builds an activity record from a CSV row."""

        payload: dict[str, str] = json.loads(row["payload"])
        return Activity(
            id=row["id"],
            actor_id=row["actor_id"],
            event_type=row["event_type"],
            payload=payload,
            occurred_at=row["occurred_at"],
        )
