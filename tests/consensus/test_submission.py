"""Leader submission: append, replicate, commit, apply and resolve."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse, LogEntry
from distributedfs.common.models import CreateFileCommand, FileMetadata, NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus.log import RaftLog
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.replication import LeaderReplicator
from distributedfs.consensus.submissions import LeaderSubmitter
from distributedfs.consensus.terms import TermTracker
from distributedfs.metadata.state_machine import MetadataStateMachine

pytestmark = pytest.mark.asyncio
TRACE = UUID(int=47)
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
Opened = tuple[
    ThreadPoolExecutor, RaftPersistence, RaftLog, MetadataStateMachine, TermTracker, AsyncMock
]


def command(number: int, filename: str = "a.txt", content: str = "a") -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=len(content),
        sha256=hashlib.sha256(content.encode()).hexdigest(),
        replicas=("storage-1", "storage-2"),
    )


@pytest_asyncio.fixture
async def leader(tmp_path: Path) -> AsyncIterator[Opened]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, tmp_path / "voter.sqlite")
        log = await loop.run_in_executor(worker, RaftLog, tmp_path / "raft.sqlite")
        machine = await loop.run_in_executor(
            worker, MetadataStateMachine, tmp_path / "metadata.sqlite"
        )
        try:
            await loop.run_in_executor(worker, store.initialize)
            await loop.run_in_executor(worker, log.initialize)
            await loop.run_in_executor(worker, machine.initialize)
            terms = await loop.run_in_executor(worker, TermTracker, store)
            request = await loop.run_in_executor(
                worker, terms.start_election, NODE, CONFIG, lambda: None
            )
            promoted = await loop.run_in_executor(
                worker, terms.try_promote, request, ("metadata-2",)
            )
            assert promoted
            yield worker, store, log, machine, terms, AsyncMock(spec=Transport)
        finally:
            await loop.run_in_executor(worker, store.close)
            await loop.run_in_executor(worker, log.close)
            await loop.run_in_executor(worker, machine.close)


async def on_worker(worker: ThreadPoolExecutor, function: object, *args: object) -> object:
    return await asyncio.get_running_loop().run_in_executor(worker, function, *args)


def make_submitter(opened: Opened) -> tuple[LeaderReplicator, LeaderSubmitter]:
    worker, _, log, machine, terms, transport = opened
    replicator = LeaderReplicator(NODE, CONFIG, terms, log, worker, transport)
    submitter = LeaderSubmitter(NODE, CONFIG, terms, log, machine, worker, replicator)
    return replicator, submitter


async def acknowledge(
    peer: str, path: str, body: AppendEntriesRequest, *args: object
) -> AppendEntriesResponse:
    return AppendEntriesResponse(
        term=body.term,
        success=True,
        match_index=body.prev_index + len(body.entries),
    )


async def offline(peer: str, *args: object) -> AppendEntriesResponse:
    raise OperationError(ErrorResponse(code="timeout", detail="offline"))


def file_at(index: int, item: CreateFileCommand) -> FileMetadata:
    return FileMetadata(index=index, **item.model_dump())


async def test_submit_replicates_commits_and_applies(leader: Opened) -> None:
    worker, _, log, machine, _, transport = leader
    transport.post.side_effect = acknowledge
    _, submitter = make_submitter(leader)
    item = command(1)
    result = await submitter.submit(item, TRACE)
    assert result.outcome == "created"
    assert result.file == file_at(2, item)
    entries = await on_worker(worker, log.suffix, 1)
    assert entries == (
        LogEntry(index=1, term=1, command=None),
        LogEntry(index=2, term=1, command=item),
    )
    snapshot = await on_worker(worker, machine.snapshot)
    assert snapshot.applied == 2
    assert snapshot.files == (file_at(2, item),)
    sent = [call.args[2] for call in transport.post.await_args_list]
    assert all(request.prev_index == 0 and len(request.entries) == 2 for request in sent)


async def test_submit_after_explicit_leadership_start_appends_one_noop(leader: Opened) -> None:
    worker, _, log, _, _, transport = leader
    transport.post.side_effect = acknowledge
    replicator, submitter = make_submitter(leader)
    assert await replicator.become_leader()
    await submitter.submit(command(1), TRACE)
    entries = await on_worker(worker, log.suffix, 1)
    assert [item.command for item in entries].count(None) == 1
    assert len(entries) == 2


async def test_follower_cannot_submit(leader: Opened) -> None:
    worker, _, log, _, terms, transport = leader
    terms.role = "follower"
    terms.leader = "metadata-2"
    _, submitter = make_submitter(leader)
    with pytest.raises(OperationError) as error:
        await submitter.submit(command(1), TRACE)
    assert error.value.error.code == "not_leader"
    assert error.value.error.leader == "metadata-2"
    assert await on_worker(worker, log.last_index) == 0
    transport.post.assert_not_awaited()


async def test_missing_quorum_leaves_the_command_unapplied(leader: Opened) -> None:
    worker, _, log, machine, terms, transport = leader
    transport.post.side_effect = offline
    _, submitter = make_submitter(leader)
    with pytest.raises(OperationError) as error:
        await submitter.submit(command(1), TRACE)
    assert error.value.error.code == "no_quorum"
    assert terms.role == "leader"
    assert await on_worker(worker, log.last_index) == 2
    snapshot = await on_worker(worker, machine.snapshot)
    assert snapshot.applied == 0 and snapshot.files == ()


async def test_retry_after_quorum_returns_the_original_result(leader: Opened) -> None:
    worker, _, log, machine, _, transport = leader
    _, submitter = make_submitter(leader)
    item = command(1)
    transport.post.side_effect = offline
    with pytest.raises(OperationError):
        await submitter.submit(item, TRACE)

    transport.post.side_effect = acknowledge
    result = await submitter.submit(item, TRACE)
    assert result.outcome == "created"
    assert result.file == file_at(2, item)
    snapshot = await on_worker(worker, machine.snapshot)
    assert snapshot.applied == 3
    assert snapshot.files == (file_at(2, item),)


async def test_same_name_second_command_conflicts(leader: Opened) -> None:
    worker, _, _, machine, _, transport = leader
    transport.post.side_effect = acknowledge
    _, submitter = make_submitter(leader)
    first = await submitter.submit(command(1, "a.txt", "first"), TRACE)
    assert first.outcome == "created"
    second = await submitter.submit(command(2, "a.txt", "second"), TRACE)
    assert second.outcome == "name_conflict" and second.file is None
    snapshot = await on_worker(worker, machine.snapshot)
    assert [item.filename for item in snapshot.files] == ["a.txt"]


async def test_reused_id_returns_id_reused(leader: Opened) -> None:
    _, _, _, _, _, transport = leader
    transport.post.side_effect = acknowledge
    _, submitter = make_submitter(leader)
    await submitter.submit(command(1, "a.txt"), TRACE)
    result = await submitter.submit(command(1, "b.txt"), TRACE)
    assert result.outcome == "id_reused" and result.file is None


async def test_rival_heartbeat_during_replication_aborts(leader: Opened) -> None:
    worker, _, log, machine, terms, transport = leader
    rival = AppendEntriesRequest(
        term=1, leader="metadata-3", prev_index=0, prev_term=0, entries=(), leader_commit=0
    )

    async def reply(
        peer: str, path: str, body: AppendEntriesRequest, *args: object
    ) -> AppendEntriesResponse:
        await on_worker(worker, terms.observe, rival)
        return await acknowledge(peer, path, body)

    transport.post.side_effect = reply
    _, submitter = make_submitter(leader)
    with pytest.raises(OperationError) as error:
        await submitter.submit(command(1), TRACE)
    assert error.value.error.code == "not_leader"
    assert error.value.error.leader == "metadata-3"
    assert await on_worker(worker, log.last_index) == 2
    snapshot = await on_worker(worker, machine.snapshot)
    assert snapshot.applied == 0


async def test_higher_term_during_replication_aborts(leader: Opened) -> None:
    worker, store, _, _, terms, transport = leader
    transport.post.side_effect = lambda *args: AppendEntriesResponse(
        term=5, success=False, match_index=0
    )
    _, submitter = make_submitter(leader)
    with pytest.raises(OperationError) as error:
        await submitter.submit(command(1), TRACE)
    assert error.value.error.code == "not_leader"
    assert await on_worker(worker, store.load_state) == ElectionState(5, None)


async def test_concurrent_submits_get_distinct_indexes(leader: Opened) -> None:
    worker, _, _, machine, _, transport = leader
    transport.post.side_effect = acknowledge
    _, submitter = make_submitter(leader)
    first, second = await asyncio.gather(
        submitter.submit(command(1, "a.txt"), TRACE),
        submitter.submit(command(2, "b.txt"), TRACE),
    )
    assert first.file is not None and second.file is not None
    assert {first.file.index, second.file.index} == {2, 3}
    snapshot = await on_worker(worker, machine.snapshot)
    assert snapshot.applied == 3
    assert [item.filename for item in snapshot.files] == ["a.txt", "b.txt"]
