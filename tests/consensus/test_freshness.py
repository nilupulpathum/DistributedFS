"""Raft candidate log comparison, independent of the decision to grant a vote."""

from contextlib import closing
from pathlib import Path

import pytest

from distributedfs.common.messages import LogEntry, RequestVoteRequest
from distributedfs.consensus.freshness import candidate_log_is_up_to_date
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker


LOCAL = LogEntry(term=4, index=8, command=None)


@pytest.mark.parametrize(
    ("local_last", "last_term", "last_index", "expected"),
    [
        pytest.param(None, 0, 0, True, id="both-empty"),
        pytest.param(None, 1, 1, True, id="empty-voter"),
        pytest.param(LOCAL, 0, 0, False, id="empty-candidate"),
        pytest.param(LOCAL, 3, 9, False, id="older-but-longer"),
        pytest.param(LOCAL, 5, 7, True, id="newer-but-shorter"),
        pytest.param(LOCAL, 3, 8, False, id="same-index-older-term"),
        pytest.param(LOCAL, 5, 8, True, id="same-index-newer-term"),
        pytest.param(LOCAL, 4, 7, False, id="same-term-shorter"),
        pytest.param(LOCAL, 4, 8, True, id="identical-tail"),
        pytest.param(LOCAL, 4, 9, True, id="same-term-longer"),
        pytest.param(None, 0, 1, False, id="missing-term"),
        pytest.param(None, 1, 0, False, id="missing-index"),
        pytest.param(None, 8, 1, False, id="future-entry"),
    ],
)
def test_candidate_log_freshness(
    local_last: LogEntry | None, last_term: int, last_index: int, expected: bool
) -> None:
    request = RequestVoteRequest(
        term=7, candidate="metadata-2", last_term=last_term, last_index=last_index
    )
    assert candidate_log_is_up_to_date(request, local_last) is expected


def test_higher_election_term_does_not_make_a_stale_log_fresh(tmp_path: Path) -> None:
    request = RequestVoteRequest(term=9, candidate="metadata-2", last_term=3, last_index=20)
    with closing(RaftPersistence(tmp_path / "voter.sqlite")) as store:
        store.initialize()
        store.save_state(ElectionState(5, "metadata-1"))
        tracker = TermTracker(store)
        assert tracker.observe(request) == "advanced"
        assert not candidate_log_is_up_to_date(request, LOCAL)
        assert tracker.state == store.load_state() == ElectionState(9, None)
