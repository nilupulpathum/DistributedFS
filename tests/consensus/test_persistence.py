"""Exercise one voter's SQLite file without a network or a running election."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from distributedfs.consensus.persistence import ElectionState, RaftPersistence


def test_new_voter_starts_without_a_vote(tmp_path: Path) -> None:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as store:
        store.initialize()
        assert store.load_state() == ElectionState(current_term=0, voted_for=None)


@pytest.mark.parametrize("vote", [None, "metadata-2"], ids=["no-vote", "voted"])
def test_reopen_preserves_term_and_vote(tmp_path: Path, vote: str | None) -> None:
    path = tmp_path / "voter.sqlite"
    saved = ElectionState(current_term=7, voted_for=vote)
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        store.save_state(saved)
        assert store.load_state() == saved

    with closing(RaftPersistence(path)) as restarted:
        restarted.initialize()
        assert restarted.load_state() == saved


def test_latest_saved_pair_replaces_previous_pair(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        store.save_state(ElectionState(current_term=1, voted_for="metadata-2"))
        store.save_state(ElectionState(current_term=2, voted_for=None))

    with closing(RaftPersistence(path)) as restarted:
        restarted.initialize()
        assert restarted.load_state() == ElectionState(current_term=2, voted_for=None)


def test_voters_have_independent_files(tmp_path: Path) -> None:
    with (
        closing(RaftPersistence(tmp_path / "metadata-1.sqlite")) as first,
        closing(RaftPersistence(tmp_path / "metadata-2.sqlite")) as second,
    ):
        first.initialize()
        second.initialize()
        saved = ElectionState(current_term=3, voted_for="metadata-3")
        first.save_state(saved)
        assert second.load_state() == ElectionState(current_term=0, voted_for=None)
        assert first.load_state() == saved


def test_invalid_database_cannot_silently_reset_a_voter(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    original = b"invalid SQLite database" * 32
    path.write_bytes(original)
    with pytest.raises(sqlite3.DatabaseError):
        with closing(RaftPersistence(path)) as store:
            store.initialize()
            store.load_state()
    assert path.read_bytes() == original


@pytest.mark.parametrize(
    "invalid",
    [ElectionState(2, None), ElectionState(3, None), ElectionState(3, "metadata-3")],
    ids=["older-term", "erase-vote", "switch-candidate"],
)
def test_reject_unsafe_overwrite_after_restart(tmp_path: Path, invalid: ElectionState) -> None:
    path = tmp_path / "voter.sqlite"
    saved = ElectionState(3, "metadata-2")
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        store.save_state(ElectionState(3, None))
        store.save_state(saved)

    with closing(RaftPersistence(path)) as restarted:
        restarted.initialize()
        restarted.save_state(saved)  # Identical retry.
        with pytest.raises(ValueError):
            restarted.save_state(invalid)
        assert restarted.load_state() == saved


@pytest.mark.parametrize(
    "damage",
    [
        "DELETE FROM election_state",
        "DROP TABLE election_state",
        "UPDATE election_state SET voted_for = 'storage-1'",
    ],
    ids=["missing-record", "missing-table", "invalid-voter"],
)
def test_damaged_state_does_not_reset_voter(tmp_path: Path, damage: str) -> None:
    path = tmp_path / "voter.sqlite"
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        store.save_state(ElectionState(4, "metadata-1"))
    with closing(sqlite3.connect(path)) as db:
        db.execute(damage)
        db.commit()
    with closing(RaftPersistence(path)) as restarted, pytest.raises(sqlite3.DatabaseError):
        restarted.initialize()


def test_saved_vote_survives_process_exit_without_close(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    script = """
import os
import sys
from pathlib import Path
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
store = RaftPersistence(Path(sys.argv[1]))
store.initialize()
store.save_state(ElectionState(5, "metadata-2"))
os._exit(0)
"""
    subprocess.run([sys.executable, "-c", script, str(path)], check=True, timeout=10)
    with closing(RaftPersistence(path)) as restarted:
        restarted.initialize()
        assert restarted.load_state() == ElectionState(5, "metadata-2")
