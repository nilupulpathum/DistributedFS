"""Deterministic metadata application with a durable result ledger."""

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from uuid import UUID

import pytest

from distributedfs.common.messages import LogEntry
from distributedfs.common.models import ApplyResult, Catalog, CreateFileCommand, FileMetadata
from distributedfs.metadata.state_machine import MetadataStateMachine


def command(
    number: int,
    filename: str = "a.txt",
    content: str = "a",
    replicas: tuple[str, ...] = ("storage-1", "storage-2"),
) -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=len(content),
        sha256=hashlib.sha256(content.encode()).hexdigest(),
        replicas=replicas,
    )


def entry(index: int, item: CreateFileCommand | None = None) -> LogEntry:
    return LogEntry(index=index, term=1, command=item)


def file_at(index: int, item: CreateFileCommand) -> FileMetadata:
    return FileMetadata(index=index, **item.model_dump())


@pytest.fixture
def machine(tmp_path: Path) -> Iterator[MetadataStateMachine]:
    with closing(MetadataStateMachine(tmp_path / "metadata.sqlite")) as db:
        db.initialize()
        yield db


def test_new_state_is_empty(machine: MetadataStateMachine) -> None:
    assert machine.snapshot() == Catalog(applied=0, files=())


def test_apply_creates_the_first_file(machine: MetadataStateMachine) -> None:
    item = command(1)
    result = machine.apply(entry(1, item))
    assert result == ApplyResult(request_id=item.request_id, outcome="created", file=file_at(1, item))
    assert machine.snapshot() == Catalog(applied=1, files=(file_at(1, item),))


def test_noop_advances_the_applied_index(machine: MetadataStateMachine) -> None:
    assert machine.apply(entry(1)) is None
    assert machine.apply(entry(2)) is None
    assert machine.snapshot() == Catalog(applied=2, files=())


def test_first_name_wins(machine: MetadataStateMachine) -> None:
    winner = command(1, "a.txt", "first")
    loser = command(2, "a.txt", "second")
    machine.apply(entry(1, winner))
    result = machine.apply(entry(2, loser))
    assert result == ApplyResult(request_id=loser.request_id, outcome="name_conflict", file=None)
    assert machine.snapshot() == Catalog(applied=2, files=(file_at(1, winner),))


def test_identical_content_still_conflicts_on_the_name(machine: MetadataStateMachine) -> None:
    first = command(1, "a.txt", "same")
    second = command(2, "a.txt", "same")
    machine.apply(entry(1, first))
    assert machine.apply(entry(2, second)).outcome == "name_conflict"


def test_retry_returns_the_first_result(machine: MetadataStateMachine) -> None:
    item = command(1)
    first = machine.apply(entry(1, item))
    retry = machine.apply(entry(2, item))
    assert retry == first
    assert retry is not None and retry.file is not None and retry.file.index == 1
    assert machine.snapshot() == Catalog(applied=2, files=(file_at(1, item),))


def test_retry_ignores_changed_replicas(machine: MetadataStateMachine) -> None:
    item = command(1)
    first = machine.apply(entry(1, item))
    changed = command(1, replicas=("storage-2", "storage-3"))
    assert machine.apply(entry(2, changed)) == first
    snapshot = machine.snapshot()
    assert snapshot.files[0].replicas == item.replicas


def test_conflict_retry_stays_a_conflict(machine: MetadataStateMachine) -> None:
    machine.apply(entry(1, command(1, "a.txt")))
    loser = command(2, "a.txt")
    machine.apply(entry(2, loser))
    assert machine.apply(entry(3, loser)).outcome == "name_conflict"
    assert machine.snapshot().applied == 3


def test_reused_id_with_different_input_is_rejected(machine: MetadataStateMachine) -> None:
    original = command(1, "a.txt", "a")
    machine.apply(entry(1, original))
    changes = (command(1, "b.txt", "a"), command(1, "a.txt", "b"))
    for index, changed in enumerate(changes, start=2):
        result = machine.apply(entry(index, changed))
        assert result == ApplyResult(request_id=original.request_id, outcome="id_reused", file=None)
        assert machine.snapshot().applied == index
        assert machine.snapshot().files == (file_at(1, original),)


def test_catalog_is_sorted_by_filename(machine: MetadataStateMachine) -> None:
    second = command(1, "z.txt")
    first = command(2, "a.txt")
    machine.apply(entry(1, second))
    machine.apply(entry(2, first))
    assert [item.filename for item in machine.snapshot().files] == ["a.txt", "z.txt"]


def test_out_of_order_entry_changes_nothing(machine: MetadataStateMachine) -> None:
    with pytest.raises(ValueError, match="next committed"):
        machine.apply(entry(2, command(1)))
    assert machine.snapshot() == Catalog(applied=0, files=())
    machine.apply(entry(1, command(1)))
    with pytest.raises(ValueError, match="next committed"):
        machine.apply(entry(1, command(1)))


def test_restart_restores_files_and_ledger(tmp_path: Path) -> None:
    path = tmp_path / "metadata.sqlite"
    created = command(1, "a.txt")
    conflicted = command(2, "a.txt")
    with closing(MetadataStateMachine(path)) as db:
        db.initialize()
        db.apply(entry(1, created))
        db.apply(entry(2, conflicted))
        first = db.apply(entry(3, created))
    with closing(MetadataStateMachine(path)) as reopened:
        reopened.initialize()
        assert reopened.snapshot() == Catalog(applied=3, files=(file_at(1, created),))
        assert reopened.apply(entry(4, created)) == first
        assert reopened.apply(entry(5, conflicted)).outcome == "name_conflict"


def test_result_for_returns_the_recorded_outcome(machine: MetadataStateMachine) -> None:
    created = command(1, "a.txt")
    conflicted = command(2, "a.txt")
    first = machine.apply(entry(1, created))
    machine.apply(entry(2, conflicted))
    assert machine.result_for(created) == first
    outcome = machine.result_for(conflicted)
    assert outcome is not None and outcome.outcome == "name_conflict"
    changed = machine.result_for(command(1, "b.txt"))
    assert changed is not None and changed.outcome == "id_reused"
    assert machine.result_for(command(99, "z.txt")) is None


def test_missing_metadata_fails_closed(machine: MetadataStateMachine, tmp_path: Path) -> None:
    path = tmp_path / "metadata.sqlite"
    machine.close()
    with sqlite3.connect(path) as raw:
        raw.execute("DELETE FROM metadata_meta")
    with closing(MetadataStateMachine(path)) as reopened:
        with pytest.raises(sqlite3.DatabaseError, match="state"):
            reopened.applied_index()
