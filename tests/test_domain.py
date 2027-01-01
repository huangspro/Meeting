# Features: Tests core issue, conclusion, and lifecycle rules.

"""Core domain rule tests."""

import unittest

from meeting_platform.domain.entities import (
    Attachment,
    Comment,
    Conclusion,
    Issue,
    JoinRequest,
    Meeting,
    MeetingJoinRequest,
    Member,
    VerificationCode,
)
from meeting_platform.domain.enums import (
    CommentType,
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
    VerificationPurpose,
)
from meeting_platform.domain.errors import (
    ConflictError,
    PermissionDenied,
    ValidationError,
)


class DomainRuleTests(unittest.TestCase):
    """Tests rules that do not depend on storage or Flask."""

    def test_meeting_and_issue_owner_boundaries(self) -> None:
        """Checks owner-only member and conclusion operations."""

        print("[test_domain] meeting and issue ownership")
        owner_id: str = "owner"
        member_id: str = "member"
        meeting: Meeting = Meeting.create(
            "Planning",
            "Owner checks",
            "2027-01-02T10:00",
            "Room A",
            30,
            owner_id,
            "root-id",
        )
        with self.assertRaises(PermissionDenied):
            meeting.add_member(member_id, member_id)
        meeting.add_member(owner_id, member_id)
        self.assertIn(member_id, meeting.member_ids)

        issue: Issue = Issue.create(
            meeting.id, None, "Decision", "Owner checks", owner_id
        )
        issue.add_member(
            owner_id,
            member_id,
            {IssuePermission.VIEW, IssuePermission.MANAGE_MEMBERS},
        )
        issue.add_member(owner_id, "other", {IssuePermission.VIEW})
        with self.assertRaises(PermissionDenied):
            issue.add_member(member_id, "third", {IssuePermission.VIEW})
        with self.assertRaises(PermissionDenied):
            issue.set_active_conclusion(member_id, "conclusion-id")
        issue.set_active_conclusion(owner_id, "conclusion-id")
        self.assertEqual(issue.conclusion_id, "conclusion-id")

    def test_request_transitions_and_member_password_change(self) -> None:
        """Checks one-time request decisions and password replacement."""

        print("[test_domain] request and password transitions")
        issue_request: JoinRequest = JoinRequest.create("issue-id", "member-id")
        issue_request.approve("owner-id")
        with self.assertRaises(ConflictError):
            issue_request.reject("owner-id")
        meeting_request: MeetingJoinRequest = MeetingJoinRequest.create(
            "meeting-id", "member-id"
        )
        meeting_request.reject("owner-id")
        with self.assertRaises(ConflictError):
            meeting_request.approve("owner-id")

        member: Member = Member.create(
            "alice", "Alice", "alice@example.com", "old-hash"
        )
        member.pull_events()
        member.change_password("new-hash")
        self.assertEqual(member.password_hash, "new-hash")
        self.assertEqual(member.pull_events()[0].event_type, "MemberPasswordChanged")
        with self.assertRaises(ValidationError):
            member.change_password("")

    def test_attachment_code_and_withdraw_validation(self) -> None:
        """Checks invalid file metadata, code purpose, and message withdrawal."""

        print("[test_domain] attachment and code validation")
        with self.assertRaises(ValidationError):
            Attachment.create(
                "issue-id",
                "comment-id",
                "member-id",
                "file.txt",
                "stored.txt",
                "text/plain",
                -1,
            )
        invalid_purpose: object = "unknown"
        with self.assertRaises(ValidationError):
            VerificationCode.create(
                "alice@example.com",
                invalid_purpose,  # type: ignore[arg-type]
                "hash",
                "2027-01-01T00:00:00+00:00",
                "2027-01-01T00:10:00+00:00",
            )
        valid_code: VerificationCode = VerificationCode.create(
            "alice@example.com",
            VerificationPurpose.REGISTER,
            "hash",
            "2027-01-01T00:00:00+00:00",
            "2027-01-01T00:10:00+00:00",
        )
        self.assertIs(valid_code.purpose, VerificationPurpose.REGISTER)

        comment: Comment = Comment.create(
            "issue-id", "author-id", CommentType.QUESTION, "Why?"
        )
        comment.pull_events()
        with self.assertRaises(PermissionDenied):
            comment.withdraw("other-id")
        comment.withdraw("author-id")
        self.assertEqual(comment.pull_events()[0].event_type, "CommentDeleted")

    def test_issue_requires_closed_children_and_confirmed_conclusion(
        self,
    ) -> None:
        """Checks the conclusion gate and closed issue protection."""

        print("[test_domain] issue conclusion gate")
        creator_id: str = "creator"
        child_id: str = "child"
        issue: Issue = Issue.create("meeting-id", None, "Root", "Root work", creator_id)
        issue.add_child(creator_id, child_id)

        proposed: Conclusion = Conclusion.propose(issue.id, creator_id, "Not ready")
        issue.set_active_conclusion(creator_id, proposed.id)
        closed_children: dict[str, IssueStatus] = {child_id: IssueStatus.CLOSED}
        with self.assertRaises(ConflictError):
            issue.mark_concluded(
                creator_id,
                proposed.id,
                ConclusionStatus.PROPOSED,
                closed_children,
            )

        open_children: dict[str, IssueStatus] = {child_id: IssueStatus.OPEN}
        with self.assertRaises(ConflictError):
            issue.mark_concluded(
                creator_id,
                proposed.id,
                ConclusionStatus.CONFIRMED,
                open_children,
            )

        proposed.confirm(creator_id, issue.member_ids)
        issue.mark_concluded(
            creator_id,
            proposed.id,
            proposed.status,
            closed_children,
        )
        self.assertIs(issue.status, IssueStatus.CONCLUDED)

        issue.close(creator_id, closed_children)
        with self.assertRaises(ConflictError):
            issue.update_details(creator_id, "Changed", "Blocked")

    def test_multiple_members_require_a_second_confirmer(self) -> None:
        """Checks independent confirmation when an issue has two members."""

        print("[test_domain] second conclusion confirmer")
        proposer_id: str = "proposer"
        confirmer_id: str = "confirmer"
        issue: Issue = Issue.create(
            "meeting-id", None, "Decision", "Choose", proposer_id
        )
        issue.add_member(proposer_id, confirmer_id, {IssuePermission.VIEW})
        conclusion: Conclusion = Conclusion.propose(issue.id, proposer_id, "Proceed")
        with self.assertRaises(PermissionDenied):
            issue.set_active_conclusion(confirmer_id, conclusion.id)
        with self.assertRaises(PermissionDenied):
            conclusion.confirm(proposer_id, issue.member_ids)
        conclusion.confirm(confirmer_id, issue.member_ids)
        self.assertIs(conclusion.status, ConclusionStatus.CONFIRMED)

    def test_comment_rejects_non_enum_type(self) -> None:
        """Checks that a comment always carries a real CommentType."""

        print("[test_domain] comment type validation")
        invalid_type: object = "proposal"
        with self.assertRaises(ValidationError):
            Comment(
                id="comment-id",
                issue_id="issue-id",
                author_id="member-id",
                comment_type=invalid_type,  # type: ignore[arg-type]
                text="Use plan A",
            )
