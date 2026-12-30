# Features: Provides small utilities shared by application and domain code.

"""Common utilities."""

from datetime import datetime, timezone
from uuid import uuid4


def new_id() -> str:
    """Returns a new unique identifier."""

    identifier: str = str(uuid4())
    return identifier


def utc_now() -> str:
    """Returns the current UTC time in ISO format."""

    current_time: datetime = datetime.now(timezone.utc)
    return current_time.isoformat()
