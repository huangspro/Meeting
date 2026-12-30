# Features: Stores comments and polls in CSV files.

"""CSV comment and poll repositories."""

import json

from meeting_platform.domain.entities import Comment, Poll
from meeting_platform.domain.enums import CommentType, PollStatus
from meeting_platform.domain.repositories import (
    CommentRepository,
    PollRepository,
)
from meeting_platform.infrastructure.csv_table import (
    CsvTable,
    decode_list,
    encode_list,
)


class CsvCommentRepository(CommentRepository):
    """Stores comments in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the comment table."""

        self._table: CsvTable = table

    def get(self, comment_id: str) -> Comment | None:
        """Returns a comment by id."""

        for row in self._table.read():
            if row["id"] == comment_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Comment]:
        """Returns all comments."""

        comments: list[Comment] = [self._from_row(row) for row in self._table.read()]
        return comments

    def save(self, comment: Comment) -> None:
        """Creates or updates a comment."""

        row: dict[str, str] = {
            "id": comment.id,
            "issue_id": comment.issue_id,
            "author_id": comment.author_id,
            "comment_type": comment.comment_type.value,
            "text": comment.text,
            "attachment_names": encode_list(comment.attachment_names),
            "created_at": comment.created_at,
        }
        self._table.upsert(comment.id, row)

    def delete(self, comment_id: str) -> None:
        """Deletes a comment."""

        self._table.delete(comment_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Comment:
        """Builds a comment from a CSV row."""

        return Comment(
            id=row["id"],
            issue_id=row["issue_id"],
            author_id=row["author_id"],
            comment_type=CommentType(row["comment_type"]),
            text=row["text"],
            attachment_names=decode_list(row["attachment_names"]),
            created_at=row["created_at"],
        )


class CsvPollRepository(PollRepository):
    """Stores polls in a CSV file."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the poll table."""

        self._table: CsvTable = table

    def get(self, poll_id: str) -> Poll | None:
        """Returns a poll by id."""

        for row in self._table.read():
            if row["id"] == poll_id:
                return self._from_row(row)
        return None

    def list(self) -> list[Poll]:
        """Returns all polls."""

        polls: list[Poll] = [self._from_row(row) for row in self._table.read()]
        return polls

    def save(self, poll: Poll) -> None:
        """Creates or updates a poll."""

        row: dict[str, str] = {
            "id": poll.id,
            "issue_id": poll.issue_id,
            "created_by": poll.created_by,
            "question": poll.question,
            "options": json.dumps(poll.options, ensure_ascii=False),
            "votes": json.dumps(poll.votes, ensure_ascii=False),
            "status": poll.status.value,
            "created_at": poll.created_at,
            "closed_at": poll.closed_at or "",
        }
        self._table.upsert(poll.id, row)

    def delete(self, poll_id: str) -> None:
        """Deletes a poll."""

        self._table.delete(poll_id)

    @staticmethod
    def _from_row(row: dict[str, str]) -> Poll:
        """Builds a poll from a CSV row."""

        options: dict[str, str] = json.loads(row["options"])
        votes: dict[str, str] = json.loads(row["votes"])
        return Poll(
            id=row["id"],
            issue_id=row["issue_id"],
            created_by=row["created_by"],
            question=row["question"],
            options=options,
            votes=votes,
            status=PollStatus(row["status"]),
            created_at=row["created_at"],
            closed_at=row["closed_at"] or None,
        )
