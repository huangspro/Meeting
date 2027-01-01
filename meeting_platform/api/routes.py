# Features: Registers all browser page and form routes.

"""Browser route registration."""

from flask import Flask

from meeting_platform.api.account_routes import register_account_routes
from meeting_platform.api.attachment_routes import register_attachment_routes
from meeting_platform.api.auth_routes import register_page_routes
from meeting_platform.api.issue_actions import register_issue_action_routes
from meeting_platform.api.issue_pages import register_issue_page_routes
from meeting_platform.api.lifecycle_routes import register_lifecycle_routes
from meeting_platform.api.meeting_pages import register_meeting_page_routes


def register_routes(app: Flask) -> None:
    """Registers account, meeting, and issue browser routes."""

    register_page_routes(app)
    register_account_routes(app)
    register_meeting_page_routes(app)
    register_issue_page_routes(app)
    register_issue_action_routes(app)
    register_attachment_routes(app)
    register_lifecycle_routes(app)


__all__: list[str] = ["register_routes"]
