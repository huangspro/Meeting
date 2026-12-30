# Features: Defines account pages, sessions, and the meeting dashboard.

"""Browser account and dashboard routes."""

from flask import Flask, redirect, render_template, request, session, url_for

from meeting_platform.api.services import AppServices
from meeting_platform.api.web_helpers import (
    get_services,
    session_member_id,
)
from meeting_platform.domain.entities import Meeting, Member
from meeting_platform.domain.errors import DomainError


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
        meeting_views: list[dict[str, object]] = []
        for meeting in meetings:
            root_visible: bool = (
                services.issues.get_if_visible(member_id, meeting.root_issue_id)
                is not None
            )
            meeting_views.append({"meeting": meeting, "root_visible": root_visible})
        return render_template("index.html", member=member, meeting_views=meeting_views)

    @app.get("/register")
    def register_page() -> str:
        """Renders the registration form."""

        return render_template("auth.html", mode="register", error="")

    @app.post("/register")
    def register_form() -> object:
        """Registers a member from the HTML form."""

        try:
            member: Member = get_services().auth.register(
                request.form.get("username", ""),
                request.form.get("display_name", ""),
                request.form.get("email", ""),
                request.form.get("password", ""),
            )
        except DomainError as error:
            return render_template("auth.html", mode="register", error=str(error)), 400
        session.clear()
        session["member_id"] = member.id
        return redirect(url_for("index"))

    @app.get("/login")
    def login_page() -> str:
        """Renders the login form."""

        return render_template("auth.html", mode="login", error="")

    @app.post("/login")
    def login_form() -> object:
        """Logs a member in from the HTML form."""

        try:
            member: Member = get_services().auth.login(
                request.form.get("username", ""),
                request.form.get("password", ""),
            )
        except DomainError as error:
            return render_template("auth.html", mode="login", error=str(error)), 401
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
