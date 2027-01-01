"""Local election state for one voter. Keep SQLite work off the asyncio event loop."""

import sqlite3
from pathlib import Path

from pydantic import ConfigDict
from pydantic.dataclasses import dataclass

from distributedfs.common.models import Index, Voter


@dataclass(frozen=True, config=ConfigDict(strict=True))
class ElectionState:
    """A term and its corresponding vote form one durable record."""

    current_term: Index
    voted_for: Voter | None

    def __post_init__(self) -> None:
        if self.current_term == 0 and self.voted_for is not None:
            raise ValueError("Term zero cannot have a vote")


class RaftPersistence:
    """Use one instance per voter on a single worker thread."""

    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path, timeout=1.0)

    def initialize(self) -> None:
        """Start a new voter at term zero with no vote. Preserve existing state."""
        self._db.execute("PRAGMA synchronous = FULL")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            # Create the table and the initial record in the same transaction.
            # An existing database with missing state must fail closed.
            if self._db.execute("PRAGMA schema_version").fetchone()[0] == 0:
                self._db.execute("""
                    CREATE TABLE election_state (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        current_term INTEGER NOT NULL CHECK (current_term >= 0),
                        voted_for TEXT
                    )
                """)
                self._db.execute("INSERT INTO election_state VALUES (1, 0, NULL)")
            self.load_state()

    def load_state(self) -> ElectionState:
        """Read the saved pair. A failed read must never look like a new voter."""
        row = self._db.execute(
            "SELECT current_term, voted_for FROM election_state WHERE id = 1"
        ).fetchone()
        if row is None:
            raise sqlite3.DatabaseError("Missing election state")
        try:
            return ElectionState(*row)
        except ValueError as exc:
            raise sqlite3.DatabaseError("Invalid election state") from exc

    def save_state(self, state: ElectionState) -> None:
        """Persist both fields atomically before reporting success."""
        with self._db:
            # Reserve the writer before reading so a stale caller cannot undo a vote.
            self._db.execute("BEGIN IMMEDIATE")
            previous = self.load_state()
            if state.current_term < previous.current_term:
                raise ValueError("Cannot decrease the current term")
            if (
                state.current_term == previous.current_term
                and previous.voted_for is not None
                and state.voted_for != previous.voted_for
            ):
                raise ValueError("Cannot change or clear a vote in the same term")
            self._db.execute(
                "UPDATE election_state SET current_term = ?, voted_for = ? WHERE id = 1",
                (state.current_term, state.voted_for),
            )

    def close(self) -> None:
        """Release the connection without committing unfinished changes."""
        self._db.close()
