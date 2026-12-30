# Features: Serves issue attachments only to members who can view the issue.

"""Authenticated attachment download routes."""

from pathlib import Path

from flask import Flask, Response, request, send_file

from meeting_platform.api.web_helpers import active_member_id, get_services
from meeting_platform.domain.entities import Attachment


def _may_display_inline(content_type: str) -> bool:
    """Allows safe browser previews while downloading active content types."""

    normalized: str = content_type.split(";", 1)[0].strip().lower()
    if normalized == "image/svg+xml":
        return False
    return (
        normalized.startswith("image/")
        or normalized == "application/pdf"
        or normalized == "text/plain"
    )


def register_attachment_routes(app: Flask) -> None:
    """Registers authenticated attachment viewing and download routes."""

    @app.get("/issues/<issue_id>/attachments/<attachment_id>")
    def issue_attachment_view(
        issue_id: str,
        attachment_id: str,
    ) -> Response:
        """Returns an attachment to an issue member."""

        actor_id: str = active_member_id()
        attachment: Attachment
        path: Path
        attachment, path = get_services().attachments.file_for_view(
            actor_id, issue_id, attachment_id
        )
        force_download: bool = request.args.get("download") == "1"
        inline: bool = (
            not force_download and _may_display_inline(attachment.content_type)
        )
        return send_file(
            path,
            mimetype=attachment.content_type,
            download_name=attachment.original_name,
            as_attachment=not inline,
            conditional=True,
        )
