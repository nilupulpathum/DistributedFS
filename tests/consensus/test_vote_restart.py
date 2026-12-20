"""Restart scenarios for one voter. The seed table belongs only to this fixture."""

import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, call

import pytest

from distributedfs.common.messages import RequestVoteRequest, RequestVoteResponse
from distributedfs.common.protocols import RaftRPC


# Both candidates have equally fresh, empty logs. Only their identities differ.
FIRST = RequestVoteRequest(term=1, candidate="metadata-2", last_index=0, last_term=0)
RIVAL = RequestVoteRequest(term=1, candidate="metadata-3", last_index=0, last_term=0)


@pytest.fixture
def voted_db(tmp_path: Path) -> Path:
    """Seed metadata-1's recorded vote, then discard the original connection."""
    path = tmp_path / "metadata-1.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE seed_vote (term INTEGER NOT NULL, candidate TEXT NOT NULL)")
        db.execute("INSERT INTO seed_vote VALUES (?, ?)", (FIRST.term, FIRST.candidate))
        db.commit()
    return path


@pytest.mark.parametrize("interrupted", [False, True], ids=["reopen", "uncommitted-update"])
def test_fixture_reopens_committed_vote(voted_db: Path, interrupted: bool) -> None:
    if interrupted:
        with closing(sqlite3.connect(voted_db)) as db:
            db.execute("UPDATE seed_vote SET term = 2, candidate = ?", (RIVAL.candidate,))
            assert db.in_transaction
            # Close without committing the update.

    with closing(sqlite3.connect(voted_db)) as reopened:
        assert reopened.execute("SELECT term, candidate FROM seed_vote").fetchall() == [
            (FIRST.term, FIRST.candidate)
        ]


async def assert_same_term_restart(rpc: RaftRPC) -> None:
    """Run against metadata-1 after it reopens with a durable vote for FIRST."""
    assert await rpc.vote(RIVAL) == RequestVoteResponse(term=FIRST.term, granted=False), (
        "a rival must be refused in the original term"
    )
    assert await rpc.vote(FIRST) == RequestVoteResponse(term=FIRST.term, granted=True), (
        "the original candidate must be able to retry a lost reply"
    )


@pytest.mark.asyncio
async def test_restart_check_probes_rival_then_original_candidate() -> None:
    rpc = AsyncMock(spec=RaftRPC)
    rpc.vote.side_effect = [
        RequestVoteResponse(term=1, granted=False),
        RequestVoteResponse(term=1, granted=True),
    ]
    await assert_same_term_restart(rpc)
    assert rpc.vote.await_args_list == [call(RIVAL), call(FIRST)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("replies", "failure"),
    [
        ([(1, True)], "a rival must be refused"),
        ([(2, False)], "a rival must be refused"),
        ([(1, False), (1, False)], "the original candidate must be able to retry"),
    ],
    ids=["double-vote", "unexpected-term-change", "reject-everyone"],
)
async def test_restart_check_catches_wrong_replies(
    replies: list[tuple[int, bool]], failure: str
) -> None:
    rpc = AsyncMock(spec=RaftRPC)
    rpc.vote.side_effect = [RequestVoteResponse(term=t, granted=v) for t, v in replies]
    with pytest.raises(AssertionError, match=failure):
        await assert_same_term_restart(rpc)
