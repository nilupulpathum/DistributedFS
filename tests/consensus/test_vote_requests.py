"""Candidate-side RPCs with controlled peer replies and real voter persistence."""

import asyncio
import sqlite3
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.common.models import NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker
from distributedfs.consensus.vote_requests import VoteRequester
from distributedfs.consensus.voting import VoteHandler

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=42)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
YES = RequestVoteResponse(term=2, granted=True)
NO = RequestVoteResponse(term=2, granted=False)
Campaign = tuple[ThreadPoolExecutor, RaftPersistence, TermTracker, RequestVoteRequest, AsyncMock]


@pytest_asyncio.fixture
async def campaign(tmp_path: Path) -> AsyncIterator[Campaign]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(1, None))
            terms = await loop.run_in_executor(worker, TermTracker, store)
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, CONFIG, lambda: None
            )
            yield worker, store, terms, request, AsyncMock(spec=Transport)
        finally:
            await loop.run_in_executor(worker, store.close)


@pytest.mark.parametrize("profile", ["development", "demonstration"])
async def test_parallel_calls_exclude_self_and_share_trace(campaign: Campaign, profile: str) -> None:
    worker, _, terms, request, transport = campaign
    config = NodeConfig.model_validate_json((ROOT / f"config/{profile}.json").read_bytes())
    peers = set(config.metadata) - {NODE}
    barrier = asyncio.Barrier(len(peers))

    async def grant(*args: object) -> RequestVoteResponse:
        await barrier.wait()
        return YES

    transport.post.side_effect = grant
    requester = VoteRequester(NODE, config, terms, worker, transport)
    assert await requester.request_votes(request, TRACE) == peers
    assert transport.post.await_count == len(peers)
    transport.post.assert_has_awaits([
        call(peer, "/internal/raft/request-vote", request, RequestVoteResponse, TRACE)
        for peer in peers
    ], any_order=True)
    assert terms.role == "candidate"


@pytest.mark.parametrize("other", [
    NO, RequestVoteResponse(term=1, granted=True),
    OperationError(ErrorResponse(code="unavailable", detail="offline")),
])
async def test_only_matching_grants_return_peer_ids(campaign: Campaign, other: object) -> None:
    worker, _, terms, request, transport = campaign
    transport.post.side_effect = [YES, other]
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert await requester.request_votes(request, TRACE) == {"metadata-2"}
    assert transport.post.await_count == 2


async def test_higher_refusal_invalidates_grants_and_persists_step_down(campaign: Campaign) -> None:
    worker, store, terms, request, transport = campaign
    transport.post.side_effect = [YES, RequestVoteResponse(term=5, granted=False)]
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert not await requester.request_votes(request, TRACE)
    assert terms.role == "follower"
    saved = await asyncio.get_running_loop().run_in_executor(worker, store.load_state)
    assert saved == ElectionState(5, None)


async def test_superseded_round_is_skipped(campaign: Campaign) -> None:
    worker, _, terms, request, transport = campaign
    await asyncio.get_running_loop().run_in_executor(
        worker, terms.start_election, NODE, CONFIG, lambda: None
    )
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert not await requester.request_votes(request, TRACE)
    transport.post.assert_not_awaited()


async def test_same_term_heartbeat_invalidates_delayed_grants(campaign: Campaign) -> None:
    worker, _, terms, request, transport = campaign
    heartbeat = AppendEntriesRequest(
        term=2, leader="metadata-3", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )

    async def delayed(*args: object) -> RequestVoteResponse:
        await asyncio.get_running_loop().run_in_executor(worker, terms.observe, heartbeat)
        return YES

    transport.post.side_effect = delayed
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert not await requester.request_votes(request, TRACE)
    assert terms.leader == "metadata-3"


async def test_timeout_keeps_fast_grant_and_cleans_up_slow_peer(campaign: Campaign) -> None:
    worker, _, terms, request, transport = campaign
    stopped = asyncio.Event()

    async def reply(peer: str, *args: object) -> RequestVoteResponse:
        if peer == "metadata-2":
            return YES
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()
        raise AssertionError("unreachable")

    transport.post.side_effect = reply
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    async with asyncio.timeout(3):
        assert await requester.request_votes(request, TRACE) == {"metadata-2"}
    assert stopped.is_set()


