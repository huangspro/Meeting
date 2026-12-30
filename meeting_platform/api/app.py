# Features: Creates the Flask app, service wiring, and error handlers.

"""Flask application factory."""

import os
from pathlib import Path

from flask import Flask, render_template

from meeting_platform.api.routes import register_routes
from meeting_platform.api.services import AppServices
from meeting_platform.application.activity import ActivityEventHandler
from meeting_platform.application.auth import AuthService
from meeting_platform.application.conclusions import ConclusionService
from meeting_platform.application.discussions import (
    CommentService,
    PollService,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.application.issues import IssueService
from meeting_platform.application.meetings import MeetingService
from meeting_platform.domain.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDenied,
    ValidationError,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.infrastructure.csv_repositories import CsvStorage
from meeting_platform.infrastructure.passwords import Pbkdf2PasswordHasher


def _error_status(error: DomainError) -> int:
    """Returns the HTTP status for a domain error."""

    if isinstance(error, AuthenticationError):
        return 401
    if isinstance(error, PermissionDenied):
        return 403
    if isinstance(error, NotFoundError):
        return 404
    if isinstance(error, ConflictError):
        return 409
    if isinstance(error, ValidationError):
        return 400
    return 400


def create_app(
    test_config: dict[str, object] | None = None,
) -> Flask:
    """Creates a configured Flask application.

    Example:
        app = create_app({"DATA_DIR": "/tmp/meeting-data"})
        app.test_client().get("/login")
    """

    app: Flask = Flask(__name__)
    project_root: Path = Path(__file__).resolve().parents[2]
    app.config.from_mapping(
        DATA_DIR=str(project_root / "data"),
        SECRET_KEY=os.environ.get("MEETING_SECRET_KEY", "development-only-change-me"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config is not None:
        app.config.update(test_config)

    storage: CsvStorage = CsvStorage(str(app.config["DATA_DIR"]))
    dispatcher: EventDispatcher = EventDispatcher()
    activity_handler: ActivityEventHandler = ActivityEventHandler(
        storage.members, storage.activities
    )
    dispatcher.register(DomainEvent, activity_handler.handle)
    services: AppServices = AppServices(
        auth=AuthService(
            storage.members,
            storage.activities,
            Pbkdf2PasswordHasher(),
            dispatcher,
        ),
        meetings=MeetingService(
            storage.members, storage.meetings, storage.issues, dispatcher
        ),
        issues=IssueService(
            storage.members, storage.meetings, storage.issues, dispatcher
        ),
        comments=CommentService(storage.issues, storage.comments, dispatcher),
        polls=PollService(storage.issues, storage.polls, dispatcher),
        conclusions=ConclusionService(storage.issues, storage.conclusions, dispatcher),
    )
    app.extensions["services"] = services
    register_routes(app)

    @app.errorhandler(DomainError)
    def handle_domain_error(
        error: DomainError,
    ) -> tuple[object, int]:
        """Renders an error page for expected business failures."""

        status: int = _error_status(error)
        response: object = render_template(
            "error.html", status=status, message=str(error)
        )
        return response, status

    return app
