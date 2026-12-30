# Features: Renders the issue workspace with tree, chat, polls, and controls.

"""Issue workspace page route."""

from flask import Flask, redirect, render_template, url_for

from meeting_platform.api.services import AppServices
from meeting_platform.api.ui_labels import (
    COMMENT_TYPE_LABELS,
    CONCLUSION_STATUS_LABELS,
    ISSUE_PERMISSION_LABELS,
    ISSUE_STATUS_LABELS,
    POLL_STATUS_LABELS,
)
from meeting_platform.api.web_helpers import (
    get_services,
    session_member_id,
)
from meeting_platform.application.issues import IssueTreeNode
from meeting_platform.domain.entities import (
    Comment,
    Conclusion,
    Issue,
    Meeting,
    Member,
    Poll,
)
from meeting_platform.domain.enums import (
    CommentType,
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
)


def _member_lookup(
    services: AppServices,
    issue: Issue,
    meeting: Meeting,
    comments: list[Comment],
) -> dict[str, Member]:
    """Loads all members needed by the workspace template."""

    member_ids: set[str] = set(issue.member_ids) | set(meeting.member_ids)
    member_ids.update(comment.author_id for comment in comments)
    members: dict[str, Member] = {}
    for member_id in member_ids:
        members[member_id] = services.auth.get_member(member_id)
    return members


def _poll_rows(polls: list[Poll], current_member_id: str) -> list[dict[str, object]]:
    """Builds count and selection data for polls."""

    rows: list[dict[str, object]] = []
    for poll in polls:
        vote_values: list[str] = list(poll.votes.values())
        option_rows: list[dict[str, object]] = []
        for option_id, text in poll.options.items():
            option_rows.append(
                {
                    "id": option_id,
                    "text": text,
                    "count": vote_values.count(option_id),
                    "selected": poll.votes.get(current_member_id) == option_id,
                }
            )
        rows.append(
            {
                "poll": poll,
                "options": option_rows,
                "total_votes": len(vote_values),
                "has_voted": current_member_id in poll.votes,
            }
        )
    return rows


def register_issue_page_routes(app: Flask) -> None:
    """Registers the main issue discussion and management page."""

    @app.get("/issues/<issue_id>")
    def issue_page(issue_id: str) -> object:
        """Shows one issue workspace."""

        member_id: str | None = session_member_id()
        if member_id is None:
            return redirect(url_for("login_page"))
        services: AppServices = get_services()
        issue: Issue = services.issues.get(member_id, issue_id)
        meeting: Meeting = services.meetings.get(member_id, issue.meeting_id)
        tree: IssueTreeNode = services.issues.tree_for_issue(member_id, issue.id)
        comments: list[Comment] = services.comments.list_for_issue(member_id, issue.id)
        members: dict[str, Member] = _member_lookup(services, issue, meeting, comments)
        comment_rows: list[dict[str, object]] = [
            {
                "comment": comment,
                "author": members[comment.author_id],
                "is_current": comment.author_id == member_id,
            }
            for comment in comments
        ]
        issue_member_rows: list[dict[str, object]] = [
            {
                "member": members[member_id_item],
                "permissions": issue.permissions.get(member_id_item, set()),
            }
            for member_id_item in sorted(
                issue.member_ids,
                key=lambda item: members[item].display_name.casefold(),
            )
        ]
        meeting_members: list[Member] = sorted(
            (members[item] for item in meeting.member_ids),
            key=lambda member: member.display_name.casefold(),
        )

        polls: list[Poll] = services.polls.list_for_issue(member_id, issue.id)
        poll_rows: list[dict[str, object]] = _poll_rows(polls, member_id)
        conclusion: Conclusion | None = None
        if issue.conclusion_id is not None:
            conclusion = services.conclusions.get(
                member_id, issue.id, issue.conclusion_id
            )
        conclusion_proposer: Member | None = None
        confirmed_members: list[Member] = []
        if conclusion is not None:
            conclusion_proposer = members.get(conclusion.proposed_by)
            confirmed_members = [
                members[confirmed_id]
                for confirmed_id in sorted(conclusion.confirmed_by)
                if confirmed_id in members
            ]
        parent_issue: Issue | None = None
        if issue.parent_issue_id is not None:
            parent_issue = services.issues.get_if_visible(
                member_id, issue.parent_issue_id
            )

        permission_values: dict[str, bool] = {
            permission.value: services.issues.has_permission(
                member_id, issue.id, permission
            )
            for permission in IssuePermission
        }
        issue_open: bool = issue.status is IssueStatus.OPEN
        root_issue: Issue | None = services.issues.get_if_visible(
            member_id, meeting.root_issue_id
        )
        can_manage_meeting: bool = (
            root_issue is not None
            and services.issues.has_permission(
                member_id,
                root_issue.id,
                IssuePermission.MANAGE_MEMBERS,
            )
        )
        can_confirm_conclusion: bool = (
            conclusion is not None
            and conclusion.status is ConclusionStatus.PROPOSED
            and issue_open
            and permission_values["confirm_conclusion"]
            and (len(issue.member_ids) == 1 or conclusion.proposed_by != member_id)
        )

        return render_template(
            "issue.html",
            issue=issue,
            meeting=meeting,
            tree=tree,
            comment_rows=comment_rows,
            poll_rows=poll_rows,
            conclusion=conclusion,
            conclusion_proposer=conclusion_proposer,
            confirmed_members=confirmed_members,
            parent_issue=parent_issue,
            issue_member_rows=issue_member_rows,
            meeting_members=meeting_members,
            current_member=members[member_id],
            comment_types=list(CommentType),
            issue_permissions=list(IssuePermission),
            comment_type_labels=COMMENT_TYPE_LABELS,
            issue_status_labels=ISSUE_STATUS_LABELS,
            poll_status_labels=POLL_STATUS_LABELS,
            conclusion_status_labels=CONCLUSION_STATUS_LABELS,
            issue_permission_labels=ISSUE_PERMISSION_LABELS,
            permission_values=permission_values,
            issue_open=issue_open,
            issue_concluded=issue.status is IssueStatus.CONCLUDED,
            issue_closed=issue.status is IssueStatus.CLOSED,
            can_manage_meeting=can_manage_meeting,
            can_confirm_conclusion=can_confirm_conclusion,
        )
