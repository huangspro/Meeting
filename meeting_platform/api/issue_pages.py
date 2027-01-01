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
    Attachment,
    Comment,
    Conclusion,
    Issue,
    JoinRequest,
    Meeting,
    MeetingJoinRequest,
    Member,
    Poll,
)
from meeting_platform.domain.enums import (
    CommentType,
    ConclusionStatus,
    IssuePermission,
    IssueStatus,
    JoinRequestStatus,
)
from meeting_platform.domain.errors import PermissionDenied


def _member_lookup(
    services: AppServices,
    issue: Issue,
    meeting: Meeting,
    comments: list[Comment],
    join_requests: list[JoinRequest] | None = None,
    attachments: list[Attachment] | None = None,
    meeting_requests: list[MeetingJoinRequest] | None = None,
) -> dict[str, Member]:
    """Loads all members needed by the workspace template."""

    member_ids: set[str] = set(issue.member_ids) | set(meeting.member_ids)
    member_ids.update(comment.author_id for comment in comments)
    member_ids.update(request.requester_id for request in join_requests or [])
    member_ids.update(attachment.uploader_id for attachment in attachments or [])
    member_ids.update(request.requester_id for request in meeting_requests or [])
    members: dict[str, Member] = {}
    for member_id in member_ids:
        members[member_id] = services.auth.get_member(member_id)
    return members


def _is_image_attachment(attachment: Attachment) -> bool:
    """Checks whether a stored image is safe to show as a browser preview."""

    content_type: str = attachment.content_type.split(";", 1)[0].strip().lower()
    return content_type.startswith("image/") and content_type != "image/svg+xml"


def _format_file_size(size: int) -> str:
    """Formats an attachment size for the review box."""

    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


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
        try:
            issue: Issue = services.issues.get(member_id, issue_id)
        except PermissionDenied:
            join_target: Issue = services.issues.get_join_target(member_id, issue_id)
            if member_id in join_target.member_ids:
                raise
            return redirect(url_for("issue_join_page", issue_id=issue_id))
        meeting: Meeting = services.meetings.get(member_id, issue.meeting_id)
        tree: IssueTreeNode = services.issues.tree_for_issue(member_id, issue.id)
        comments: list[Comment] = services.comments.list_for_issue(member_id, issue.id)
        join_requests: list[JoinRequest] = services.issues.list_join_requests(
            member_id, issue.id
        )
        pending_requests: list[JoinRequest] = [
            request
            for request in join_requests
            if request.status is JoinRequestStatus.PENDING
        ]
        # Meeting requests are shown on every issue board in the meeting.
        meeting_requests: list[MeetingJoinRequest] = (
            services.meetings.list_pending_requests_for_meeting(
                member_id, issue.meeting_id
            )
        )
        attachments: list[Attachment] = services.attachments.list_for_issue(
            member_id, issue.id
        )
        members: dict[str, Member] = _member_lookup(
            services,
            issue,
            meeting,
            comments,
            pending_requests,
            attachments,
            meeting_requests,
        )
        attachments_by_comment: dict[str, list[Attachment]] = {}
        for attachment in attachments:
            attachments_by_comment.setdefault(attachment.comment_id, []).append(
                attachment
            )
        comment_rows: list[dict[str, object]] = [
            {
                "comment": comment,
                "author": members[comment.author_id],
                "is_current": comment.author_id == member_id,
                "attachments": attachments_by_comment.get(comment.id, []),
            }
            for comment in comments
        ]
        attachment_rows: list[dict[str, object]] = [
            {
                "attachment": attachment,
                "uploader": members[attachment.uploader_id],
                "is_image": _is_image_attachment(attachment),
                "size_label": _format_file_size(attachment.size),
            }
            for attachment in attachments
        ]
        join_request_rows: list[dict[str, object]] = [
            {
                "request": request,
                "requester": members[request.requester_id],
            }
            for request in pending_requests
        ]
        meeting_request_rows: list[dict[str, object]] = [
            {
                "request": request,
                "requester": members[request.requester_id],
                # Only the meeting creator receives decision buttons.
                "can_resolve": meeting.created_by == member_id,
            }
            for request in meeting_requests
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

        # Precompute permissions used by the workspace controls.
        permission_values: dict[str, bool] = {
            permission.value: services.issues.has_permission(
                member_id, issue.id, permission
            )
            for permission in IssuePermission
        }
        is_issue_owner: bool = issue.created_by == member_id
        is_meeting_owner: bool = meeting.created_by == member_id
        can_delete_issue: bool = issue.parent_issue_id is not None and (
            is_issue_owner or is_meeting_owner
        )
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
            attachment_rows=attachment_rows,
            join_request_rows=join_request_rows,
            meeting_request_rows=meeting_request_rows,
            poll_rows=poll_rows,
            conclusion=conclusion,
            conclusion_proposer=conclusion_proposer,
            confirmed_members=confirmed_members,
            parent_issue=parent_issue,
            issue_member_rows=issue_member_rows,
            meeting_members=meeting_members,
            current_member=members[member_id],
            comment_types=list(CommentType),
            issue_permissions=[
                permission
                for permission in IssuePermission
                if permission is not IssuePermission.PROPOSE_CONCLUSION
            ],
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
            is_issue_owner=is_issue_owner,
            is_meeting_owner=is_meeting_owner,
            can_delete_issue=can_delete_issue,
        )

    @app.get("/issues/<issue_id>/join")
    def issue_join_page(issue_id: str) -> object:
        """Shows a meeting member the issue join-request page."""

        member_id: str | None = session_member_id()
        if member_id is None:
            return redirect(url_for("login_page"))
        services: AppServices = get_services()
        issue: Issue = services.issues.get_join_target(member_id, issue_id)
        if member_id in issue.member_ids:
            return redirect(url_for("issue_page", issue_id=issue.id))
        owner: Member = services.auth.get_member(issue.created_by)
        latest_request: JoinRequest | None = services.issues.latest_join_request(
            member_id, issue.id
        )
        return render_template(
            "issue_join.html",
            issue=issue,
            owner=owner,
            latest_request=latest_request,
            join_request_status_labels={
                JoinRequestStatus.PENDING.value: "等待处理",
                JoinRequestStatus.APPROVED.value: "已同意",
                JoinRequestStatus.REJECTED.value: "已拒绝",
            },
        )
