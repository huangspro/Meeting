# Features: Tests core issue, conclusion, and lifecycle rules.

"""Core domain rule tests."""

import unittest

from meeting_platform.domain.entities import Comment, Conclusion, Issue
from meeting_platform.domain.enums import (
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
)
from meeting_platform.domain.errors import (
    ConflictError,
    PermissionDenied,
    ValidationError,
)


class DomainRuleTests(unittest.TestCase):
    """Tests rules that do not depend on storage or Flask."""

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
