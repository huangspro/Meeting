# Features: Groups CSV repository adapters for one data directory.

"""CSV storage composition."""

from pathlib import Path

from meeting_platform.infrastructure.csv_attachments import CsvAttachmentRepository
from meeting_platform.infrastructure.csv_conclusion_activity import (
    CsvActivityRepository,
    CsvConclusionRepository,
)
from meeting_platform.infrastructure.csv_discussions import (
    CsvCommentRepository,
    CsvPollRepository,
)
from meeting_platform.infrastructure.csv_issue import CsvIssueRepository
from meeting_platform.infrastructure.csv_member_meeting import (
    CsvMeetingRepository,
    CsvMemberRepository,
)
from meeting_platform.infrastructure.csv_meeting_requests import (
    CsvMeetingJoinRequestRepository,
)
from meeting_platform.infrastructure.csv_memberships import CsvJoinRequestRepository
from meeting_platform.infrastructure.csv_table import CsvTable
from meeting_platform.infrastructure.csv_verification import (
    CsvVerificationCodeRepository,
)


class CsvStorage:
    """Groups all CSV repository adapters for one data directory."""

    members: CsvMemberRepository
    meetings: CsvMeetingRepository
    meeting_join_requests: CsvMeetingJoinRequestRepository
    issues: CsvIssueRepository
    comments: CsvCommentRepository
    polls: CsvPollRepository
    join_requests: CsvJoinRequestRepository
    attachments: CsvAttachmentRepository
    conclusions: CsvConclusionRepository
    activities: CsvActivityRepository
    verification_codes: CsvVerificationCodeRepository

    def __init__(self, data_directory: str | Path) -> None:
        """Creates CSV repositories in a data directory.

        Example:
            storage = CsvStorage("data")
            storage.members.list()
        """

        directory: Path = Path(data_directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.members = CsvMemberRepository(
            CsvTable(
                directory / "members.csv",
                (
                    "id",
                    "username",
                    "display_name",
                    "email",
                    "password_hash",
                    "permissions",
                    "activity_ids",
                    "online",
                    "created_at",
                ),
            )
        )
        self.meetings = CsvMeetingRepository(
            CsvTable(
                directory / "meetings.csv",
                (
                    "id",
                    "title",
                    "description",
                    "scheduled_start",
                    "location",
                    "duration_minutes",
                    "member_ids",
                    "root_issue_id",
                    "created_by",
                    "created_at",
                ),
            )
        )
        self.meeting_join_requests = CsvMeetingJoinRequestRepository(
            CsvTable(
                directory / "meeting_join_requests.csv",
                (
                    "id",
                    "meeting_id",
                    "requester_id",
                    "status",
                    "created_at",
                    "resolved_at",
                    "resolved_by",
                ),
            )
        )
        self.issues = CsvIssueRepository(
            CsvTable(
                directory / "issues.csv",
                (
                    "id",
                    "meeting_id",
                    "parent_issue_id",
                    "title",
                    "description",
                    "status",
                    "member_ids",
                    "permissions",
                    "child_ids",
                    "conclusion_id",
                    "created_by",
                    "created_at",
                    "updated_at",
                ),
            )
        )
        self.comments = CsvCommentRepository(
            CsvTable(
                directory / "comments.csv",
                (
                    "id",
                    "issue_id",
                    "author_id",
                    "comment_type",
                    "text",
                    "attachment_names",
                    "created_at",
                ),
            )
        )
        self.polls = CsvPollRepository(
            CsvTable(
                directory / "polls.csv",
                (
                    "id",
                    "issue_id",
                    "created_by",
                    "question",
                    "options",
                    "votes",
                    "status",
                    "created_at",
                    "closed_at",
                ),
            )
        )
        self.join_requests = CsvJoinRequestRepository(
            CsvTable(
                directory / "join_requests.csv",
                (
                    "id",
                    "issue_id",
                    "requester_id",
                    "status",
                    "created_at",
                    "resolved_at",
                    "resolved_by",
                ),
            )
        )
        self.attachments = CsvAttachmentRepository(
            CsvTable(
                directory / "attachments.csv",
                (
                    "id",
                    "issue_id",
                    "comment_id",
                    "uploader_id",
                    "original_name",
                    "stored_name",
                    "content_type",
                    "size",
                    "created_at",
                ),
            )
        )
        self.conclusions = CsvConclusionRepository(
            CsvTable(
                directory / "conclusions.csv",
                (
                    "id",
                    "issue_id",
                    "text",
                    "proposed_by",
                    "status",
                    "confirmed_by",
                    "created_at",
                    "confirmed_at",
                ),
            )
        )
        self.activities = CsvActivityRepository(
            CsvTable(
                directory / "activities.csv",
                (
                    "id",
                    "actor_id",
                    "event_type",
                    "payload",
                    "occurred_at",
                ),
            )
        )
        self.verification_codes = CsvVerificationCodeRepository(
            CsvTable(
                directory / "verification_codes.csv",
                (
                    "id",
                    "email",
                    "purpose",
                    "code_hash",
                    "created_at",
                    "expires_at",
                    "used_at",
                ),
            )
        )
