"""Leader-side replication state and majority commitment with scripted replies."""

import asyncio
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry, RequestVoteRequest,
)
from distributedfs.common.models import NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.log import RaftLog
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.replication import LeaderReplicator
from distributedfs.consensus.terms import TermTracker

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=45)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
Leader = tuple[ThreadPoolExecutor, RaftPersistence, RaftLog, TermTracker, AsyncMock]
NOOP = LogEntry(index=4, term=3, command=None)


def entry(index: int, term: int) -> LogEntry:
    return LogEntry(index=index, term=term, command=None)


def ok(term: int, match: int) -> AppendEntriesResponse:
    return AppendEntriesResponse(term=term, success=True, match_index=match)


def refused(term: int) -> AppendEntriesResponse:
    return AppendEntriesResponse(term=term, success=False, match_index=0)


@pytest_asyncio.fixture
async def leader(tmp_path: Path) -> AsyncIterator[Leader]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        log = await loop.run_in_executor(worker, RaftLog, tmp_path / "raft.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, log.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(2, None))
            await loop.run_in_executor(worker, log.append, (entry(1, 1), entry(2, 1), entry(3, 1)))
            terms = await loop.run_in_executor(worker, TermTracker, store)
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, CONFIG, lambda: entry(3, 1)
            )
            promoted = await loop.run_in_executor(
                worker, terms.try_promote, request, ("metadata-2",)
            )
            assert promoted
            yield worker, store, log, terms, AsyncMock(spec=Transport)
        finally:
            await loop.run_in_executor(worker, store.close)
            await loop.run_in_executor(worker, log.close)


async def on_worker(worker: ThreadPoolExecutor, function: object, *args: object) -> object:
    return await asyncio.get_running_loop().run_in_executor(worker, function, *args)


async def make_replicator(leader: Leader) -> LeaderReplicator:
    worker, _, log, terms, transport = leader
    replicator = LeaderReplicator(NODE, CONFIG, terms, log, worker, transport)
    assert await replicator.become_leader()
    return replicator


async def test_first_round_starts_after_the_local_tail(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 4)
    replicator = await make_replicator(leader)
    assert await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert len(sent) == 2
    assert all(
        request == AppendEntriesRequest(
            term=3, leader=NODE, prev_index=3, prev_term=1, entries=(NOOP,), leader_commit=0
        )
        for request in sent
    )


async def test_current_term_entry_is_appended_once(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    replicator = await make_replicator(leader)
    assert await replicator.become_leader()
    assert await on_worker(worker, log.last_entry) == NOOP
    assert await on_worker(worker, log.last_index) == 4


async def test_new_entries_are_sent_from_next_index(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 5)
    replicator = await make_replicator(leader)
    await on_worker(worker, log.append, (entry(5, 3),))
    assert await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert all(request.prev_index == 3 and request.entries == (NOOP, entry(5, 3)) for request in sent)

    transport.post.side_effect = lambda *args: ok(3, 6)
    await on_worker(worker, log.append, (entry(6, 3),))
    await replicator.replicate(TRACE)
    later = [call.args[2] for call in transport.post.await_args_list[2:]]
    assert all(request.prev_index == 5 and request.entries == (entry(6, 3),) for request in later)


async def test_success_never_moves_below_the_verified_prefix(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 2)
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)
    transport.post.reset_mock()
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    # A success verifies prev_index=3 even if the reply reports match_index=2.
    assert all(request.prev_index == 3 for request in sent)


async def test_failed_prefix_backtracks_until_match(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    replies = {"metadata-2": [refused(3), refused(3), ok(3, 1)], "metadata-3": [ok(3, 4)]}
    sent: list[tuple[str, AppendEntriesRequest]] = []

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        sent.append((peer, body))
        return replies[peer].pop(0)

    transport.post.side_effect = reply
    replicator = await make_replicator(leader)
    assert await replicator.replicate(TRACE)
    assert [body.prev_index for peer, body in sent if peer == "metadata-2"] == [3, 2, 1]
    assert [body.prev_index for peer, body in sent if peer == "metadata-3"] == [3]


async def test_backtracking_stops_at_the_matched_boundary(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 3)
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)

    transport.post.reset_mock()
    transport.post.side_effect = lambda *args: refused(3)
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert [request.prev_index for request in sent] == [3, 3]


