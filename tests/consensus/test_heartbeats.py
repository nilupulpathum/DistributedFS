"""Leader heartbeat rounds with scripted peer replies and real voter state."""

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
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse, LogEntry
from distributedfs.common.models import NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.heartbeats import HeartbeatSender
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=43)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
TAIL = LogEntry(index=4, term=2, command=None)
Round = tuple[ThreadPoolExecutor, RaftPersistence, TermTracker, AppendEntriesRequest, AsyncMock]


@pytest_asyncio.fixture
async def leader(tmp_path: Path) -> AsyncIterator[Round]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(2, None))
            terms = await loop.run_in_executor(worker, TermTracker, store)
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, CONFIG, lambda: TAIL
            )
            promoted = await loop.run_in_executor(
                worker, terms.try_promote, request, ("metadata-2",)
            )
            assert promoted
            expected = AppendEntriesRequest(
                term=request.term,
                leader=NODE,
                prev_index=TAIL.index,
                prev_term=TAIL.term,
                entries=(),
                leader_commit=TAIL.index,
            )
            yield worker, store, terms, expected, AsyncMock(spec=Transport)
        finally:
            await loop.run_in_executor(worker, store.close)


async def test_leader_sends_one_empty_append_to_every_peer(leader: Round) -> None:
    worker, _, terms, request, transport = leader
    grant = AppendEntriesResponse(term=request.term, success=True, match_index=request.prev_index)
    transport.post.side_effect = lambda *args: grant
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == {"metadata-2", "metadata-3"}
    transport.post.assert_has_awaits(
        [
            call(peer, "/internal/raft/append-entries", request, AppendEntriesResponse, TRACE)
            for peer in ("metadata-2", "metadata-3")
        ],
        any_order=True,
    )


async def test_unreachable_peer_contributes_no_ack(leader: Round) -> None:
    worker, _, terms, request, transport = leader

    async def reply(peer: str, *args: object) -> AppendEntriesResponse:
        if peer == "metadata-2":
            return AppendEntriesResponse(
                term=request.term, success=True, match_index=request.prev_index
            )
        raise OperationError(ErrorResponse(code="timeout", detail="offline"))

    transport.post.side_effect = reply
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == {"metadata-2"}
    assert terms.role == "leader"


async def test_same_term_refusal_is_not_an_ack(leader: Round) -> None:
    worker, _, terms, request, transport = leader
    refusal = AppendEntriesResponse(term=request.term, success=False, match_index=0)
    transport.post.side_effect = lambda *args: refusal
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == frozenset()
    assert terms.role == "leader"


async def test_higher_term_reply_ends_leadership(leader: Round) -> None:
    worker, store, terms, request, transport = leader
    loop = asyncio.get_running_loop()

    async def reply(peer: str, *args: object) -> AppendEntriesResponse:
        if peer == "metadata-2":
            return AppendEntriesResponse(
                term=request.term, success=True, match_index=request.prev_index
            )
        return AppendEntriesResponse(term=request.term + 2, success=False, match_index=0)

    transport.post.side_effect = reply
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == frozenset()
    assert terms.role == "follower"
    saved = await loop.run_in_executor(worker, store.load_state)
    assert saved == ElectionState(request.term + 2, None)


async def test_same_term_heartbeat_discards_delayed_acks(leader: Round) -> None:
    worker, _, terms, request, transport = leader
    loop = asyncio.get_running_loop()
    rival = AppendEntriesRequest(
        term=request.term, leader="metadata-3", prev_index=0, prev_term=0, entries=(),
        leader_commit=0,
    )

    async def reply(peer: str, *args: object) -> AppendEntriesResponse:
        await loop.run_in_executor(worker, terms.observe, rival)
        return AppendEntriesResponse(
            term=request.term, success=True, match_index=request.prev_index
        )

    transport.post.side_effect = reply
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == frozenset()
    assert terms.role == "follower"
    assert terms.leader == "metadata-3"


async def test_follower_does_not_send(leader: Round) -> None:
    worker, _, terms, _, transport = leader
    terms.role = "follower"
    terms.leader = None
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    assert await sender.send(lambda: TAIL, TAIL.index, TRACE) == frozenset()
    transport.post.assert_not_awaited()


async def test_empty_log_uses_the_zero_prefix(tmp_path: Path) -> None:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            terms = await loop.run_in_executor(worker, TermTracker, store)
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, CONFIG, lambda: None
            )
            await loop.run_in_executor(worker, terms.try_promote, request, ("metadata-2",))
            transport = AsyncMock(spec=Transport)
            grant = AppendEntriesResponse(term=request.term, success=True, match_index=0)
            transport.post.side_effect = lambda *args: grant
            sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
            await sender.send(lambda: None, 0, TRACE)
            sent = transport.post.await_args_list[0].args[2]
            assert (sent.prev_index, sent.prev_term, sent.leader_commit) == (0, 0, 0)
            assert sent.entries == ()
        finally:
            await loop.run_in_executor(worker, store.close)


async def test_commit_beyond_the_local_log_is_rejected(leader: Round) -> None:
    worker, _, terms, _, transport = leader
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    with pytest.raises(OperationError):
        await sender.send(lambda: TAIL, TAIL.index + 1, TRACE)
    transport.post.assert_not_awaited()


async def test_cancelling_round_releases_every_call(leader: Round) -> None:
    worker, _, terms, _, transport = leader
    started = asyncio.Barrier(3)
    stopped: set[str] = set()

    async def wait_for_peer(peer: str, *args: object) -> AppendEntriesResponse:
        try:
            await started.wait()
            await asyncio.Event().wait()
        finally:
            stopped.add(peer)
        raise AssertionError("unreachable")

    transport.post.side_effect = wait_for_peer
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    async with asyncio.timeout(3):
        task = asyncio.create_task(sender.send(lambda: TAIL, TAIL.index, TRACE))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert stopped == {"metadata-2", "metadata-3"}


async def test_observe_write_failure_is_reported(
    leader: Round, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker, store, terms, request, transport = leader
    monkeypatch.setattr(store, "save_state", Mock(side_effect=sqlite3.OperationalError("full")))
    higher = AppendEntriesResponse(term=request.term + 1, success=False, match_index=0)
    transport.post.side_effect = lambda *args: higher
    sender = HeartbeatSender(NODE, CONFIG, terms, worker, transport)
    with pytest.raises(OperationError) as error:
        await sender.send(lambda: TAIL, TAIL.index, TRACE)
    assert error.value.error.code == "unavailable"
