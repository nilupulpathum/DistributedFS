"""Durable Raft log entries, conflict truncation and commit progress."""

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from uuid import UUID

import pytest

from distributedfs.common.messages import LogEntry
from distributedfs.common.models import CreateFileCommand
from distributedfs.consensus.log import RaftLog

COMMAND = CreateFileCommand(
    request_id=UUID(int=7),
    filename="a.txt",
    size=1,
    sha256=hashlib.sha256(b"a").hexdigest(),
    replicas=("storage-1", "storage-2"),
)


def entry(index: int, term: int, command: CreateFileCommand | None = None) -> LogEntry:
    return LogEntry(index=index, term=term, command=command)


@pytest.fixture
def log(tmp_path: Path) -> Iterator[RaftLog]:
    with closing(RaftLog(tmp_path / "raft.sqlite")) as db:
        db.initialize()
        yield db


def test_new_log_is_empty(log: RaftLog) -> None:
    assert log.last_entry() is None
    assert log.last_index() == 0
    assert log.entry(0) is None and log.entry(1) is None
    assert log.suffix(1) == ()
    assert log.term_at(0) == 0
    assert log.commit_index() == 0


def test_append_and_read_contiguous_entries(log: RaftLog) -> None:
    entries = (entry(1, 1), entry(2, 1, COMMAND), entry(3, 2))
    log.append(entries)
    assert log.last_entry() == entries[-1]
    assert log.last_index() == 3
    assert log.entry(2) == entries[1]
    assert log.entry(4) is None
    assert log.suffix(2) == entries[1:]
    assert log.suffix(2, 2) == (entries[1],)
    assert log.term_at(3) == 2


def test_command_round_trips_through_sqlite(log: RaftLog) -> None:
    log.append((entry(1, 1, COMMAND),))
    restored = log.entry(1)
    assert restored is not None and restored.command == COMMAND


def test_append_rejects_a_gap(log: RaftLog) -> None:
    log.append((entry(1, 1),))
    with pytest.raises(ValueError, match="contiguous"):
        log.append((entry(3, 1),))
    assert log.last_index() == 1


def test_append_rejects_a_duplicate_index(log: RaftLog) -> None:
    log.append((entry(1, 1),))
    with pytest.raises(ValueError, match="contiguous"):
        log.append((entry(1, 2),))
    assert log.last_index() == 1


def test_append_rejects_decreasing_terms_atomically(log: RaftLog) -> None:
    log.append((entry(1, 2),))
    with pytest.raises(ValueError, match="term"):
        log.append((entry(2, 3), entry(3, 1)))
    assert log.last_index() == 1
    assert log.entry(2) is None


def test_empty_append_changes_nothing(log: RaftLog) -> None:
    log.append(())
    assert log.last_index() == 0


def test_truncate_repairs_only_the_uncommitted_suffix(log: RaftLog) -> None:
    log.append((entry(1, 1), entry(2, 1), entry(3, 1)))
    log.commit(1)
    with pytest.raises(ValueError, match="committed"):
        log.truncate_from(1)
    log.truncate_from(2)
    assert log.last_index() == 1
    log.append((entry(2, 4),))
    assert log.entry(2) == entry(2, 4)
    log.truncate_from(9)


def test_truncate_requires_a_positive_index(log: RaftLog) -> None:
    with pytest.raises(ValueError):
        log.truncate_from(0)


def test_commit_progress_is_monotonic_and_bounded(log: RaftLog) -> None:
    log.append((entry(1, 1), entry(2, 1), entry(3, 1)))
    log.commit(2)
    log.commit(2)
    assert log.commit_index() == 2
    with pytest.raises(ValueError, match="decrease"):
        log.commit(1)
    with pytest.raises(ValueError, match="exceeds"):
        log.commit(4)
    assert log.commit_index() == 2


def test_restart_recovers_entries_and_commit(tmp_path: Path) -> None:
    path = tmp_path / "raft.sqlite"
    with closing(RaftLog(path)) as db:
        db.initialize()
        db.append((entry(1, 1), entry(2, 1, COMMAND), entry(3, 2)))
        db.commit(2)
    with closing(RaftLog(path)) as reopened:
        reopened.initialize()
        assert reopened.last_entry() == entry(3, 2)
        assert reopened.entry(2) == entry(2, 1, COMMAND)
        assert reopened.commit_index() == 2


def test_separate_files_are_independent(tmp_path: Path) -> None:
    with closing(RaftLog(tmp_path / "one.sqlite")) as first, closing(
        RaftLog(tmp_path / "two.sqlite")
    ) as second:
        first.initialize()
        second.initialize()
        first.append((entry(1, 1),))
        assert second.last_index() == 0


def test_missing_metadata_fails_closed(log: RaftLog, tmp_path: Path) -> None:
    path = tmp_path / "raft.sqlite"
    log.close()
    with sqlite3.connect(path) as raw:
        raw.execute("DELETE FROM raft_meta")
    with closing(RaftLog(path)) as reopened:
        with pytest.raises(sqlite3.DatabaseError, match="metadata"):
            reopened.commit_index()


def test_corrupt_command_fails_closed(log: RaftLog, tmp_path: Path) -> None:
    log.append((entry(1, 1, COMMAND),))
    path = tmp_path / "raft.sqlite"
    log.close()
    with sqlite3.connect(path) as raw:
        raw.execute("UPDATE raft_log SET command = '{' WHERE idx = 1")
    with closing(RaftLog(path)) as reopened:
        with pytest.raises(sqlite3.DatabaseError, match="log entry"):
            reopened.entry(1)


def test_missing_entry_term_is_explicit(log: RaftLog) -> None:
    with pytest.raises(ValueError, match="Missing"):
        log.term_at(1)