async def test_local_write_error_is_not_a_missing_peer(
    campaign: Campaign, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker, store, terms, request, transport = campaign
    monkeypatch.setattr(store, "save_state", Mock(side_effect=sqlite3.OperationalError("full")))
    transport.post.side_effect = [YES, RequestVoteResponse(term=4, granted=False)]
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    with pytest.raises(OperationError) as error:
        await requester.request_votes(request, TRACE)
    assert error.value.error.code == "unavailable"


async def test_cannot_send_another_candidates_request(campaign: Campaign) -> None:
    worker, _, terms, request, transport = campaign
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    with pytest.raises(OperationError) as error:
        await requester.request_votes(request.model_copy(update={"candidate": "metadata-2"}), TRACE)
    assert error.value.error.code == "invalid"
    transport.post.assert_not_awaited()


async def test_cancelling_round_releases_both_pending_calls(campaign: Campaign) -> None:
    worker, _, terms, request, transport = campaign
    started = asyncio.Barrier(3)
    stopped: set[str] = set()

    async def wait_for_peer(peer: str, *args: object) -> RequestVoteResponse:
        try:
            await started.wait()
            await asyncio.Event().wait()
        finally:
            stopped.add(peer)
        raise AssertionError("unreachable")

    transport.post.side_effect = wait_for_peer
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    async with asyncio.timeout(3):
        task = asyncio.create_task(requester.request_votes(request, TRACE))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert stopped == {"metadata-2", "metadata-3"}


@pytest.mark.parametrize(
    ("replies", "won"),
    [
        ([YES, NO], True),
        ([NO, NO], False),
        ([YES, RequestVoteResponse(term=5, granted=False)], False),
    ],
    ids=["exact-majority", "split-vote", "higher-term"],
)
async def test_election_result(
    campaign: Campaign, replies: list[RequestVoteResponse], won: bool
) -> None:
    worker, _, terms, request, transport = campaign
    transport.post.side_effect = replies
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    assert await requester.run_election(request, TRACE) is won
    assert (terms.role == "leader") is won
    assert terms.leader == (NODE if won else None)


async def test_step_down_between_collection_and_promotion(
    campaign: Campaign, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker, _, terms, request, transport = campaign
    requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
    heartbeat = AppendEntriesRequest(
        term=2, leader="metadata-3", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )

    async def delayed_result(*args: object) -> frozenset[str]:
        await asyncio.get_running_loop().run_in_executor(worker, terms.observe, heartbeat)
        return frozenset({"metadata-2"})

    monkeypatch.setattr(requester, "request_votes", delayed_result)
    assert not await requester.run_election(request, TRACE)
    assert terms.role == "follower"
    assert terms.leader == "metadata-3"


async def test_three_voters_use_durable_decisions_for_promotion(
    campaign: Campaign, tmp_path: Path
) -> None:
    worker, _, terms, request, transport = campaign
    loop = asyncio.get_running_loop()
    stores: dict[str, RaftPersistence] = {}
    peers: dict[str, VoteHandler] = {}
    try:
        for node in CONFIG.metadata[1:]:
            db = await loop.run_in_executor(worker, RaftPersistence, tmp_path / f"{node}.sqlite")
            stores[node] = db
            await loop.run_in_executor(worker, db.initialize)
            if node == "metadata-3":
                # This peer already backed itself in the same term.
                await loop.run_in_executor(worker, db.save_state, ElectionState(request.term, node))
            tracker = await loop.run_in_executor(worker, TermTracker, db)
            peers[node] = VoteHandler(CONFIG, tracker, lambda: None, worker)

        async def deliver(
            peer: str, path: str, body: RequestVoteRequest, *args: object
        ) -> RequestVoteResponse:
            assert path == "/internal/raft/request-vote"
            return await peers[peer].vote(body)

        transport.post.side_effect = deliver
        requester = VoteRequester(NODE, CONFIG, terms, worker, transport)
        assert await requester.run_election(request, TRACE)
        assert terms.role == "leader"
        assert terms.leader == NODE
        for peer, expected in (("metadata-2", NODE), ("metadata-3", "metadata-3")):
            saved = await loop.run_in_executor(worker, stores[peer].load_state)
            assert saved == ElectionState(request.term, expected)
    finally:
        for db in stores.values():
            await loop.run_in_executor(worker, db.close)
