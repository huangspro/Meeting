# Features: Implements salted PBKDF2 password hashing.

"""Password hashing adapter."""

import base64
import hashlib
import hmac
import secrets

from meeting_platform.application.ports import PasswordHasher


class Pbkdf2PasswordHasher(PasswordHasher):
    """Hashes passwords with PBKDF2-HMAC-SHA256."""

    def __init__(self, iterations: int = 240_000) -> None:
        """Sets the PBKDF2 work factor."""

        self._iterations: int = iterations

    def hash(self, password: str) -> str:
        """Returns a salted hash string.

        Example:
            encoded = hasher.hash("strong-password")
        """

        salt: bytes = secrets.token_bytes(16)
        digest: bytes = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, self._iterations
        )
        salt_text: str = base64.urlsafe_b64encode(salt).decode("ascii")
        digest_text: str = base64.urlsafe_b64encode(digest).decode("ascii")
        return f"pbkdf2_sha256${self._iterations}${salt_text}${digest_text}"

    def verify(self, password: str, password_hash: str) -> bool:
        """Checks a password against an encoded hash."""

        parts: list[str] = password_hash.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        try:
            iterations: int = int(parts[1])
        except ValueError:
            return False
        salt: bytes = base64.urlsafe_b64decode(parts[2])
        expected: bytes = base64.urlsafe_b64decode(parts[3])
        actual: bytes = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(actual, expected)
