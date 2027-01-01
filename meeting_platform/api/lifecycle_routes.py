# Features: Provides meeting delete, meeting archive, and issue delete routes.

"""Meeting and issue lifecycle routes."""

import json

from flask import Flask, Response, flash, redirect, url_for

from meeting_platform.api.web_helpers import (
    active_member_id,
    get_services,
    session_member_id,
)
from meeting_platform.domain.errors import DomainError


def register_lifecycle_routes(app: Flask) -> None:
    """Registers delete and archive browser actions."""

    @app.post("/meetings/<meeting_id>/delete")
    def meeting_delete(meeting_id: str) -> object:
        """Deletes a meeting when requested by its creator."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        try:
            get_services().deletion.delete_meeting(actor_id, meeting_id)
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("会议已删除。", "success")
        return redirect(url_for("index"))

    @app.get("/meetings/<meeting_id>/archive")
    def meeting_archive(meeting_id: str) -> Response:
        """Downloads one meeting archive as a JSON file."""

        actor_id: str = active_member_id()
        archive: dict[str, object] = get_services().archives.build(actor_id, meeting_id)
        payload: str = json.dumps(archive, ensure_ascii=False, indent=2)
        response: Response = Response(
            payload,
            mimetype="application/json",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="meeting-{meeting_id}.json"'
                )
            },
        )
        return response

    @app.post("/issues/<issue_id>/delete")
    def issue_delete(issue_id: str) -> object:
        """Deletes an issue subtree for its creator or meeting creator."""

        actor_id: str | None = session_member_id()
        if actor_id is None:
            return redirect(url_for("login_page"))
        try:
            get_services().deletion.delete_issue(actor_id, issue_id)
        except DomainError as error:
            flash(str(error), "error")
            return redirect(url_for("issue_page", issue_id=issue_id))
        flash("议题及其子议题已删除。", "success")
        return redirect(url_for("index"))
