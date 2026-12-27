"""Restart replay from the durable log into the metadata state machine."""

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from uuid import UUID

import pytest

from distributedfs.common.messages import LogEntry
from distributedfs.common.models import Catalog, CreateFileCommand, FileMetadata
from distributedfs.consensus.log import RaftLog
from distributedfs.consensus.replay import replay_committed
from distributedfs.metadata.state_machine import MetadataStateMachine


def command(number: int, filename: str) -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=1,
        sha256=hashlib.sha256(b"a").hexdigest(),
        replicas=("storage-1", "storage-2"),
    )


def entry(index: int, item: CreateFileCommand | None = None) -> LogEntry:
    return LogEntry(index=index, term=1, command=item)


def file_at(index: int, item: CreateFileCommand) -> FileMetadata:
    return FileMetadata(index=index, **item.model_dump())


@pytest.fixture
def stores(tmp_path: Path) -> Iterator[tuple[RaftLog, MetadataStateMachine]]:
    log = RaftLog(tmp_path / "raft.sqlite")
    machine = MetadataStateMachine(tmp_path / "metadata.sqlite")
    try:
        log.initialize()
        machine.initialize()
        yield log, machine
    finally:
        log.close()
        machine.close()


def test_replay_is_empty_when_nothing_is_committed(
    stores: tuple[RaftLog, MetadataStateMachine],
) -> None:
    log, machine = stores
    log.append((entry(1, command(1, "a.txt")),))
    assert replay_committed(log, machine) == 0
    assert machine.snapshot() == Catalog(applied=0, files=())


def test_replay_applies_committed_entries_in_order(
    stores: tuple[RaftLog, MetadataStateMachine],
) -> None:
    log, machine = stores
    first, second = command(1, "a.txt"), command(2, "b.txt")
    log.append((entry(1, first), entry(2), entry(3, second)))
    log.commit(3)
    assert replay_committed(log, machine) == 3
    assert machine.snapshot() == Catalog(
        applied=3, files=(file_at(1, first), file_at(3, second))
    )


def test_uncommitted_tail_is_not_applied(stores: tuple[RaftLog, MetadataStateMachine]) -> None:
    log, machine = stores
    first, second = command(1, "a.txt"), command(2, "b.txt")
    log.append((entry(1, first), entry(2, second)))
    log.commit(1)
    assert replay_committed(log, machine) == 1
    assert machine.snapshot() == Catalog(applied=1, files=(file_at(1, first),))


def test_second_replay_applies_nothing(stores: tuple[RaftLog, MetadataStateMachine]) -> None:
    log, machine = stores
    item = command(1, "a.txt")
    log.append((entry(1, item),))
    log.commit(1)
    assert replay_committed(log, machine) == 1
    snapshot = machine.snapshot()
    assert replay_committed(log, machine) == 0
    assert machine.snapshot() == snapshot


def test_replay_resumes_after_restart(tmp_path: Path) -> None:
    first, second = command(1, "a.txt"), command(2, "b.txt")
    with closing(RaftLog(tmp_path / "raft.sqlite")) as log, closing(
        MetadataStateMachine(tmp_path / "metadata.sqlite")
    ) as machine:
        log.initialize()
        machine.initialize()
        log.append((entry(1, first), entry(2, second)))
        log.commit(1)
        assert replay_committed(log, machine) == 1
        log.commit(2)
    with closing(RaftLog(tmp_path / "raft.sqlite")) as log, closing(
        MetadataStateMachine(tmp_path / "metadata.sqlite")
    ) as machine:
        log.initialize()
        machine.initialize()
        assert replay_committed(log, machine) == 1
        assert machine.snapshot() == Catalog(
            applied=2, files=(file_at(1, first), file_at(2, second))
        )
        assert replay_committed(log, machine) == 0


def test_replay_records_the_ledger_for_retries(
    stores: tuple[RaftLog, MetadataStateMachine],
) -> None:
    log, machine = stores
    item = command(1, "a.txt")
    log.append((entry(1, item),))
    log.commit(1)
    replay_committed(log, machine)
    result = machine.apply(entry(2, item))
    assert result is not None and result.outcome == "created"
    assert result.file == file_at(1, item)


def test_applied_beyond_the_commit_fails_closed(
    stores: tuple[RaftLog, MetadataStateMachine],
) -> None:
    log, machine = stores
    log.append((entry(1, command(1, "a.txt")),))
    machine.apply(entry(1, command(1, "a.txt")))
    with pytest.raises(ValueError, match="exceeds"):
        replay_committed(log, machine)


def test_missing_committed_entry_fails_closed(tmp_path: Path) -> None:
    with closing(RaftLog(tmp_path / "raft.sqlite")) as log:
        log.initialize()
        log.append((entry(1, command(1, "a.txt")),))
        log.commit(1)
    with sqlite3.connect(tmp_path / "raft.sqlite") as raw:
        raw.execute("DELETE FROM raft_log WHERE idx = 1")
    with closing(RaftLog(tmp_path / "raft.sqlite")) as log, closing(
        MetadataStateMachine(tmp_path / "metadata.sqlite")
    ) as machine:
        log.initialize()
        machine.initialize()
        with pytest.raises(ValueError, match="Missing committed entry"):
            replay_committed(log, machine)
        assert machine.snapshot() == Catalog(applied=0, files=())
