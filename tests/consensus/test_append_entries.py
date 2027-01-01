"""AppendEntries receiving with prefix matching, repair and commit bounds."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import OperationError
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse, LogEntry
from distributedfs.common.models import CreateFileCommand, NodeConfig
from distributedfs.consensus.append_entries import AppendEntriesHandler
from distributedfs.consensus.log import RaftLog
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker

pytestmark = pytest.mark.asyncio
NODE = "metadata-1"
LEADER = "metadata-2"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
COMMAND = CreateFileCommand(
    request_id=UUID(int=9),
    filename="a.txt",
    size=1,
    sha256=hashlib.sha256(b"a").hexdigest(),
    replicas=("storage-1", "storage-2"),
)
Voter = tuple[ThreadPoolExecutor, RaftPersistence, RaftLog, TermTracker]


@pytest_asyncio.fixture
async def voter(tmp_path: Path) -> AsyncIterator[Voter]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        log = await loop.run_in_executor(worker, RaftLog, tmp_path / "raft.sqlite")
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, log.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(2, None))
            terms = await loop.run_in_executor(worker, TermTracker, store)
            yield worker, store, log, terms
        finally:
            await loop.run_in_executor(worker, store.close)
            await loop.run_in_executor(worker, log.close)


def entry(index: int, term: int, command: CreateFileCommand | None = None) -> LogEntry:
    return LogEntry(index=index, term=term, command=command)


def append_request(
    term: int = 2,
    leader: str = LEADER,
    prev_index: int = 0,
    prev_term: int = 0,
    entries: tuple[LogEntry, ...] = (),
    leader_commit: int = 0,
) -> AppendEntriesRequest:
    return AppendEntriesRequest(
        term=term,
        leader=leader,
        prev_index=prev_index,
        prev_term=prev_term,
        entries=entries,
        leader_commit=leader_commit,
    )


async def on_worker(worker: ThreadPoolExecutor, function: object, *args: object) -> object:
    return await asyncio.get_running_loop().run_in_executor(worker, function, *args)


async def test_heartbeat_matches_the_empty_prefix(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(append_request())
    assert reply == AppendEntriesResponse(term=2, success=True, match_index=0)
    assert terms.role == "follower"
    assert terms.leader == LEADER
    assert await on_worker(worker, log.last_index) == 0


async def test_appends_entries_and_advances_commit(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    entries = (entry(1, 2), entry(2, 2, COMMAND), entry(3, 2))
    reply = await handler.append(append_request(entries=entries, leader_commit=3))
    assert reply == AppendEntriesResponse(term=2, success=True, match_index=3)
    assert await on_worker(worker, log.suffix, 1) == entries
    assert await on_worker(worker, log.commit_index) == 3


async def test_commit_is_bounded_by_the_verified_prefix(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    entries = (entry(1, 2), entry(2, 2))
    reply = await handler.append(append_request(entries=entries, leader_commit=5))
    assert reply.success and reply.match_index == 2
    assert await on_worker(worker, log.commit_index) == 2


async def test_commit_never_moves_backwards(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    entries = (entry(1, 2), entry(2, 2), entry(3, 2))
    await handler.append(append_request(entries=entries, leader_commit=3))
    reply = await handler.append(append_request(prev_index=3, prev_term=2, leader_commit=1))
    assert reply.success and reply.match_index == 3
    assert await on_worker(worker, log.commit_index) == 3


async def test_mismatched_prefix_is_refused_without_editing(voter: Voter) -> None:
    worker, _, log, terms = voter
    await on_worker(worker, log.append, (entry(1, 1),))
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(
        append_request(prev_index=1, prev_term=2, entries=(entry(2, 2),), leader_commit=2)
    )
    assert reply == AppendEntriesResponse(term=2, success=False, match_index=0)
    assert await on_worker(worker, log.last_index) == 1
    assert terms.leader == LEADER


async def test_previous_index_beyond_the_tail_is_refused(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(append_request(prev_index=5, prev_term=1))
    assert reply == AppendEntriesResponse(term=2, success=False, match_index=0)
    assert await on_worker(worker, log.last_index) == 0


async def test_stale_request_cannot_unseat_a_leader(voter: Voter) -> None:
    worker, _, log, terms = voter
    terms.role = "leader"
    terms.leader = NODE
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(append_request(term=1, leader="metadata-3"))
    assert reply == AppendEntriesResponse(term=2, success=False, match_index=0)
    assert terms.role == "leader"
    assert terms.leader == NODE


async def test_higher_term_is_persisted_before_appending(voter: Voter) -> None:
    worker, store, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(
        append_request(term=4, entries=(entry(1, 4),), leader_commit=1)
    )
    assert reply == AppendEntriesResponse(term=4, success=True, match_index=1)
    assert await on_worker(worker, store.load_state) == ElectionState(4, None)
    assert terms.role == "follower"
    assert await on_worker(worker, log.last_entry) == entry(1, 4)


async def test_same_term_heartbeat_steps_a_candidate_down(voter: Voter) -> None:
    worker, _, log, terms = voter
    terms.role = "candidate"
    terms.leader = None
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    reply = await handler.append(append_request(leader="metadata-3"))
    assert reply.success
    assert terms.role == "follower"
    assert terms.leader == "metadata-3"


async def test_duplicate_request_is_idempotent(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    request = append_request(entries=(entry(1, 2), entry(2, 2)), leader_commit=2)
    first = await handler.append(request)
    second = await handler.append(request)
    assert first == second
    assert await on_worker(worker, log.last_index) == 2
    assert await on_worker(worker, log.commit_index) == 2


async def test_conflicting_uncommitted_suffix_is_replaced(voter: Voter) -> None:
    worker, _, log, terms = voter
    await on_worker(worker, log.append, (entry(1, 1), entry(2, 1), entry(3, 1)))
    await on_worker(worker, log.commit, 1)
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    entries = (entry(2, 2), entry(3, 2))
    reply = await handler.append(
        append_request(prev_index=1, prev_term=1, entries=entries, leader_commit=1)
    )
    assert reply == AppendEntriesResponse(term=2, success=True, match_index=3)
    assert await on_worker(worker, log.suffix, 1) == (entry(1, 1), *entries)


async def test_conflict_at_a_committed_index_is_refused(voter: Voter) -> None:
    worker, _, log, terms = voter
    await on_worker(worker, log.append, (entry(1, 1), entry(2, 1)))
    await on_worker(worker, log.commit, 2)
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    with pytest.raises(OperationError) as error:
        await handler.append(
            append_request(term=3, prev_index=1, prev_term=1, entries=(entry(2, 2),), leader_commit=2)
        )
    assert error.value.error.code == "unavailable"
    assert await on_worker(worker, log.entry, 2) == entry(2, 1)


async def test_entries_must_continue_the_prefix(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    with pytest.raises(OperationError):
        await handler.append(append_request(entries=(entry(2, 2),)))
    assert await on_worker(worker, log.last_index) == 0


async def test_entry_term_cannot_exceed_the_leader_term(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    with pytest.raises(OperationError):
        await handler.append(append_request(entries=(entry(1, 3),)))
    assert await on_worker(worker, log.last_index) == 0


async def test_matching_term_with_a_different_command_is_refused(voter: Voter) -> None:
    worker, _, log, terms = voter
    await on_worker(worker, log.append, (entry(1, 1, COMMAND),))
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    with pytest.raises(OperationError):
        await handler.append(append_request(entries=(entry(1, 1),), leader_commit=0))
    assert await on_worker(worker, log.entry, 1) == entry(1, 1, COMMAND)


async def test_unknown_leader_is_invalid(voter: Voter) -> None:
    worker, _, log, terms = voter
    handler = AppendEntriesHandler(CONFIG, terms, log, worker)
    with pytest.raises(OperationError) as error:
        await handler.append(append_request(leader="metadata-5"))
    assert error.value.error.code == "invalid"
