"""RequestVote decisions with a real SQLite worker and an injected log tail."""

import asyncio
import sqlite3
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Event

import pytest

from distributedfs.common.errors import OperationError
from distributedfs.common.messages import LogEntry, RequestVoteRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig
from distributedfs.consensus.persistence import ElectionState, RaftPersistence
from distributedfs.consensus.terms import TermTracker
from distributedfs.consensus.voting import VoteHandler

pytestmark = pytest.mark.asyncio
CONFIG = NodeConfig.model_validate_json(
    (Path(__file__).resolve().parents[2] / "config/development.json").read_bytes()
)


def request(candidate: str, term: int = 3, index: int = 0, last_term: int = 0) -> RequestVoteRequest:
    return RequestVoteRequest(
        candidate=candidate, term=term, last_index=index, last_term=last_term
    )


@asynccontextmanager
async def voter(
    path: Path, tail: Callable[[], LogEntry | None] = lambda: None, config: NodeConfig = CONFIG
) -> AsyncIterator[VoteHandler]:
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as worker:
        store = await loop.run_in_executor(worker, RaftPersistence, path)
        try:
            await loop.run_in_executor(worker, store.initialize)
            terms = await loop.run_in_executor(worker, TermTracker, store)
            yield VoteHandler(config, terms, tail, worker)
        finally:
            await loop.run_in_executor(worker, store.close)


def saved(path: Path) -> ElectionState:
    with closing(RaftPersistence(path)) as db:
        return db.load_state()


async def test_grant_is_durable_before_reply_and_retry_survives_restart(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    first = request("metadata-2")
    async with voter(path) as rpc:
        assert await rpc.vote(first) == RequestVoteResponse(term=3, granted=True)
        assert await asyncio.to_thread(saved, path) == ElectionState(3, "metadata-2")
    async with voter(path) as restarted:
        assert not (await restarted.vote(request("metadata-3"))).granted
        assert (await restarted.vote(first)).granted


async def test_concurrent_candidates_get_one_grant(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    candidates = ["metadata-2", "metadata-3"]
    async with voter(path) as rpc:
        replies = await asyncio.gather(*(rpc.vote(request(c)) for c in candidates))
        winners = [c for c, r in zip(candidates, replies, strict=True) if r.granted]
        assert len(winners) == 1
        assert await asyncio.to_thread(saved, path) == ElectionState(3, winners[0])


async def test_higher_term_allows_new_choice_and_old_request_is_denied(tmp_path: Path) -> None:
    async with voter(tmp_path / "voter.sqlite") as rpc:
        first = request("metadata-2")
        assert (await rpc.vote(first)).granted
        assert (await rpc.vote(request("metadata-3", term=5))).granted
        assert await rpc.vote(first) == RequestVoteResponse(term=5, granted=False)


async def test_stale_log_advances_term_without_consuming_vote(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    async with voter(path, lambda: LogEntry(index=4, term=2, command=None)) as rpc:
        stale = request("metadata-2", term=6, index=20, last_term=1)
        assert await rpc.vote(stale) == RequestVoteResponse(term=6, granted=False)
        assert await asyncio.to_thread(saved, path) == ElectionState(6, None)
        fresh = request("metadata-3", term=6, index=4, last_term=2)
        assert (await rpc.vote(fresh)).granted


async def test_nonmember_cannot_advance_term(tmp_path: Path) -> None:
    async with voter(tmp_path / "voter.sqlite") as rpc:
        with pytest.raises(OperationError) as error:
            await rpc.vote(request("metadata-5", term=90))
        assert error.value.error.code == "invalid"
        assert (await rpc.vote(request("metadata-2"))).granted


async def test_fifth_voter_is_eligible_in_demonstration_profile(tmp_path: Path) -> None:
    config = NodeConfig.model_validate_json(
        (Path(__file__).resolve().parents[2] / "config/demonstration.json").read_bytes()
    )
    async with voter(tmp_path / "voter.sqlite", config=config) as rpc:
        assert (await rpc.vote(request("metadata-5"))).granted
        assert not (await rpc.vote(request("metadata-4"))).granted


async def test_retry_checks_current_log_and_preserves_original_vote(tmp_path: Path) -> None:
    path = tmp_path / "voter.sqlite"
    last: LogEntry | None = None
    async with voter(path, lambda: last) as rpc:
        first = request("metadata-2")
        assert (await rpc.vote(first)).granted
        last = LogEntry(term=3, index=1, command=None)
        assert not (await rpc.vote(first)).granted
        assert await asyncio.to_thread(saved, path) == ElectionState(3, "metadata-2")


async def test_log_read_error_cannot_be_treated_as_empty(tmp_path: Path) -> None:
    def broken_tail() -> LogEntry | None:
        raise sqlite3.DatabaseError("unreadable log")

    path = tmp_path / "voter.sqlite"
    async with voter(path, broken_tail) as rpc:
        with pytest.raises(OperationError) as error:
            await rpc.vote(request("metadata-2"))
        assert error.value.error.code == "unavailable"
        assert await asyncio.to_thread(saved, path) == ElectionState(3, None)


async def test_failed_vote_write_blocks_grants_until_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = RaftPersistence.save_state

    def fail_grant(self: RaftPersistence, state: ElectionState) -> None:
        if state.voted_for:
            raise sqlite3.OperationalError("disk full")
        original(self, state)

    path = tmp_path / "voter.sqlite"
    async with voter(path) as rpc:
        with monkeypatch.context() as patch:
            patch.setattr(RaftPersistence, "save_state", fail_grant)
            with pytest.raises(OperationError) as error:
                await rpc.vote(request("metadata-2"))
            assert error.value.error.code == "unavailable"
        with pytest.raises(OperationError) as blocked:
            await rpc.vote(request("metadata-3"))
        assert blocked.value.error.code == "unavailable"
        assert await asyncio.to_thread(saved, path) == ElectionState(3, None)


async def test_timeout_does_not_allow_a_second_grant(tmp_path: Path) -> None:
    release = Event()
    started = Event()

    def slow_tail() -> None:
        started.set()
        if not release.wait(timeout=3):
            raise TimeoutError

    path = tmp_path / "voter.sqlite"
    async with voter(path, slow_tail) as rpc:
        try:
            with pytest.raises(OperationError) as error:
                await rpc.vote(request("metadata-2"))
            assert error.value.error.code == "timeout"
            assert started.is_set()
        finally:
            release.set()
        assert not (await rpc.vote(request("metadata-3"))).granted
        assert (await rpc.vote(request("metadata-2"))).granted
