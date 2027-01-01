# Features: Creates the Flask app, service wiring, and error handlers.

"""Flask application factory."""

import os
from pathlib import Path

from flask import Flask, render_template

from meeting_platform.api.routes import register_routes
from meeting_platform.api.services import AppServices
from meeting_platform.application.activity import ActivityEventHandler
from meeting_platform.application.attachments import AttachmentService
from meeting_platform.application.auth import AuthService
from meeting_platform.application.conclusions import ConclusionService
from meeting_platform.application.deletion import DeletionService
from meeting_platform.application.discussions import (
    CommentService,
    PollService,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.application.issues import IssueService
from meeting_platform.application.meeting_export import MeetingArchiveService
from meeting_platform.application.meetings import MeetingService
from meeting_platform.application.ports import EmailSender
from meeting_platform.application.verification import VerificationCodeService
from meeting_platform.domain.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    EmailDeliveryError,
    NotFoundError,
    PermissionDenied,
    ValidationError,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.infrastructure.csv_repositories import CsvStorage
from meeting_platform.infrastructure.filesystem_attachments import (
    FilesystemAttachmentStore,
)
from meeting_platform.infrastructure.passwords import Pbkdf2PasswordHasher
from meeting_platform.infrastructure.smtp_email import SmtpEmailSender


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
    if isinstance(error, EmailDeliveryError):
        return 503
    if isinstance(error, ValidationError):
        return 400
    return 400


def _registration_mode(value: object) -> int:
    """Returns registration mode 1 or 2, defaulting to email verification."""

    return 2 if str(value).strip() == "2" else 1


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
        MAX_CONTENT_LENGTH=50 * 1024 * 1024,
        SMTP_HOST=os.environ.get("MEETING_SMTP_HOST", ""),
        SMTP_PORT=int(os.environ.get("MEETING_SMTP_PORT", "587")),
        SMTP_USERNAME=os.environ.get("MEETING_SMTP_USERNAME", ""),
        SMTP_PASSWORD=os.environ.get("MEETING_SMTP_PASSWORD", ""),
        SMTP_FROM=os.environ.get("MEETING_SMTP_FROM", ""),
        SMTP_SECURITY=os.environ.get("MEETING_SMTP_SECURITY", ""),
        REGISTRATION_MODE=os.environ.get("MEETING_REGISTRATION_MODE", "1"),
    )
    if test_config is not None:
        app.config.update(test_config)
    app.config["REGISTRATION_MODE"] = _registration_mode(
        app.config["REGISTRATION_MODE"]
    )

    data_directory: Path = Path(str(app.config["DATA_DIR"]))
    attachments_directory: Path = Path(
        str(app.config.get("ATTACHMENTS_DIR") or data_directory / "attachments")
    )
    app.config["ATTACHMENTS_DIR"] = str(attachments_directory)

    storage: CsvStorage = CsvStorage(data_directory)
    attachment_store: FilesystemAttachmentStore = FilesystemAttachmentStore(
        attachments_directory
    )
    email_sender: EmailSender = app.config.get("EMAIL_SENDER") or SmtpEmailSender(
        str(app.config["SMTP_HOST"]),
        int(app.config["SMTP_PORT"]),
        str(app.config["SMTP_USERNAME"]),
        str(app.config["SMTP_PASSWORD"]),
        str(app.config["SMTP_FROM"]),
        str(app.config["SMTP_SECURITY"]),
    )
    app.extensions["email_sender"] = email_sender
    password_hasher: Pbkdf2PasswordHasher = Pbkdf2PasswordHasher()
    verification: VerificationCodeService = VerificationCodeService(
        storage.verification_codes,
        password_hasher,
        email_sender,
    )
    dispatcher: EventDispatcher = EventDispatcher()
    activity_handler: ActivityEventHandler = ActivityEventHandler(
        storage.members, storage.activities
    )
    dispatcher.register(DomainEvent, activity_handler.handle)
    services: AppServices = AppServices(
        auth=AuthService(
            storage.members,
            storage.activities,
            password_hasher,
            dispatcher,
            verification,
        ),
        meetings=MeetingService(
            storage.members,
            storage.meetings,
            storage.issues,
            dispatcher,
            storage.meeting_join_requests,
        ),
        issues=IssueService(
            storage.members,
            storage.meetings,
            storage.issues,
            dispatcher,
            storage.join_requests,
        ),
        comments=CommentService(
            storage.issues,
            storage.comments,
            dispatcher,
            storage.attachments,
            attachment_store,
        ),
        polls=PollService(storage.issues, storage.polls, dispatcher),
        conclusions=ConclusionService(storage.issues, storage.conclusions, dispatcher),
        attachments=AttachmentService(
            storage.issues, storage.attachments, attachment_store
        ),
        deletion=DeletionService(
            storage.meetings,
            storage.issues,
            storage.comments,
            storage.polls,
            storage.conclusions,
            storage.join_requests,
            storage.meeting_join_requests,
            storage.attachments,
            attachment_store,
        ),
        archives=MeetingArchiveService(
            storage.members,
            storage.meetings,
            storage.issues,
            storage.comments,
            storage.polls,
            storage.conclusions,
            storage.attachments,
        ),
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

    @app.errorhandler(413)
    def handle_too_large(error: object) -> tuple[object, int]:
        """Shows a useful error when an upload exceeds the configured limit."""

        response: object = render_template(
            "error.html", status=413, message="上传内容超过 50 MB 限制。"
        )
        return response, 413

    return app
