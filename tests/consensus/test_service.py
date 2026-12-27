"""The built consensus service: factory, run loop, protocols and progress."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry, RequestVoteRequest,
    RequestVoteResponse,
)
from distributedfs.common.models import CreateFileCommand, NodeConfig
from distributedfs.common.protocols import Transport
from distributedfs.consensus import build
from distributedfs.consensus.log import RaftLog

pytestmark = pytest.mark.asyncio
NODE = "metadata-1"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
FAST = CONFIG.model_copy(
    update={"heartbeat_ms": 10, "election_min_ms": 50, "election_max_ms": 60}
)


def command(number: int, filename: str = "a.txt") -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=1,
        sha256=hashlib.sha256(b"a").hexdigest(),
        replicas=("storage-1", "storage-2"),
    )


async def deliver(
    peer: str, path: str, body: object, *args: object
) -> RequestVoteResponse | AppendEntriesResponse:
    if path.endswith("request-vote"):
        assert isinstance(body, RequestVoteRequest)
        return RequestVoteResponse(term=body.term, granted=True)
    assert isinstance(body, AppendEntriesRequest)
    return AppendEntriesResponse(
        term=body.term,
        success=True,
        match_index=body.prev_index + len(body.entries),
    )


@pytest_asyncio.fixture
async def service(tmp_path: Path) -> AsyncIterator[tuple[object, object, object, object, AsyncMock]]:
    transport = AsyncMock(spec=Transport)
    transport.post.side_effect = deliver
    built = build(node=NODE, config=FAST, data_dir=tmp_path, transport=transport)
    yield (*built, transport)


async def stop(task: asyncio.Task[None]) -> None:
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def until_leader(progress: object) -> None:
    for _ in range(200):
        if progress() == ("leader", 1, NODE, 1, 1):  # type: ignore[operator]
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"never became leader: {progress()}")  # type: ignore[operator]


async def test_build_returns_protocols_and_initial_progress(service: tuple) -> None:
    _, _, run, progress, _ = service
    assert callable(run) and callable(progress)
    assert progress() == ("follower", 0, None, 0, 0)


async def test_build_rejects_an_unknown_node(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="voter"):
        build(
            node="metadata-5",
            config=CONFIG,
            data_dir=tmp_path,
            transport=AsyncMock(spec=Transport),
        )


async def test_run_elects_and_commits_its_current_term_entry(service: tuple) -> None:
    _, _, run, progress, _ = service
    task = asyncio.create_task(run())
    try:
        await until_leader(progress)
    finally:
        await stop(task)
    assert progress()[0] == "leader"


async def test_submit_and_read_through_the_built_service(service: tuple) -> None:
    _, consensus, run, progress, _ = service
    task = asyncio.create_task(run())
    try:
        await until_leader(progress)
        result = await consensus.submit(command(1))
        assert result.outcome == "created"
        catalog = await consensus.read()
        assert [item.filename for item in catalog.files] == ["a.txt"]
        assert catalog.applied == progress()[4]
    finally:
        await stop(task)


async def test_run_replays_entries_committed_before_startup(tmp_path: Path) -> None:
    item = command(1)
    with closing(RaftLog(tmp_path / "raft.sqlite")) as log:
        log.initialize()
        log.append((LogEntry(index=1, term=1, command=item),))
        log.commit(1)
    transport = AsyncMock(spec=Transport)
    transport.post.side_effect = deliver
    _, _, run, progress, = build(
        node=NODE, config=CONFIG, data_dir=tmp_path, transport=transport
    )
    assert progress() == ("follower", 0, None, 1, 1)
    task = asyncio.create_task(run())
    try:
        await asyncio.sleep(0.05)
    finally:
        await stop(task)
    assert progress()[4] == 1


async def test_vote_and_append_through_rpc_update_progress(service: tuple) -> None:
    rpc, _, run, progress, _ = service
    vote = await rpc.vote(
        RequestVoteRequest(term=1, candidate="metadata-2", last_index=0, last_term=0)
    )
    assert vote.granted and vote.term == 1
    assert progress() == ("follower", 1, None, 0, 0)

    item = command(1)
    reply = await rpc.append(
        AppendEntriesRequest(
            term=1,
            leader="metadata-2",
            prev_index=0,
            prev_term=0,
            entries=(LogEntry(index=1, term=1, command=item),),
            leader_commit=1,
        )
    )
    assert reply.success and reply.match_index == 1
    assert progress() == ("follower", 1, "metadata-2", 1, 0)

    task = asyncio.create_task(run())
    try:
        await asyncio.sleep(0.05)
    finally:
        await stop(task)
    assert progress() == ("follower", 1, "metadata-2", 1, 1)


async def test_cancellation_leaves_progress_readable(service: tuple) -> None:
    _, _, run, progress, _ = service
    task = asyncio.create_task(run())
    await asyncio.sleep(0.02)
    await stop(task)
    role, term, leader, commit, applied = progress()
    assert role == "follower" and term == 0 and leader is None
    assert commit == 0 and applied == 0
