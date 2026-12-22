"""Election deadlines with scripted milliseconds and real local election state."""

from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from distributedfs.common.messages import AppendEntriesRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig
from distributedfs.consensus.election_timer import ElectionTimer
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker

CONFIG = NodeConfig.model_validate_json(
    (Path(__file__).resolve().parents[2] / "config/development.json").read_bytes()
)
MIN = CONFIG.election_min_ms
MAX = CONFIG.election_max_ms


@pytest.fixture
def store(tmp_path: Path) -> Iterator[RaftPersistence]:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as db:
        db.initialize()
        db.save_state(ElectionState(2, None))
        yield db


def heartbeat(term: int) -> AppendEntriesRequest:
    return AppendEntriesRequest(
        term=term, leader="metadata-2", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )


def test_deadline_boundary_and_candidate_retry(store: RaftPersistence) -> None:
    clock = Mock(return_value=0)
    draw = Mock(side_effect=[MIN, MAX, MIN])
    tracker = TermTracker(store, ElectionTimer(CONFIG, clock, draw))
    tail = Mock(return_value=None)
    clock.return_value = MIN * 1_000_000 - 1
    assert tracker.poll_election("metadata-1", tail) is None
    tail.assert_not_called()
    clock.return_value += 1
    first = tracker.poll_election("metadata-1", tail)
    assert first is not None and first.term == 3
    assert tracker.poll_election("metadata-1", tail) is None
    clock.return_value += MAX * 1_000_000 - 1
    assert tracker.poll_election("metadata-1", tail) is None
    clock.return_value += 1
    retry = tracker.poll_election("metadata-1", tail)
    assert retry is not None and retry.term == 4
    assert store.load_state() == ElectionState(4, "metadata-1")
    assert draw.call_args_list == [call(MIN, MAX)] * 3


@pytest.mark.parametrize("term", [2, 5])
def test_heartbeat_supersedes_old_deadline(store: RaftPersistence, term: int) -> None:
    clock = Mock(return_value=0)
    tracker = TermTracker(store, ElectionTimer(CONFIG, clock, Mock(return_value=MIN)))
    tracker.role = "candidate"
    clock.return_value = (MIN - 1) * 1_000_000
    tracker.observe(heartbeat(term))
    clock.return_value += 1_000_000
    assert tracker.poll_election("metadata-1", lambda: None) is None
    assert tracker.role == "follower"
    clock.return_value += (MIN - 1) * 1_000_000
    assert tracker.poll_election("metadata-1", lambda: None) is not None


def test_only_granted_votes_and_current_leader_traffic_reset_timer(store: RaftPersistence) -> None:
    clock = Mock(return_value=0)
    draw = Mock(return_value=MIN)
    tracker = TermTracker(store, ElectionTimer(CONFIG, clock, draw))
    clock.return_value = MIN * 1_000_000
    assert tracker.record_vote("metadata-2")
    assert tracker.poll_election("metadata-1", lambda: None) is None
    clock.return_value += MIN * 1_000_000
    assert not tracker.record_vote("metadata-3")
    tracker.observe(heartbeat(1))
    tracker.observe(RequestVoteResponse(term=2, granted=False))
    assert draw.call_count == 2
    assert tracker.poll_election("metadata-1", lambda: None) is not None


def test_leader_ignores_deadline_then_gets_full_interval_on_step_down(store: RaftPersistence) -> None:
    clock = Mock(return_value=0)
    tracker = TermTracker(store, ElectionTimer(CONFIG, clock, Mock(return_value=MIN)))
    tracker.role = "leader"
    clock.return_value = 10 * MAX * 1_000_000
    assert tracker.poll_election("metadata-1", lambda: None) is None
    tracker.observe(RequestVoteResponse(term=3, granted=False))
    assert tracker.poll_election("metadata-1", lambda: None) is None
    assert store.load_state() == ElectionState(3, None)


def test_invalid_timeout_range_is_rejected() -> None:
    with pytest.raises(ValueError, match="timeout"):
        ElectionTimer(CONFIG.model_copy(update={"election_max_ms": MIN}))
