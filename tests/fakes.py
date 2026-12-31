# Features: Provides in-memory test adapters for external integrations.

"""Test doubles for email delivery."""

import re

from meeting_platform.application.ports import EmailSender


class RecordingEmailSender(EmailSender):
    """Records sent messages without using an SMTP server."""

    def __init__(self) -> None:
        """Creates an empty message list."""

        self.messages: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        """Stores one sent message."""

        self.messages.append((to, subject, body))

    def last_code(self) -> str:
        """Returns the six-digit code from the latest message."""

        match: re.Match[str] | None = re.search(
            r"\b(\d{6})\b", self.messages[-1][2]
        )
        if match is None:
            raise AssertionError("No six-digit code found.")
        return match.group(1)
