# Features: Defines account pages, sessions, and the meeting dashboard.

"""Browser account and dashboard routes."""

from flask import Flask, redirect, render_template, request, session, url_for

from meeting_platform.api.services import AppServices
from meeting_platform.api.web_helpers import (
    get_services,
    session_member_id,
)
from meeting_platform.domain.entities import Meeting, MeetingJoinRequest, Member
from meeting_platform.domain.errors import DomainError


def _meeting_view(
    services: AppServices,
    member_id: str,
    meeting: Meeting,
) -> dict[str, object]:
    """Builds common meeting display data."""

    return {
        "meeting": meeting,
        "root_visible": (
            services.issues.get_if_visible(member_id, meeting.root_issue_id)
            is not None
        ),
        "is_owner": meeting.created_by == member_id,
    }


def register_page_routes(app: Flask) -> None:
    """Registers registration, login, logout, and dashboard pages."""

    @app.get("/")
    def index() -> object:
        """Shows the signed-in member and available meetings."""

        member_id: str | None = session_member_id()
        if member_id is None:
            return redirect(url_for("login_page"))
        services: AppServices = get_services()
        member: Member = services.auth.get_member(member_id)
        meetings: list[Meeting] = services.meetings.list_for_member(member_id)
        meeting_views: list[dict[str, object]] = [
            _meeting_view(services, member_id, meeting) for meeting in meetings
        ]
        search_query: str = request.args.get("q", "").strip()
        search_views: list[dict[str, object]] = []
        for meeting in services.meetings.search(member_id, search_query):
            request_record: MeetingJoinRequest | None = (
                None
                if member_id in meeting.member_ids
                else services.meetings.latest_request(member_id, meeting.id)
            )
            view: dict[str, object] = _meeting_view(services, member_id, meeting)
            view.update(
                {
                    "is_member": member_id in meeting.member_ids,
                    "request": request_record,
                    "owner": services.auth.get_member(meeting.created_by),
                }
            )
            search_views.append(view)
        request_views: list[dict[str, object]] = [
            {
                "request": request_record,
                "meeting": services.meetings.get(member_id, request_record.meeting_id),
                "requester": services.auth.get_member(request_record.requester_id),
            }
            for request_record in services.meetings.list_pending_requests(member_id)
        ]
        return render_template(
            "index.html",
            member=member,
            meeting_views=meeting_views,
            search_query=search_query,
            search_views=search_views,
            request_views=request_views,
        )

    @app.get("/login")
    def login_page() -> str:
        """Renders the login form."""

        return render_template("auth.html", mode="login", error="", form={})

    @app.post("/login")
    def login_form() -> object:
        """Logs a member in from the HTML form."""

        try:
            member: Member = get_services().auth.login(
                request.form.get("username", ""),
                request.form.get("password", ""),
            )
        except DomainError as error:
            return (
                render_template(
                    "auth.html",
                    mode="login",
                    error=str(error),
                    form={"username": request.form.get("username", "")},
                ),
                401,
            )
        session.clear()
        session["member_id"] = member.id
        return redirect(url_for("index"))

    @app.post("/logout")
    def logout_form() -> object:
        """Logs the current member out."""

        member_id: str | None = session_member_id()
        if member_id is not None:
            get_services().auth.logout(member_id)
        session.clear()
        return redirect(url_for("login_page"))
