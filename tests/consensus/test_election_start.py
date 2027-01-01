"""Start one local election on the serialized voter worker, without network traffic."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import pytest

from distributedfs.common.messages import LogEntry, RequestVoteRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker

CONFIG = NodeConfig.model_validate_json(
    (Path(__file__).resolve().parents[2] / "config/development.json").read_bytes()
)
SELF = "metadata-1"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[RaftPersistence]:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as db:
        db.initialize()
        yield db


def test_first_election_saves_one_pair_before_request(
    store: RaftPersistence, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracker = TermTracker(store)
    save = Mock(wraps=store.save_state)
    monkeypatch.setattr(store, "save_state", save)
    request = tracker.start_election(SELF, CONFIG, lambda: None)
    assert request == RequestVoteRequest(term=1, candidate=SELF, last_term=0, last_index=0)
    save.assert_called_once_with(ElectionState(1, SELF))
    assert tracker.role == "candidate"
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as reader:
        assert reader.load_state() == tracker.state == ElectionState(1, SELF)


def test_restart_keeps_self_vote_but_not_candidate_role(tmp_path: Path) -> None:
    path = tmp_path / "node.sqlite"
    with closing(RaftPersistence(path)) as db:
        db.initialize()
        TermTracker(db).start_election(SELF, CONFIG, lambda: None)
    with closing(RaftPersistence(path)) as db:
        db.initialize()
        restarted = TermTracker(db)
        assert restarted.role == "follower"
        assert not restarted.record_vote("metadata-2")
        assert db.load_state() == ElectionState(1, SELF)


def test_retry_uses_fresh_tail_and_ignores_previous_round(store: RaftPersistence) -> None:
    store.save_state(ElectionState(5, "metadata-2"))
    tracker = TermTracker(store)
    tracker.leader = "metadata-2"
    tail = LogEntry(term=4, index=8, command=None)
    assert tracker.start_election(SELF, CONFIG, lambda: tail) == RequestVoteRequest(
        term=6, candidate=SELF, last_term=4, last_index=8
    )
    assert tracker.leader is None
    assert not tracker.record_vote("metadata-3")
    tail = LogEntry(term=4, index=9, command=None)
    retry = tracker.start_election(SELF, CONFIG, lambda: tail)
    assert (retry.term, retry.last_index, retry.last_term) == (7, 9, 4)
    assert tracker.observe(RequestVoteResponse(term=6, granted=True)) == "stale"
    assert tracker.role == "candidate"
    assert store.load_state() == ElectionState(7, SELF)
    assert tracker.observe(RequestVoteResponse(term=8, granted=False)) == "advanced"
    assert tracker.role == "follower"
    assert store.load_state() == ElectionState(8, None)


def test_leader_cannot_start_another_election(store: RaftPersistence) -> None:
    store.save_state(ElectionState(3, SELF))
    tracker = TermTracker(store)
    tracker.role = "leader"
    tracker.leader = SELF
    with pytest.raises(RuntimeError, match="leader"):
        tracker.start_election(SELF, CONFIG, lambda: None)
    assert tracker.leader == SELF
    assert store.load_state() == ElectionState(3, SELF)


def test_nonmember_cannot_campaign(store: RaftPersistence) -> None:
    with pytest.raises(ValueError, match="voter"):
        TermTracker(store).start_election("metadata-5", CONFIG, lambda: None)
    assert store.load_state() == ElectionState(0, None)


def test_log_failure_cannot_start_an_empty_log_campaign(store: RaftPersistence) -> None:
    tracker = TermTracker(store)
    with pytest.raises(sqlite3.DatabaseError):
        tracker.start_election(SELF, CONFIG, Mock(side_effect=sqlite3.DatabaseError("log")))
    assert tracker.role == "follower"
    assert store.load_state() == ElectionState(0, None)


def test_future_log_term_blocks_election(store: RaftPersistence) -> None:
    with pytest.raises(ValueError, match="term"):
        TermTracker(store).start_election(
            SELF, CONFIG, lambda: LogEntry(term=1, index=1, command=None)
        )
    assert store.load_state() == ElectionState(0, None)


def test_failed_self_vote_stops_campaign(
    store: RaftPersistence, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracker = TermTracker(store)
    tracker.start_election(SELF, CONFIG, lambda: None)
    with monkeypatch.context() as patch:
        patch.setattr(store, "save_state", Mock(side_effect=sqlite3.OperationalError("disk full")))
        with pytest.raises(sqlite3.OperationalError):
            tracker.start_election(SELF, CONFIG, lambda: None)
    assert tracker.role == "follower"
    assert tracker.state == store.load_state() == ElectionState(1, SELF)
    with pytest.raises(RuntimeError, match="unavailable"):
        tracker.start_election(SELF, CONFIG, lambda: None)
