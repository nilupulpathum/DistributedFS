"""A failed election round re-arms exactly one fresh randomized deadline."""

import asyncio
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.messages import RequestVoteRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.election_timer import ElectionTimer
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker
from distributedfs.consensus.vote_requests import VoteRequester

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=44)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
MIN = CONFIG.election_min_ms
MAX = CONFIG.election_max_ms
Clocked = tuple[ThreadPoolExecutor, RaftPersistence, TermTracker, Mock, Mock]


@pytest_asyncio.fixture
async def clocked(tmp_path: Path) -> AsyncIterator[Clocked]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(2, None))
            clock = Mock(return_value=0)
            draw = Mock(side_effect=[MIN, MIN, MAX, MIN])
            timer = ElectionTimer(CONFIG, clock, draw)
            terms = await loop.run_in_executor(worker, TermTracker, store, timer)
            yield worker, store, terms, clock, draw
        finally:
            await loop.run_in_executor(worker, store.close)


async def poll(clocked: Clocked) -> RequestVoteRequest | None:
    worker, _, terms, clock, _ = clocked
    return await asyncio.get_running_loop().run_in_executor(
        worker, terms.poll_election, NODE, lambda: None
    )


async def test_split_vote_waits_for_a_fresh_deadline(clocked: Clocked) -> None:
    worker, _, terms, clock, draw = clocked
    transport = AsyncMock(spec=Transport)
    transport.post.side_effect = lambda *args: RequestVoteResponse(term=3, granted=False)
    clock.return_value = MIN * 1_000_000
    request = await poll(clocked)
    assert request is not None and request.term == 3

    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert not await requester.run_election(request, TRACE)
    assert terms.role == "candidate"
    assert draw.call_count == 3

    clock.return_value += MAX * 1_000_000 - 1
    assert await poll(clocked) is None
    clock.return_value += 1
    retry = await poll(clocked)
    assert retry is not None and retry.term == 4


async def test_superseded_round_does_not_rearm(clocked: Clocked) -> None:
    worker, store, terms, clock, draw = clocked
    loop = asyncio.get_running_loop()
    transport = AsyncMock(spec=Transport)
    transport.post.side_effect = lambda *args: RequestVoteResponse(term=4, granted=False)
    clock.return_value = MIN * 1_000_000
    request = await poll(clocked)
    assert request is not None

    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert not await requester.run_election(request, TRACE)
    assert terms.role == "follower"
    assert draw.call_count == 2
    assert await loop.run_in_executor(worker, store.load_state) == ElectionState(4, None)


async def test_winner_does_not_rearm(clocked: Clocked) -> None:
    worker, _, terms, clock, draw = clocked
    transport = AsyncMock(spec=Transport)
    transport.post.side_effect = [
        RequestVoteResponse(term=3, granted=True),
        RequestVoteResponse(term=3, granted=False),
    ]
    clock.return_value = MIN * 1_000_000
    request = await poll(clocked)
    assert request is not None

    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert await requester.run_election(request, TRACE)
    assert terms.role == "leader"
    assert draw.call_count == 2
    clock.return_value += 10 * MAX * 1_000_000
    assert await poll(clocked) is None
