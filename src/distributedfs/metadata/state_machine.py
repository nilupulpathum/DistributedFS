"""Deterministic metadata state machine for ordered Raft entries."""

import json
import sqlite3
from pathlib import Path
from uuid import UUID

from distributedfs.common.messages import LogEntry
from distributedfs.common.models import ApplyResult, Catalog, CreateFileCommand, FileMetadata


class MetadataStateMachine:
    """Apply exactly the next committed entry and persist its result atomically.

    Filename ownership is decided by log order, never by wall time or stamps.
    The result ledger makes retries and duplicate log entries idempotent.
    """

    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path, timeout=1.0)

    def initialize(self) -> None:
        """Create empty state on first use. Preserve an existing ledger."""
        self._db.execute("PRAGMA synchronous = FULL")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            if self._db.execute("PRAGMA schema_version").fetchone()[0] == 0:
                self._db.execute("""
                    CREATE TABLE metadata_meta (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        applied_index INTEGER NOT NULL CHECK (applied_index >= 0)
                    )
                """)
                self._db.execute("""
                    CREATE TABLE metadata_files (
                        filename TEXT PRIMARY KEY,
                        request_id TEXT NOT NULL,
                        sha256 TEXT NOT NULL,
                        size INTEGER NOT NULL,
                        replicas TEXT NOT NULL,
                        entry_index INTEGER NOT NULL UNIQUE CHECK (entry_index >= 1)
                    )
                """)
                self._db.execute("""
                    CREATE TABLE metadata_results (
                        request_id TEXT PRIMARY KEY,
                        filename TEXT NOT NULL,
                        sha256 TEXT NOT NULL,
                        size INTEGER NOT NULL,
                        outcome TEXT NOT NULL CHECK (outcome IN ('created', 'name_conflict'))
                    )
                """)
                self._db.execute("INSERT INTO metadata_meta VALUES (1, 0)")
            self.applied_index()

    def close(self) -> None:
        """Release the connection without committing unfinished changes."""
        self._db.close()

    def applied_index(self) -> int:
        row = self._db.execute("SELECT applied_index FROM metadata_meta WHERE id = 1").fetchone()
        if row is None:
            raise sqlite3.DatabaseError("Missing metadata state")
        return row[0]

    def apply(self, entry: LogEntry) -> ApplyResult | None:
        """Apply the next entry with its file effect, ledger record and index."""
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            if entry.index != self.applied_index() + 1:
                raise ValueError("Expected the next committed entry")
            result = None if entry.command is None else self._decide(entry.index, entry.command)
            self._db.execute(
                "UPDATE metadata_meta SET applied_index = ? WHERE id = 1", (entry.index,)
            )
            return result

    def result_for(self, command: CreateFileCommand) -> ApplyResult | None:
        """Return the ledger outcome for a request ID already applied."""
        return self._saved_result(command)

    def snapshot(self) -> Catalog:
        """Return the applied index and files sorted by filename."""
        rows = self._db.execute(
            "SELECT entry_index, request_id, filename, size, sha256, replicas "
            "FROM metadata_files ORDER BY filename"
        ).fetchall()
        files = tuple(
            FileMetadata(
                index=index,
                request_id=UUID(request_id),
                filename=filename,
                size=size,
                sha256=sha256,
                replicas=tuple(json.loads(replicas)),
            )
            for index, request_id, filename, size, sha256, replicas in rows
        )
        return Catalog(applied=self.applied_index(), files=files)

    def _decide(self, index: int, command: CreateFileCommand) -> ApplyResult:
        saved = self._saved_result(command)
        if saved is not None:
            return saved
        if self._file_by_name(command.filename) is not None:
            self._record(command, "name_conflict")
            return ApplyResult(request_id=command.request_id, outcome="name_conflict", file=None)
        self._db.execute(
            "INSERT INTO metadata_files "
            "(filename, request_id, sha256, size, replicas, entry_index) VALUES (?, ?, ?, ?, ?, ?)",
            (
                command.filename,
                str(command.request_id),
                command.sha256,
                command.size,
                json.dumps(list(command.replicas)),
                index,
            ),
        )
        self._record(command, "created")
        return ApplyResult(
            request_id=command.request_id,
            outcome="created",
            file=FileMetadata(index=index, **command.model_dump()),
        )

    def _saved_result(self, command: CreateFileCommand) -> ApplyResult | None:
        row = self._db.execute(
            "SELECT filename, sha256, size, outcome FROM metadata_results WHERE request_id = ?",
            (str(command.request_id),),
        ).fetchone()
        if row is None:
            return None
        filename, sha256, size, outcome = row
        if (filename, sha256, size) != (command.filename, command.sha256, command.size):
            # The same ID with different input never replaces the first record.
            return ApplyResult(request_id=command.request_id, outcome="id_reused", file=None)
        if outcome == "created":
            created = self._file_by_name(filename)
            if created is None:
                raise sqlite3.DatabaseError("Created file is missing from the catalog")
            return ApplyResult(request_id=command.request_id, outcome="created", file=created)
        return ApplyResult(request_id=command.request_id, outcome="name_conflict", file=None)

    def _file_by_name(self, filename: str) -> FileMetadata | None:
        row = self._db.execute(
            "SELECT entry_index, request_id, filename, size, sha256, replicas "
            "FROM metadata_files WHERE filename = ?",
            (filename,),
        ).fetchone()
        if row is None:
            return None
        index, request_id, name, size, sha256, replicas = row
        return FileMetadata(
            index=index,
            request_id=UUID(request_id),
            filename=name,
            size=size,
            sha256=sha256,
            replicas=tuple(json.loads(replicas)),
        )

    def _record(self, command: CreateFileCommand, outcome: str) -> None:
        self._db.execute(
            "INSERT INTO metadata_results (request_id, filename, sha256, size, outcome) "
            "VALUES (?, ?, ?, ?, ?)",
            (str(command.request_id), command.filename, command.sha256, command.size, outcome),
        )
