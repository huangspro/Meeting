# Features: Groups application services for Flask page handlers.

"""Typed service container for the Flask web layer."""

from dataclasses import dataclass

from meeting_platform.application.attachments import AttachmentService
from meeting_platform.application.auth import AuthService
from meeting_platform.application.conclusions import ConclusionService
from meeting_platform.application.deletion import DeletionService
from meeting_platform.application.discussions import (
    CommentService,
    PollService,
)
from meeting_platform.application.issues import IssueService
from meeting_platform.application.meeting_export import MeetingArchiveService
from meeting_platform.application.meetings import MeetingService


@dataclass(frozen=True)
class AppServices:
    """Application services used by HTTP routes."""

    auth: AuthService
    meetings: MeetingService
    issues: IssueService
    comments: CommentService
    polls: PollService
    conclusions: ConclusionService
    attachments: AttachmentService
    deletion: DeletionService
    archives: MeetingArchiveService
