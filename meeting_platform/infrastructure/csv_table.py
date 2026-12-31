# Features: Provides atomic CSV table reads and writes.

"""Low-level CSV table storage."""

import csv
import json
from collections.abc import Iterable
from pathlib import Path
from threading import RLock


def encode_list(values: Iterable[str]) -> str:
    """Encodes string values as a JSON array."""

    encoded: str = json.dumps(list(values), ensure_ascii=False)
    return encoded


def decode_list(value: str) -> list[str]:
    """Decodes a JSON string array."""

    decoded: list[str] = json.loads(value)
    return decoded


class CsvTable:
    """Reads and atomically replaces one CSV table."""

    def __init__(self, path: Path, fieldnames: tuple[str, ...]) -> None:
        """Stores table path, schema, and lock."""

        self._path: Path = path
        self._fieldnames: tuple[str, ...] = fieldnames
        self._lock: RLock = RLock()
        self._ensure_exists()

    def _ensure_exists(self) -> None:
        """Creates a missing CSV file with its header row."""

        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            # Create a header-only file so every table has a stable schema.
            if not self._path.exists():
                self._write_unlocked([])

    def read(self) -> list[dict[str, str]]:
        """Returns all rows."""

        with self._lock:
            return self._read_unlocked()

    def upsert(self, identifier: str, row: dict[str, str]) -> None:
        """Replaces a matching row or appends a new row."""

        with self._lock:
            rows: list[dict[str, str]] = self._read_unlocked()
            row_index: int | None = None
            for index, current in enumerate(rows):
                if current.get("id") == identifier:
                    row_index = index
                    break
            if row_index is None:
                rows.append(row)
            else:
                rows[row_index] = row
            self._write_unlocked(rows)

    def delete(self, identifier: str) -> None:
        """Deletes the row with a matching id when present."""

        with self._lock:
            rows: list[dict[str, str]] = self._read_unlocked()
            remaining: list[dict[str, str]] = [
                row for row in rows if row.get("id") != identifier
            ]
            if len(remaining) != len(rows):
                self._write_unlocked(remaining)

    def _read_unlocked(self) -> list[dict[str, str]]:
        """Reads rows without taking the lock."""

        rows: list[dict[str, str]] = []
        if not self._path.exists():
            self._write_unlocked([])
            return rows
        with self._path.open("r", encoding="utf-8", newline="") as handle:
            reader: csv.DictReader = csv.DictReader(handle)
            rows = [dict(row) for row in reader]
        return rows

    def _write_unlocked(self, rows: list[dict[str, str]]) -> None:
        """Writes a full table through a temporary file."""

        # Write through a temporary file before replacing the active table.
        temporary_path: Path = self._path.with_name(f".{self._path.name}.tmp")
        with temporary_path.open("w", encoding="utf-8", newline="") as handle:
            writer: csv.DictWriter = csv.DictWriter(handle, fieldnames=self._fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        temporary_path.replace(self._path)