async def test_higher_term_reply_ends_leadership(leader: Leader) -> None:
    worker, store, log, terms, transport = leader
    transport.post.side_effect = lambda *args: refused(5)
    replicator = await make_replicator(leader)
    assert not await replicator.replicate(TRACE)
    assert terms.role == "follower"
    assert await on_worker(worker, store.load_state) == ElectionState(5, None)


async def test_stale_reply_changes_nothing(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: refused(2)
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)
    transport.post.reset_mock()
    transport.post.side_effect = lambda *args: ok(3, 3)
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert all(request.prev_index == 3 for request in sent)


async def test_unreachable_peer_keeps_state(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    seen: list[tuple[str, int]] = []

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        seen.append((peer, body.prev_index))
        if peer == "metadata-3":
            raise OperationError(ErrorResponse(code="timeout", detail="offline"))
        return ok(3, 4)

    transport.post.side_effect = reply
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)
    await replicator.replicate(TRACE)
    assert [prev for peer, prev in seen if peer == "metadata-3"] == [3, 3]


async def test_new_term_resets_match_and_next(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 4)
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)

    rival = RequestVoteRequest(term=4, candidate="metadata-2", last_index=0, last_term=0)
    await on_worker(worker, terms.observe, rival)
    request = await on_worker(worker, terms.start_election, NODE, CONFIG, lambda: NOOP)
    await on_worker(worker, terms.try_promote, request, ("metadata-2",))
    assert await replicator.become_leader()

    transport.post.reset_mock()
    replies = {
        peer: [refused(request.term), ok(request.term, 3)]
        for peer in ("metadata-2", "metadata-3")
    }

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        return replies[peer].pop(0)

    transport.post.side_effect = reply
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    # A reset match index allows the first refusal to backtrack.
    assert sorted(request.prev_index for request in sent) == [3, 3, 4, 4]


async def test_follower_sends_nothing(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    terms.role = "follower"
    terms.leader = None
    replicator = LeaderReplicator(NODE, CONFIG, terms, log, worker, transport)
    assert not await replicator.replicate(TRACE)
    transport.post.assert_not_awaited()


async def test_round_without_explicit_start_replicates_from_the_beginning(
    leader: Leader,
) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 4)
    await on_worker(worker, log.append, (entry(4, 3),))
    replicator = LeaderReplicator(NODE, CONFIG, terms, log, worker, transport)
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert all(request.prev_index == 0 and len(request.entries) == 4 for request in sent)


async def test_majority_match_commits_and_is_advertised(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 4)
    replicator = await make_replicator(leader)
    assert await replicator.replicate(TRACE)
    assert await on_worker(worker, log.commit_index) == 4

    transport.post.reset_mock()
    await replicator.replicate(TRACE)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert all(request.leader_commit == 4 for request in sent)


async def test_previous_term_majority_is_not_committed(leader: Leader) -> None:
    worker, _, log, terms, transport = leader
    transport.post.side_effect = lambda *args: ok(3, 3)
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)
    # Every voter has index 3, but it belongs to term 1, not the leader's term.
    assert await on_worker(worker, log.commit_index) == 0

    transport.post.side_effect = lambda *args: ok(3, 4)
    await replicator.replicate(TRACE)
    assert await on_worker(worker, log.commit_index) == 4


async def test_one_peer_plus_self_is_a_majority(leader: Leader) -> None:
    worker, _, log, terms, transport = leader

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        if peer == "metadata-3":
            raise OperationError(ErrorResponse(code="timeout", detail="offline"))
        return ok(3, 4)

    transport.post.side_effect = reply
    replicator = await make_replicator(leader)
    await replicator.replicate(TRACE)
    assert await on_worker(worker, log.commit_index) == 4
