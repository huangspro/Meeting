# Features: Handles issue, comment, poll, conclusion, and permission forms.

"""Issue workspace form actions."""

from flask import Flask, Response, request

from meeting_platform.api.web_helpers import (
    active_member_id,
    finish_issue_action,
    get_services,
    permission_values,
)
from meeting_platform.domain.entities import Issue
from meeting_platform.domain.enums import IssuePermission


def _attachment_names() -> list[str]:
    """Returns comma-separated attachment names."""

    raw_value: str = request.form.get("attachment_names", "")
    return [part.strip() for part in raw_value.split(",") if part.strip()]


def _poll_options() -> list[str]:
    """Returns one poll option per non-empty line."""

    raw_value: str = request.form.get("options", "")
    return [line.strip() for line in raw_value.splitlines() if line.strip()]


def register_issue_action_routes(app: Flask) -> None:
    """Registers all form submissions used by the issue workspace."""

    @app.post("/issues/<issue_id>/edit")
    def issue_update_form(issue_id: str) -> Response:
        """Updates issue title and description."""

        actor_id: str = active_member_id()
        title: str = request.form.get("title", "").strip()
        description: str = request.form.get("description", "").strip()

        def action() -> str:
            """Applies the issue update."""

            issue: Issue = get_services().issues.update(
                actor_id, issue_id, title, description
            )
            return issue.id

        return finish_issue_action(action, "议题信息已更新。", issue_id)

    @app.post("/issues/<issue_id>/sub-issues")
    def sub_issue_create(issue_id: str) -> Response:
        """Creates a child issue."""

        actor_id: str = active_member_id()
        title: str = request.form.get("title", "").strip()
        description: str = request.form.get("description", "").strip()

        def action() -> str:
            """Creates and returns the child issue id."""

            parent: Issue = get_services().issues.get(actor_id, issue_id)
            child: Issue = get_services().issues.create_sub_issue(
                actor_id,
                parent.meeting_id,
                parent.id,
                title,
                description,
            )
            return child.id

        return finish_issue_action(action, "子议题已创建。", issue_id)

    @app.post("/issues/<issue_id>/close")
    def issue_close(issue_id: str) -> Response:
        """Closes an issue."""

        actor_id: str = active_member_id()

        def action() -> str:
            """Closes and returns the issue id."""

            issue: Issue = get_services().issues.close(actor_id, issue_id)
            return issue.id

        return finish_issue_action(action, "议题已关闭。", issue_id)

    @app.post("/issues/<issue_id>/reopen")
    def issue_reopen(issue_id: str) -> Response:
        """Reopens an issue."""

        actor_id: str = active_member_id()

        def action() -> str:
            """Reopens and returns the issue id."""

            issue: Issue = get_services().issues.reopen(actor_id, issue_id)
            return issue.id

        return finish_issue_action(action, "议题已重新打开。", issue_id)

    @app.post("/issues/<issue_id>/comments")
    def comment_create(issue_id: str) -> Response:
        """Posts a structured comment."""

        actor_id: str = active_member_id()
        comment_type: str = request.form.get("comment_type", "").strip()
        text: str = request.form.get("text", "").strip()
        attachments: list[str] = _attachment_names()

        def action() -> str:
            """Stores the comment."""

            get_services().comments.add(
                actor_id, issue_id, comment_type, text, attachments
            )
            return issue_id

        return finish_issue_action(action, "消息已发送。", issue_id)

    @app.post("/issues/<issue_id>/polls")
    def poll_create(issue_id: str) -> Response:
        """Creates a poll."""

        actor_id: str = active_member_id()
        question: str = request.form.get("question", "").strip()
        options: list[str] = _poll_options()

        def action() -> str:
            """Stores the poll."""

            get_services().polls.create(actor_id, issue_id, question, options)
            return issue_id

        return finish_issue_action(action, "投票已创建。", issue_id)

    @app.post("/issues/<issue_id>/polls/<poll_id>/vote")
    def poll_vote(issue_id: str, poll_id: str) -> Response:
        """Submits one vote."""

        actor_id: str = active_member_id()
        option_id: str = request.form.get("option_id", "").strip()

        def action() -> str:
            """Stores the vote."""

            get_services().polls.vote(actor_id, issue_id, poll_id, option_id)
            return issue_id

        return finish_issue_action(action, "投票已记录。", issue_id)

    @app.post("/issues/<issue_id>/polls/<poll_id>/close")
    def poll_close(issue_id: str, poll_id: str) -> Response:
        """Closes a poll."""

        actor_id: str = active_member_id()

        def action() -> str:
            """Closes the poll."""

            get_services().polls.close(actor_id, issue_id, poll_id)
            return issue_id

        return finish_issue_action(action, "投票已结束。", issue_id)

    @app.post("/issues/<issue_id>/conclusions")
    def conclusion_propose(issue_id: str) -> Response:
        """Proposes a conclusion."""

        actor_id: str = active_member_id()
        text: str = request.form.get("text", "").strip()

        def action() -> str:
            """Stores the proposed conclusion."""

            get_services().conclusions.propose(actor_id, issue_id, text)
            return issue_id

        return finish_issue_action(action, "结论已提议。", issue_id)

    @app.post("/issues/<issue_id>/conclusions/<conclusion_id>/confirm")
    def conclusion_confirm(issue_id: str, conclusion_id: str) -> Response:
        """Confirms the active conclusion."""

        actor_id: str = active_member_id()

        def action() -> str:
            """Confirms the conclusion and returns the issue id."""

            issue: Issue = get_services().conclusions.confirm(
                actor_id, issue_id, conclusion_id
            )
            return issue.id

        return finish_issue_action(action, "结论已确认。", issue_id)

    @app.post("/issues/<issue_id>/members")
    def issue_member_save(issue_id: str) -> Response:
        """Adds or updates an issue member's permissions."""

        actor_id: str = active_member_id()
        target_id: str = request.form.get("member_id", "").strip()
        permissions: set[IssuePermission] = permission_values(
            request.form.getlist("permissions")
        )

        def action() -> str:
            """Saves the issue permission map."""

            issue: Issue = get_services().issues.add_member(
                actor_id, issue_id, target_id, permissions
            )
            return issue.id

        return finish_issue_action(action, "议题权限已更新。", issue_id)

    @app.post("/issues/<issue_id>/members/<member_id>/remove")
    def issue_member_remove(issue_id: str, member_id: str) -> Response:
        """Removes a member from an issue."""

        actor_id: str = active_member_id()

        def action() -> str:
            """Removes the issue member."""

            issue: Issue = get_services().issues.remove_member(
                actor_id, issue_id, member_id
            )
            return issue.id

        return finish_issue_action(action, "成员已移除。", issue_id)
