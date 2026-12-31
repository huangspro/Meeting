# Features: Defines expected domain and application error types.

"""Domain and application errors."""


class DomainError(Exception):
    """Base class for expected business errors."""


class ValidationError(DomainError):
    """Raised when input or a domain value is invalid."""


class AuthenticationError(DomainError):
    """Raised when authentication fails."""


class PermissionDenied(DomainError):
    """Raised when a member lacks permission or membership."""


class NotFoundError(DomainError):
    """Raised when a requested record does not exist."""


class ConflictError(DomainError):
    """Raised when an operation conflicts with the current state."""


class EmailDeliveryError(DomainError):
    """Raised when an OTP email cannot be sent."""
