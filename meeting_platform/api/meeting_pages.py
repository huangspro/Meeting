# Features: Provides meeting creation and meeting member form routes.

"""Meeting browser routes."""

import re

from flask import Flask, flash, redirect, render_template, request, url_for

from meeting_platform.api.web_helpers import (
    get_services,
    session_member_id,
)
from meeting_platform.application.meetings import BatchMemberResult
from meeting_platform.domain.entities import Member
from meeting_platform.domain.errors import DomainError, ValidationError


def _form_values() -> dict[str, str]:
    """Returns all meeting form fields as text."""

    field_names: tuple[str, ...] = (
        "title",
        "description",
        "scheduled_start",
        "location",
        "duration_minutes",
    )
    values: dict[str, str] = {
        name: request.form.get(name, "").strip() for name in field_names
    }
    return values


def _parse_duration(value: str) -> int:
    """Converts duration form text into an integer."""

    try:
        duration: int = int(value)
    except ValueError as error:
        raise ValidationError("时长必须是整数分钟。") from error
    return duration


def _usernames(value: str) -> list[str]:
    """Splits one username or a batch into a clean list."""

    names: list[str] = re.split(r"[,，;；\r\n]+", value)
    return [name.strip() for name in names if name.strip()]


def register_meeting_page_routes(app: Flask) -> None:
    """Registers meeting creation and member management pages."""

    @app.get("/meetings/new")
    def meeting_new_page() -> object:
        """Renders the meeting creation form."""

        if session_member_id() is None:
            return redirect(url_for("login_page"))
        empty_form: dict[str, str] = {}
        return render_template("meeting_new.html", error="", form=empty_form)

    @app.post("/meetings/new")
    def meeting_new_form() -> object:
        """Creates a meeting from the HTML form."""

        member_id: str | None = session_member_id()
        if member_id is None:
            return redirect(url_for("login_page"))
        form: dict[str, str] = _form_values()
        try:
            duration: int = _parse_duration(form["duration_minutes"])
            get_services().meetings.create(
                member_id,
                form["title"],
                form["description"],
                form["scheduled_start"],
                form["location"],
                duration,
            )
        except DomainError as error:
            return render_template("meeting_new.html", error=str(error), form=form), 400
        flash("会议及根议题已创建。", "success")
        return redirect(url_for("index"))

    @app.post("/meetings/<meeting_id>/members")
    def meeting_member_add(meeting_id: str) -> object:
        """Adds a registered member to a meeting by username."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        username: str = request.form.get("username", "").strip()
        return_issue_id: str = request.form.get("return_issue_id", "").strip()
        try:
            if return_issue_id:
                get_services().issues.add_member_by_username(
                    actor_id, return_issue_id, username
                )
            else:
                target: Member = get_services().auth.find_by_username(username)
                get_services().meetings.add_member(actor_id, meeting_id, target.id)
        except DomainError as error:
            flash(str(error), "error")
        else:
            success_message: str = (
                "成员已添加到当前议题。" if return_issue_id else "会议成员已保存。"
            )
            flash(success_message, "success")
        if return_issue_id:
            return redirect(url_for("issue_page", issue_id=return_issue_id))
        return redirect(url_for("index"))

    @app.post("/meetings/<meeting_id>/members/batch")
    def meeting_member_batch_add(meeting_id: str) -> object:
        """Adds several registered usernames to a meeting."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        usernames: list[str] = _usernames(request.form.get("usernames", ""))
        # Reject an empty batch before loading the meeting.
        if not usernames:
            flash("请输入至少一个用户名。", "error")
            return redirect(url_for("index"))
        try:
            result: BatchMemberResult = (
                get_services().meetings.add_members_by_usernames(
                    actor_id, meeting_id, usernames
                )
            )
        except DomainError as error:
            flash(str(error), "error")
        else:
            parts: list[str] = [f"已添加 {len(result.added)} 位成员。"]
            if result.existing:
                parts.append(f"已在会议中：{', '.join(result.existing)}。")
            if result.missing:
                parts.append(f"未找到：{', '.join(result.missing)}。")
            # Report both successful and skipped names in one result.
            category: str = "success" if result.added else "error"
            flash(" ".join(parts), category)
        return redirect(url_for("index"))

    @app.post("/meetings/<meeting_id>/join-requests")
    def meeting_join_request_create(meeting_id: str) -> object:
        """Requests access to one meeting."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        try:
            get_services().meetings.request_join(actor_id, meeting_id)
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("会议申请已提交，请等待会议创建者处理。", "success")
        return redirect(url_for("index"))

    @app.post("/meetings/<meeting_id>/join-requests/<request_id>/approve")
    def meeting_join_request_approve(meeting_id: str, request_id: str) -> object:
        """Approves a meeting entry request."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        return_issue_id: str = request.form.get("return_issue_id", "").strip()
        try:
            get_services().meetings.approve_join_request(
                actor_id, meeting_id, request_id
            )
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("已同意会议申请。", "success")
        if return_issue_id:
            return redirect(url_for("issue_page", issue_id=return_issue_id))
        return redirect(url_for("index"))

    @app.post("/meetings/<meeting_id>/join-requests/<request_id>/reject")
    def meeting_join_request_reject(meeting_id: str, request_id: str) -> object:
        """Rejects a meeting entry request."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        return_issue_id: str = request.form.get("return_issue_id", "").strip()
        try:
            get_services().meetings.reject_join_request(
                actor_id, meeting_id, request_id
            )
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("已拒绝会议申请。", "success")
        if return_issue_id:
            return redirect(url_for("issue_page", issue_id=return_issue_id))
        return redirect(url_for("index"))
