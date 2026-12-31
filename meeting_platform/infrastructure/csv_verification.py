# Features: Stores hashed one-time email codes in a CSV file.

"""CSV verification code repository."""

from meeting_platform.domain.entities import VerificationCode
from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.repositories import VerificationCodeRepository
from meeting_platform.infrastructure.csv_table import CsvTable


class CsvVerificationCodeRepository(VerificationCodeRepository):
    """Stores verification codes in CSV format."""

    def __init__(self, table: CsvTable) -> None:
        """Stores the verification table."""

        self._table: CsvTable = table

    def list(self) -> list[VerificationCode]:
        """Returns all verification codes."""

        return [self._from_row(row) for row in self._table.read()]

    def save(self, code: VerificationCode) -> None:
        """Creates or updates a verification code."""

        row: dict[str, str] = {
            "id": code.id,
            "email": code.email,
            "purpose": code.purpose.value,
            "code_hash": code.code_hash,
            "created_at": code.created_at,
            "expires_at": code.expires_at,
            "used_at": code.used_at or "",
        }
        self._table.upsert(code.id, row)

    @staticmethod
    def _from_row(row: dict[str, str]) -> VerificationCode:
        """Builds a verification code from a CSV row."""

        return VerificationCode(
            id=row["id"],
            email=row["email"],
            purpose=VerificationPurpose(row["purpose"]),
            code_hash=row["code_hash"],
            created_at=row["created_at"],
            expires_at=row["expires_at"],
            used_at=row["used_at"] or None,
        )
