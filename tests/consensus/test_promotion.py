"""Verify Raft majority thresholds against the original election membership."""

from contextlib import closing
from pathlib import Path

import pytest

from distributedfs.common.messages import RequestVoteResponse
from distributedfs.common.models import NodeConfig
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker

ROOT = Path(__file__).resolve().parents[2]
DEV = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
DEMO = NodeConfig.model_validate_json((ROOT / "config/demonstration.json").read_bytes())
A, B, C, D, E = DEMO.metadata


@pytest.mark.parametrize(
    ("config", "grants", "won"),
    [
        (DEV, [], False),
        (DEV, [A, A, D, E], False),
        (DEV, [B], True),
        (DEMO, [B, B, B, A], False),
        (DEMO, [B, C], True),
        (DEMO, [B, C, D, E], True),
    ],
)
def test_distinct_configured_majority(
    tmp_path: Path, config: NodeConfig, grants: list[str], won: bool
) -> None:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as store:
        store.initialize()
        terms = TermTracker(store)
        request = terms.start_election(A, config, lambda: None)
        assert terms.try_promote(request, grants) is won
        assert terms.role == ("leader" if won else "candidate")
        assert terms.leader == (A if won else None)
        assert store.load_state() == ElectionState(1, A)
        if won:
            assert not terms.try_promote(request, grants)
            assert terms.role == "leader"
            terms.observe(RequestVoteResponse(term=2, granted=False))
            assert terms.role == "follower"
            assert terms.leader is None


def test_previous_round_cannot_promote_new_candidate(tmp_path: Path) -> None:
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as store:
        store.initialize()
        terms = TermTracker(store)
        previous = terms.start_election(A, DEV, lambda: None)
        current = terms.start_election(A, DEV, lambda: None)
        assert not terms.try_promote(previous, [B, C])
        assert not terms.try_promote(current.model_copy(update={"candidate": B}), [A, C])
        assert terms.role == "candidate"
        assert terms.try_promote(current, [C])


def test_restart_drops_leadership_and_rejects_old_grants(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        terms = TermTracker(store)
        request = terms.start_election(A, DEV, lambda: None)
        assert terms.try_promote(request, [B])
    with closing(RaftPersistence(path)) as store:
        store.initialize()
        restored = TermTracker(store)
        assert not restored.try_promote(request, [B, C])
        assert restored.role == "follower"
        assert restored.leader is None
        assert restored.state == ElectionState(1, A)
