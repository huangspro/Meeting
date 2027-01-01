# Features: Stores issues and permission maps in a CSV file.

"""CSV issue repository."""

import json

from meeting_platform.domain.entities import Issue
from meeting_platform.domain.enums import IssuePermission, IssueStatus
from meeting_platform.domain.repositories import IssueRepository
from meeting_platform.infrastructure.csv_table import (
    CsvTable,
    decode_list,
    encode_list,
)


class CsvIssueRepository(IssueRepository):
    """Stores issues in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the issue table."""

        self._table: CsvTable = table

    def get(self, issue_id: str) -> Issue | None:
        """Returns an issue by id."""

        for row in self._table.read():
            if row["id"] == issue_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Issue]:
        """Returns all issues."""

        issues: list[Issue] = [self._from_row(row) for row in self._table.read()]
        return issues

    def save(self, issue: Issue) -> None:
        """Creates or updates an issue."""

        permission_map: dict[str, list[str]] = {
            member_id: sorted(permission.value for permission in permissions)
            for member_id, permissions in issue.permissions.items()
        }
        permissions_json: str = json.dumps(permission_map, ensure_ascii=False)
        row: dict[str, str] = {
            "id": issue.id,
            "meeting_id": issue.meeting_id,
            "parent_issue_id": issue.parent_issue_id or "",
            "title": issue.title,
            "description": issue.description,
            "status": issue.status.value,
            "member_ids": encode_list(issue.member_ids),
            "permissions": permissions_json,
            "child_ids": encode_list(issue.child_ids),
            "conclusion_id": issue.conclusion_id or "",
            "created_by": issue.created_by,
            "created_at": issue.created_at,
            "updated_at": issue.updated_at,
        }
        self._table.upsert(issue.id, row)

    def delete(self, issue_id: str) -> None:
        """Deletes an issue."""

        self._table.delete(issue_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Issue:
        """Builds an issue from a CSV row."""

        raw_permissions: dict[str, list[str]] = json.loads(row["permissions"])
        permissions: dict[str, set[IssuePermission]] = {
            member_id: {IssuePermission(value) for value in values}
            for member_id, values in raw_permissions.items()
        }
        return Issue(
            id=row["id"],
            meeting_id=row["meeting_id"],
            parent_issue_id=row["parent_issue_id"] or None,
            title=row["title"],
            description=row["description"],
            status=IssueStatus(row["status"]),
            member_ids=set(decode_list(row["member_ids"])),
            permissions=permissions,
            child_ids=decode_list(row["child_ids"]),
            conclusion_id=row["conclusion_id"] or None,
            created_by=row["created_by"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
