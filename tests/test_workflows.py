# Features: Tests complete application workflows with CSV persistence.

"""Application workflow tests."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from meeting_platform.api.app import create_app
from meeting_platform.api.services import AppServices
from meeting_platform.domain.entities import (
    Conclusion,
    Issue,
    Meeting,
    Member,
    Poll,
)
from meeting_platform.domain.enums import (
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
)
from meeting_platform.domain.errors import ConflictError, PermissionDenied
from meeting_platform.infrastructure.csv_repositories import CsvStorage


def _services(app_data: dict[str, object]) -> AppServices:
    """Builds services through the normal application factory."""

    services: AppServices = create_app(app_data).extensions["services"]
    return services


class WorkflowTests(unittest.TestCase):
    """Tests coordinated business operations and persistence."""

    def test_csv_storage_creates_missing_files(self) -> None:
        """Creates every CSV file with its header during storage setup."""

        print("[test_workflows] CSV bootstrap")
        with TemporaryDirectory() as data_directory:
            storage: CsvStorage = CsvStorage(data_directory)
            csv_names: tuple[str, ...] = (
                "members.csv",
                "meetings.csv",
                "issues.csv",
                "comments.csv",
                "polls.csv",
                "meeting_join_requests.csv",
                "join_requests.csv",
                "attachments.csv",
                "conclusions.csv",
                "activities.csv",
                "verification_codes.csv",
            )
            for csv_name in csv_names:
                csv_path: Path = Path(data_directory) / csv_name
                self.assertTrue(csv_path.is_file())
                self.assertEqual(
                    csv_path.read_text(encoding="utf-8").splitlines()[0].split(",")[0],
                    "id",
                )
            self.assertEqual(storage.comments.list(), [])
            self.assertEqual(storage.attachments.list(), [])

    def test_complete_issue_workflow_and_csv_persistence(self) -> None:
        """Runs discussion, polling, conclusion, closure, and reopening."""

        print("[test_workflows] complete issue workflow")
        with TemporaryDirectory() as data_directory:
            services: AppServices = _services(
                {"DATA_DIR": data_directory, "SECRET_KEY": "test"}
            )
            alice: Member = services.auth.register(
                "alice", "Alice", "alice@example.com", "password123"
            )
            bob: Member = services.auth.register(
                "bob", "Bob", "bob@example.com", "password456"
            )
            meeting: Meeting = services.meetings.create(
                alice.id,
                "Planning",
                "Quarterly planning",
                "2026-01-10T09:00:00Z",
                "Room A",
                60,
            )
            services.meetings.add_member(alice.id, meeting.id, bob.id)
            root_issue: Issue = services.issues.get(alice.id, meeting.root_issue_id)
            services.issues.add_member(
                alice.id,
                root_issue.id,
                bob.id,
                {
                    IssuePermission.VIEW,
                    IssuePermission.COMMENT,
                    IssuePermission.VOTE,
                    IssuePermission.PROPOSE_CONCLUSION,
                    IssuePermission.CONFIRM_CONCLUSION,
                },
            )
            with self.assertRaises(PermissionDenied):
                services.conclusions.propose(bob.id, root_issue.id, "Member proposal")

            child: Issue = services.issues.create_sub_issue(
                alice.id,
                meeting.id,
                root_issue.id,
                "Budget",
                "Set the budget",
            )
            with self.assertRaises(PermissionDenied):
                services.issues.get(bob.id, child.id)

            services.comments.add(alice.id, child.id, "proposal", "Use the base plan")
            poll: Poll = services.polls.create(
                alice.id, child.id, "Which plan?", ["Base", "Plus"]
            )
            services.polls.vote(alice.id, child.id, poll.id, "option_1")
            services.polls.close(alice.id, child.id, poll.id)

            root_conclusion: Conclusion = services.conclusions.propose(
                alice.id, root_issue.id, "Approve the plan."
            )
            with self.assertRaises(ConflictError):
                services.conclusions.confirm(bob.id, root_issue.id, root_conclusion.id)

            child_conclusion: Conclusion = services.conclusions.propose(
                alice.id, child.id, "Use the base plan."
            )
            services.conclusions.confirm(alice.id, child.id, child_conclusion.id)
            services.issues.close(alice.id, child.id)

            concluded: Issue = services.conclusions.confirm(
                bob.id, root_issue.id, root_conclusion.id
            )
            self.assertIs(concluded.status, IssueStatus.CONCLUDED)
            closed: Issue = services.issues.close(alice.id, root_issue.id)
            self.assertIs(closed.status, IssueStatus.CLOSED)

            reopened: Issue = services.issues.reopen(alice.id, root_issue.id)
            self.assertIs(reopened.status, IssueStatus.OPEN)
            self.assertIsNone(reopened.conclusion_id)

            stored_member: Member = CsvStorage(data_directory).members.get(alice.id)
            self.assertEqual(stored_member.username, "alice")
            self.assertTrue(stored_member.activity_ids)
            stored_conclusion: Conclusion | None = CsvStorage(
                data_directory
            ).conclusions.get(child_conclusion.id)
            self.assertIs(stored_conclusion.status, ConclusionStatus.CONFIRMED)
