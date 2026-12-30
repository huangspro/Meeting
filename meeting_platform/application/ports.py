# Features: Defines interfaces required by application services.

"""Application ports for external implementations."""

from abc import ABC, abstractmethod


class PasswordHasher(ABC):
    """Hashes and verifies member passwords."""

    @abstractmethod
    def hash(self, password: str) -> str:
        """Returns a password hash."""

    @abstractmethod
    def verify(self, password: str, password_hash: str) -> bool:
        """Checks a password against a stored hash."""
