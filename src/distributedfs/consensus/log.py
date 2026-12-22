"""Durable Raft log entries and commit progress for one voter."""

import sqlite3
from collections.abc import Iterable
from pathlib import Path

from distributedfs.common.messages import LogEntry
from distributedfs.common.models import CreateFileCommand


class RaftLog:
    """Use one instance per voter on a single worker thread.

    Indexes start at one and stay contiguous. Terms never decrease along the
    log. Committed entries are immutable and the commit index only advances.
    """

    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path, timeout=1.0)

    def initialize(self) -> None:
        """Create empty state on first use. Preserve an existing log."""
        self._db.execute("PRAGMA synchronous = FULL")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            # Check schema history rather than page count: a fresh database
            # already has pages once the transaction starts.
            if self._db.execute("PRAGMA schema_version").fetchone()[0] == 0:
                self._db.execute("""
                    CREATE TABLE raft_log (
                        idx INTEGER PRIMARY KEY CHECK (idx >= 1),
                        term INTEGER NOT NULL CHECK (term >= 1),
                        command TEXT
                    )
                """)
                self._db.execute("""
                    CREATE TABLE raft_meta (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        commit_index INTEGER NOT NULL CHECK (commit_index >= 0)
                    )
                """)
                self._db.execute("INSERT INTO raft_meta VALUES (1, 0)")
            # An existing database with missing state must fail closed.
            self.commit_index()

    def close(self) -> None:
        """Release the connection without committing unfinished changes."""
        self._db.close()

    def last_entry(self) -> LogEntry | None:
        row = self._db.execute(
            "SELECT idx, term, command FROM raft_log ORDER BY idx DESC LIMIT 1"
        ).fetchone()
        return None if row is None else self._decode(*row)

    def last_index(self) -> int:
        row = self._db.execute("SELECT MAX(idx) FROM raft_log").fetchone()
        return row[0] or 0

    def entry(self, index: int) -> LogEntry | None:
        """Return one stored entry, or None for the empty prefix and beyond the tail."""
        if index < 0:
            raise ValueError("Index cannot be negative")
        if index == 0:
            return None
        row = self._db.execute(
            "SELECT idx, term, command FROM raft_log WHERE idx = ?", (index,)
        ).fetchone()
        return None if row is None else self._decode(*row)

    def suffix(self, start: int, end: int | None = None) -> tuple[LogEntry, ...]:
        """Return entries from start through end, both inclusive."""
        if start < 0 or (end is not None and end < start):
            raise ValueError("Expected 0 <= start <= end")
        lower = max(start, 1)
        if end is None:
            rows = self._db.execute(
                "SELECT idx, term, command FROM raft_log WHERE idx >= ? ORDER BY idx",
                (lower,),
            ).fetchall()
        else:
            rows = self._db.execute(
                "SELECT idx, term, command FROM raft_log "
                "WHERE idx >= ? AND idx <= ? ORDER BY idx",
                (lower, end),
            ).fetchall()
        return tuple(self._decode(*row) for row in rows)

    def term_at(self, index: int) -> int:
        """Return the term at index, with zero for the empty prefix."""
        if index == 0:
            return 0
        if index < 0:
            raise ValueError("Index cannot be negative")
        row = self._db.execute("SELECT term FROM raft_log WHERE idx = ?", (index,)).fetchone()
        if row is None:
            raise ValueError(f"Missing log entry {index}")
        return row[0]

    def append(self, entries: Iterable[LogEntry]) -> None:
        """Persist one contiguous batch after the tail, all or nothing."""
        batch = tuple(entries)
        if not batch:
            return
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            last_index, last_term = self._tail()
            for offset, item in enumerate(batch, start=1):
                if item.index != last_index + offset:
                    raise ValueError("Entries must be contiguous after the last index")
                if item.term < last_term:
                    raise ValueError("Log terms must not decrease")
                last_term = item.term
            self._db.executemany(
                "INSERT INTO raft_log (idx, term, command) VALUES (?, ?, ?)",
                [
                    (item.index, item.term, None if item.command is None else item.command.model_dump_json())
                    for item in batch
                ],
            )

    def truncate_from(self, index: int) -> None:
        """Delete an uncommitted suffix so a conflicting leader can replace it."""
        if index <= 0:
            raise ValueError("Truncate index must be positive")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            if index <= self.commit_index():
                raise ValueError("Cannot truncate committed entries")
            self._db.execute("DELETE FROM raft_log WHERE idx >= ?", (index,))

    def commit_index(self) -> int:
        row = self._db.execute("SELECT commit_index FROM raft_meta WHERE id = 1").fetchone()
        if row is None:
            raise sqlite3.DatabaseError("Missing Raft metadata")
        return row[0]

    def commit(self, index: int) -> None:
        """Advance durable commit progress. Never move it backwards."""
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            current = self.commit_index()
            if index < current:
                raise ValueError("Commit index cannot decrease")
            if index > self.last_index():
                raise ValueError("Commit index exceeds the local log")
            self._db.execute("UPDATE raft_meta SET commit_index = ? WHERE id = 1", (index,))

    def _tail(self) -> tuple[int, int]:
        row = self._db.execute("SELECT idx, term FROM raft_log ORDER BY idx DESC LIMIT 1").fetchone()
        return (0, 0) if row is None else row

    def _decode(self, index: int, term: int, command: str | None) -> LogEntry:
        # A corrupt row must never look like an empty prefix.
        try:
            parsed = None if command is None else CreateFileCommand.model_validate_json(command)
            return LogEntry(index=index, term=term, command=parsed)
        except ValueError as exc:
            raise sqlite3.DatabaseError("Invalid log entry") from exc
