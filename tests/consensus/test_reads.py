"""Fresh leader reads with a current-term gate and majority confirmation."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry,
)
from distributedfs.common.models import Catalog, CreateFileCommand, FileMetadata, NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.heartbeats import HeartbeatSender
from distributedfs.consensus.log import RaftLog
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.reads import LeaderReader
from distributedfs.consensus.terms import TermTracker
from distributedfs.metadata.state_machine import MetadataStateMachine

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=46)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
DEMO = NodeConfig.model_validate_json((ROOT / "config/demonstration.json").read_bytes())
Leader = tuple[
    ThreadPoolExecutor, RaftPersistence, RaftLog, MetadataStateMachine, TermTracker, AsyncMock
]


def command(number: int, filename: str) -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=1,
        sha256=hashlib.sha256(b"a").hexdigest(),
        replicas=("storage-1", "storage-2"),
    )


def entry(index: int, term: int, item: CreateFileCommand | None = None) -> LogEntry:
    return LogEntry(index=index, term=term, command=item)


def file_at(index: int, item: CreateFileCommand) -> FileMetadata:
    return FileMetadata(index=index, **item.model_dump())


FIRST = command(1, "a.txt")
SECOND = command(2, "b.txt")
PRE_ENTRIES = (
    entry(1, 1, FIRST),
    entry(2, 1),
    entry(3, 1, SECOND),
)
CURRENT_ENTRY = entry(4, 3)


@asynccontextmanager
async def open_leader(
    path: Path,
    config: NodeConfig,
    entries: tuple[LogEntry, ...],
    current_entry: LogEntry | None,
    commit_index: int,
    grants: tuple[str, ...] = ("metadata-2",),
) -> AsyncIterator[Leader]:
    path.mkdir(parents=True, exist_ok=True)
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, path / "voter.sqlite")
        log = await loop.run_in_executor(worker, RaftLog, path / "raft.sqlite")
        machine = await loop.run_in_executor(
            worker, MetadataStateMachine, path / "metadata.sqlite"
        )
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, log.initialize)
            await loop.run_in_executor(worker, machine.initialize)
            await loop.run_in_executor(worker, store.save_state, ElectionState(2, None))
            await loop.run_in_executor(worker, log.append, entries)
            terms = await loop.run_in_executor(worker, TermTracker, store)
            tail = entries[-1] if entries else None
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, config, lambda: tail
            )
            promoted = await loop.run_in_executor(worker, terms.try_promote, request, grants)
            assert promoted
            if current_entry is not None:
                await loop.run_in_executor(worker, log.append, (current_entry,))
            if commit_index:
                await loop.run_in_executor(worker, log.commit, commit_index)
            yield worker, store, log, machine, terms, AsyncMock(spec=Transport)
        finally:
            await loop.run_in_executor(worker, store.close)
            await loop.run_in_executor(worker, log.close)
            await loop.run_in_executor(worker, machine.close)


@pytest_asyncio.fixture
async def leader(tmp_path: Path) -> AsyncIterator[Leader]:
    async with open_leader(tmp_path, CONFIG, PRE_ENTRIES, CURRENT_ENTRY, 4) as opened:
        yield opened


async def on_worker(worker: ThreadPoolExecutor, function: object, *args: object) -> object:
    return await asyncio.get_running_loop().run_in_executor(worker, function, *args)


def make_reader(opened: Leader, config: NodeConfig = CONFIG) -> LeaderReader:
    worker, _, _, _, terms, transport = opened
    log = opened[2]
    machine = opened[3]
    heartbeats = HeartbeatSender(NODE, config, terms, worker, transport)
    return LeaderReader(NODE, config, terms, log, machine, worker, heartbeats)


async def acknowledge(
    peer: str, path: str, body: AppendEntriesRequest, *args: object
) -> AppendEntriesResponse:
    return AppendEntriesResponse(
        term=body.term,
        success=True,
        match_index=body.prev_index + len(body.entries),
    )


def accept(body: AppendEntriesRequest) -> AppendEntriesResponse:
    return AppendEntriesResponse(
        term=body.term,
        success=True,
        match_index=body.prev_index + len(body.entries),
    )


async def test_majority_read_returns_the_applied_catalog(leader: Leader) -> None:
    _, _, _, _, _, transport = leader
    transport.post.side_effect = acknowledge
    reader = make_reader(leader)
    catalog = await reader.read(TRACE)
    assert catalog == Catalog(
        applied=4, files=(file_at(1, FIRST), file_at(3, SECOND))
    )
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert len(sent) == 2
    assert all(
        request == AppendEntriesRequest(
            term=3, leader=NODE, prev_index=4, prev_term=3, entries=(), leader_commit=4
        )
        for request in sent
    )


async def test_read_is_not_served_without_a_current_term_commit(tmp_path: Path) -> None:
    async with open_leader(tmp_path / "gate", CONFIG, PRE_ENTRIES, CURRENT_ENTRY, 3) as opened:
        transport = opened[5]
        reader = make_reader(opened)
        with pytest.raises(OperationError) as error:
            await reader.read(TRACE)
        assert error.value.error.code == "not_leader"
        transport.post.assert_not_awaited()


async def test_follower_cannot_read(leader: Leader) -> None:
    _, _, _, _, terms, transport = leader
    terms.role = "follower"
    terms.leader = "metadata-2"
    reader = make_reader(leader)
    with pytest.raises(OperationError) as error:
        await reader.read(TRACE)
    assert error.value.error.code == "not_leader"
    assert error.value.error.leader == "metadata-2"
    transport.post.assert_not_awaited()


async def test_isolated_leader_has_no_quorum(leader: Leader) -> None:
    _, _, _, _, terms, transport = leader

    async def offline(peer: str, *args: object) -> AppendEntriesResponse:
        raise OperationError(ErrorResponse(code="timeout", detail="offline"))

    transport.post.side_effect = offline
    reader = make_reader(leader)
    with pytest.raises(OperationError) as error:
        await reader.read(TRACE)
    assert error.value.error.code == "no_quorum"
    assert terms.role == "leader"


async def test_same_term_refusals_have_no_quorum(leader: Leader) -> None:
    _, _, _, _, _, transport = leader
    transport.post.side_effect = lambda *args: AppendEntriesResponse(
        term=3, success=False, match_index=0
    )
    reader = make_reader(leader)
    with pytest.raises(OperationError) as error:
        await reader.read(TRACE)
    assert error.value.error.code == "no_quorum"


async def test_leader_plus_one_peer_is_a_majority(leader: Leader) -> None:
    _, _, _, _, _, transport = leader

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        if peer == "metadata-3":
            raise OperationError(ErrorResponse(code="timeout", detail="offline"))
        return accept(body)

    transport.post.side_effect = reply
    reader = make_reader(leader)
    assert (await reader.read(TRACE)).applied == 4


async def test_rival_heartbeat_during_the_round_aborts_the_read(leader: Leader) -> None:
    worker, _, _, _, terms, transport = leader
    rival = AppendEntriesRequest(
        term=3, leader="metadata-3", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )

    async def reply(peer: str, path: str, body: AppendEntriesRequest, *args: object) -> AppendEntriesResponse:
        await on_worker(worker, terms.observe, rival)
        return await acknowledge(peer, path, body)

    transport.post.side_effect = reply
    reader = make_reader(leader)
    with pytest.raises(OperationError) as error:
        await reader.read(TRACE)
    assert error.value.error.code == "not_leader"
    assert error.value.error.leader == "metadata-3"
    assert terms.leader == "metadata-3"


async def test_higher_term_during_the_round_aborts_the_read(leader: Leader) -> None:
    worker, store, _, _, terms, transport = leader
    transport.post.side_effect = lambda *args: AppendEntriesResponse(
        term=5, success=False, match_index=0
    )
    reader = make_reader(leader)
    with pytest.raises(OperationError) as error:
        await reader.read(TRACE)
    assert error.value.error.code == "not_leader"
    assert await on_worker(worker, store.load_state) == ElectionState(5, None)


async def test_second_read_uses_a_fresh_round_and_new_commit(leader: Leader) -> None:
    worker, _, log, _, _, transport = leader
    transport.post.side_effect = acknowledge
    reader = make_reader(leader)
    assert (await reader.read(TRACE)).applied == 4

    third = command(3, "c.txt")
    await on_worker(worker, log.append, (entry(5, 3, third),))
    await on_worker(worker, log.commit, 5)
    catalog = await reader.read(TRACE)
    assert catalog.applied == 5
    assert catalog.files[-1] == file_at(5, third)
    assert transport.post.await_count == 4
    sent = [call.args[2] for call in transport.post.await_args_list[2:]]
    assert all(request.prev_index == 5 and request.leader_commit == 5 for request in sent)


async def test_five_voter_read_needs_three_voters(tmp_path: Path) -> None:
    async with open_leader(
        tmp_path / "demo", DEMO, (entry(1, 1),), entry(2, 3), 2,
        grants=("metadata-2", "metadata-3"),
    ) as opened:
        transport = opened[5]
        reader = make_reader(opened, DEMO)

        async def one_of_four(
            peer: str, path: str, body: AppendEntriesRequest, *args: object
        ) -> AppendEntriesResponse:
            if peer != "metadata-2":
                raise OperationError(ErrorResponse(code="timeout", detail="offline"))
            return accept(body)

        transport.post.side_effect = one_of_four
        with pytest.raises(OperationError) as error:
            await reader.read(TRACE)
        assert error.value.error.code == "no_quorum"

        async def two_of_four(peer: str, path: str, body: AppendEntriesRequest, *args: object) -> AppendEntriesResponse:
            if peer not in ("metadata-2", "metadata-3"):
                raise OperationError(ErrorResponse(code="timeout", detail="offline"))
            return await acknowledge(peer, path, body)

        transport.post.side_effect = two_of_four
        assert (await reader.read(TRACE)).applied == 2
