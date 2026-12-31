# Features: Defines domain enums for comments, issues, polls, and permissions.

"""Domain enumerations."""

from enum import Enum


class CommentType(str, Enum):
    """Purpose selected by a member before posting a comment."""

    PROPOSAL = "proposal"
    ERROR_REPORT = "error_report"
    DATA_SUPPLEMENT = "data_supplement"
    HELP_REQUEST = "help_request"
    CLARIFICATION_REQUEST = "clarification_request"
    QUESTION = "question"
    OBJECTION = "objection"
    RISK_ALERT = "risk_alert"
    ALTERNATIVE_PROPOSAL = "alternative_proposal"


class IssueStatus(str, Enum):
    """Lifecycle states of an issue."""

    OPEN = "open"
    CONCLUDED = "concluded"
    CLOSED = "closed"


class ConclusionStatus(str, Enum):
    """Confirmation states of an issue conclusion."""

    PROPOSED = "proposed"
    CONFIRMED = "confirmed"


class PollStatus(str, Enum):
    """Lifecycle states of a poll."""

    OPEN = "open"
    CLOSED = "closed"


class JoinRequestStatus(str, Enum):
    """Lifecycle states of a request to join an issue."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class VerificationPurpose(str, Enum):
    """Purposes for emailed one-time codes."""

    REGISTER = "register"
    PASSWORD_RESET = "password_reset"


class PlatformPermission(str, Enum):
    """Permissions that apply to the whole platform."""

    CREATE_MEETING = "create_meeting"
    ADMIN = "admin"


class IssuePermission(str, Enum):
    """Permissions assigned separately for each issue."""

    VIEW = "view"
    EDIT = "edit"
    COMMENT = "comment"
    CREATE_SUB_ISSUE = "create_sub_issue"
    MANAGE_MEMBERS = "manage_members"
    VOTE = "vote"
    MANAGE_POLLS = "manage_polls"
    PROPOSE_CONCLUSION = "propose_conclusion"
    CONFIRM_CONCLUSION = "confirm_conclusion"
    CLOSE = "close"
    REOPEN = "reopen"
