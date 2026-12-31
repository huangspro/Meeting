# Features: Defines interfaces required by application services.

"""Application ports for external implementations."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class IncomingAttachment:
    """One uploaded file passed from the web layer to the application."""

    name: str
    content_type: str
    content: bytes


class AttachmentStore(ABC):
    """Stores attachment bytes by issue folder and stored filename."""

    @abstractmethod
    def save(self, issue_id: str, stored_name: str, content: bytes) -> None:
        """Writes attachment content under the issue folder."""

    @abstractmethod
    def delete(self, issue_id: str, stored_name: str) -> None:
        """Deletes attachment content when it still exists."""

    @abstractmethod
    def path(self, issue_id: str, stored_name: str) -> Path:
        """Returns the local path for a stored attachment."""


class EmailSender(ABC):
    """Sends one plain-text email message."""

    @abstractmethod
    def send(self, to: str, subject: str, body: str) -> None:
        """Sends email to one recipient."""


class PasswordHasher(ABC):
    """Hashes and verifies member passwords."""

    @abstractmethod
    def hash(self, password: str) -> str:
        """Returns a password hash."""

    @abstractmethod
    def verify(self, password: str, password_hash: str) -> bool:
        """Checks a password against a stored hash."""
