"""Local term handling with real SQLite and typed peer messages."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import RaftMessage, Role, TermTracker


@pytest.fixture
def store(tmp_path: Path) -> Iterator[RaftPersistence]:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as db:
        db.initialize()
        db.save_state(ElectionState(3, "metadata-1"))
        yield db


def heartbeat(term: int) -> AppendEntriesRequest:
    return AppendEntriesRequest(
        term=term, leader="metadata-2", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )


@pytest.mark.parametrize("role", ["follower", "candidate", "leader"])
@pytest.mark.parametrize(
    ("message", "hint"),
    [
        (RequestVoteRequest(term=7, candidate="metadata-3", last_index=0, last_term=0), None),
        (RequestVoteResponse(term=7, granted=False), None),
        (heartbeat(7), "metadata-2"),
        (AppendEntriesResponse(term=7, success=False, match_index=0), None),
    ],
)
def test_higher_term_survives_restart(
    store: RaftPersistence, tmp_path: Path, role: Role, message: RaftMessage, hint: str | None
) -> None:
    tracker = TermTracker(store)
    tracker.role = role
    tracker.leader = None if role == "candidate" else "metadata-1"
    assert tracker.observe(message) == "advanced"
    assert tracker.role == "follower"
    assert tracker.leader == hint
    assert tracker.state == ElectionState(7, None)
    store.close()
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as reopened:
        reopened.initialize()
        restored = TermTracker(reopened)
        assert restored.state == ElectionState(7, None)
        assert restored.role == "follower"
        assert restored.leader is None


def test_delayed_reply_and_stale_heartbeat_cannot_replace_leader(store: RaftPersistence) -> None:
    tracker = TermTracker(store)
    tracker.role = "leader"
    tracker.leader = "metadata-1"
    assert tracker.observe(RequestVoteResponse(term=2, granted=True)) == "stale"
    assert tracker.observe(heartbeat(2)) == "stale"
    assert tracker.role == "leader"
    assert tracker.leader == "metadata-1"
    assert tracker.state == store.load_state() == ElectionState(3, "metadata-1")


def test_equal_term_vote_reply_preserves_candidacy(store: RaftPersistence) -> None:
    tracker = TermTracker(store)
    tracker.role = "candidate"
    assert tracker.observe(RequestVoteResponse(term=3, granted=True)) == "current"
    assert tracker.role == "candidate"
    assert tracker.state == store.load_state() == ElectionState(3, "metadata-1")


def test_duplicate_heartbeat_steps_candidate_down_without_erasing_vote(store: RaftPersistence) -> None:
    tracker = TermTracker(store)
    tracker.role = "candidate"
    for _ in range(2):
        assert tracker.observe(heartbeat(3)) == "current"
        assert tracker.role == "follower"
        assert tracker.leader == "metadata-2"
        assert tracker.state == store.load_state() == ElectionState(3, "metadata-1")


def test_failed_save_stops_leader_and_blocks_further_messages(
    store: RaftPersistence, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracker = TermTracker(store)
    tracker.role = "leader"
    tracker.leader = "metadata-1"

    def fail_save(state: ElectionState) -> None:
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(store, "save_state", fail_save)
    with pytest.raises(sqlite3.OperationalError, match="disk full"):
        tracker.observe(heartbeat(5))
    assert tracker.role == "follower"
    assert tracker.leader is None
    assert tracker.state == store.load_state() == ElectionState(3, "metadata-1")
    with pytest.raises(RuntimeError, match="unavailable"):
        tracker.observe(heartbeat(3))
