# Features: Stores members and meetings in CSV files.

"""CSV member and meeting repositories."""

from meeting_platform.domain.entities import Meeting, Member
from meeting_platform.domain.enums import PlatformPermission
from meeting_platform.domain.repositories import (
    MeetingRepository,
    MemberRepository,
)
from meeting_platform.infrastructure.csv_table import (
    CsvTable,
    decode_list,
    encode_list,
)


class CsvMemberRepository(MemberRepository):
    """Stores members in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the member table."""

        self._table: CsvTable = table

    def get(self, member_id: str) -> Member | None:
        """Returns a member by id."""

        for row in self._table.read():
            if row["id"] == member_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Member]:
        """Returns all members."""

        members: list[Member] = [self._from_row(row) for row in self._table.read()]
        return members

    def save(self, member: Member) -> None:
        """Creates or updates a member."""

        permissions: list[str] = sorted(
            permission.value for permission in member.permissions
        )
        row: dict[str, str] = {
            "id": member.id,
            "username": member.username,
            "display_name": member.display_name,
            "email": member.email,
            "password_hash": member.password_hash,
            "permissions": encode_list(permissions),
            "activity_ids": encode_list(member.activity_ids),
            "online": str(member.online).lower(),
            "created_at": member.created_at,
        }
        self._table.upsert(member.id, row)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Member:
        """Builds a member from a CSV row."""

        permission_values: list[str] = decode_list(row["permissions"])
        return Member(
            id=row["id"],
            username=row["username"],
            display_name=row["display_name"],
            email=row["email"],
            password_hash=row["password_hash"],
            permissions={PlatformPermission(value) for value in permission_values},
            activity_ids=decode_list(row["activity_ids"]),
            online=row["online"] == "true",
            created_at=row["created_at"],
        )


class CsvMeetingRepository(MeetingRepository):
    """Stores meetings in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the meeting table."""

        self._table: CsvTable = table

    def get(self, meeting_id: str) -> Meeting | None:
        """Returns a meeting by id."""

        for row in self._table.read():
            if row["id"] == meeting_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Meeting]:
        """Returns all meetings."""

        meetings: list[Meeting] = [self._from_row(row) for row in self._table.read()]
        return meetings

    def save(self, meeting: Meeting) -> None:
        """Creates or updates a meeting."""

        row: dict[str, str] = {
            "id": meeting.id,
            "title": meeting.title,
            "description": meeting.description,
            "scheduled_start": meeting.scheduled_start,
            "location": meeting.location,
            "duration_minutes": str(meeting.duration_minutes),
            "member_ids": encode_list(meeting.member_ids),
            "root_issue_id": meeting.root_issue_id,
            "created_by": meeting.created_by,
            "created_at": meeting.created_at,
        }
        self._table.upsert(meeting.id, row)

    def delete(self, meeting_id: str) -> None:
        """Deletes a meeting."""

        self._table.delete(meeting_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Meeting:
        """Builds a meeting from a CSV row."""

        return Meeting(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            scheduled_start=row["scheduled_start"],
            location=row["location"],
            duration_minutes=int(row["duration_minutes"]),
            member_ids=set(decode_list(row["member_ids"])),
            root_issue_id=row["root_issue_id"],
            created_by=row["created_by"],
            created_at=row["created_at"],
        )
