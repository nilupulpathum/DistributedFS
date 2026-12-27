"""The Member 2 service: RaftRPC, Consensus, run loop and progress."""

import asyncio
import sqlite3
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import TypeVar
from uuid import UUID, uuid4

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest, AppendEntriesResponse, RequestVoteRequest, RequestVoteResponse,
)
from distributedfs.common.models import (
    ApplyResult, Catalog, CreateFileCommand, NodeConfig, Voter,
)
from distributedfs.common.protocols import Transport
from distributedfs.metadata.state_machine import MetadataStateMachine

from .append_entries import AppendEntriesHandler
from .election_timer import ElectionTimer
from .heartbeats import HeartbeatSender
from .log import RaftLog
from .persistence import RaftPersistence
from .reads import LeaderReader
from .replication import LeaderReplicator
from .replay import replay_committed
from .submissions import LeaderSubmitter
from .terms import Role, TermTracker
from .vote_requests import VoteRequester
from .voting import VoteHandler

Progress = tuple[Role, int, Voter | None, int, int]
T = TypeVar("T")


def _trace_id() -> UUID:
    # M3 owns the shared trace context; fall back until its helper exists.
    try:
        from distributedfs.networking import current_trace
    except ImportError:
        return uuid4()
    return current_trace()


class ConsensusService:
    """Own every Member 2 component on one serialized SQLite worker."""

    def __init__(self, node: Voter, config: NodeConfig, data_dir: Path, transport: Transport) -> None:
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        self._node = node
        self._config = config
        self._data_dir = data_dir
        self._transport = transport
        self._timeout = config.rpc_ms / 1000
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="raft-voter")
        self._store: RaftPersistence
        self._terms: TermTracker
        self._log: RaftLog
        self._machine: MetadataStateMachine
        self._vote_handler: VoteHandler
        self._append_handler: AppendEntriesHandler
        self._vote_requester: VoteRequester
        self._replicator: LeaderReplicator
        self._reader: LeaderReader
        self._submitter: LeaderSubmitter
        # The factory is synchronous: build the stores on their worker thread.
        self._progress = self._worker.submit(self._construct).result()

    def _construct(self) -> Progress:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._store = RaftPersistence(self._data_dir / "voter.sqlite")
        self._store.initialize()
        store = self._store
        self._log = RaftLog(self._data_dir / "raft.sqlite")
        self._log.initialize()
        self._machine = MetadataStateMachine(self._data_dir / "metadata.sqlite")
        self._machine.initialize()
        self._terms = TermTracker(store, ElectionTimer(self._config))
        self._vote_handler = VoteHandler(
            self._config, self._terms, self._log.last_entry, self._worker
        )
        self._append_handler = AppendEntriesHandler(
            self._config, self._terms, self._log, self._worker
        )
        self._vote_requester = VoteRequester(
            self._node, self._config, self._terms, self._worker, self._transport
        )
        heartbeats = HeartbeatSender(
            self._node, self._config, self._terms, self._worker, self._transport
        )
        self._replicator = LeaderReplicator(
            self._node, self._config, self._terms, self._log, self._worker, self._transport
        )
        self._reader = LeaderReader(
            self._node,
            self._config,
            self._terms,
            self._log,
            self._machine,
            self._worker,
            heartbeats,
        )
        self._submitter = LeaderSubmitter(
            self._node,
            self._config,
            self._terms,
            self._log,
            self._machine,
            self._worker,
            self._replicator,
        )
        replay_committed(self._log, self._machine)
        return self._snapshot()

    def _snapshot(self) -> Progress:
        return (
            self._terms.role,
            self._terms.state.current_term,
            self._terms.leader,
            self._log.commit_index(),
            self._machine.applied_index(),
        )

    async def _refresh(self) -> None:
        try:
            self._progress = await asyncio.get_running_loop().run_in_executor(
                self._worker, self._snapshot
            )
        except (RuntimeError, sqlite3.Error, OSError, ValueError):
            # Worker stopped or a transient read failed: keep the last snapshot.
            pass

    async def _on_worker(self, operation: Callable[[], T]) -> T:
        try:
            async with asyncio.timeout(self._timeout):
                return await asyncio.get_running_loop().run_in_executor(self._worker, operation)
        except TimeoutError as exc:
            raise OperationError(ErrorResponse(code="timeout", detail="Voter busy")) from exc
        except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:
            raise OperationError(
                ErrorResponse(code="unavailable", detail="Voter state unavailable")
            ) from exc

    async def vote(self, request: RequestVoteRequest) -> RequestVoteResponse:
        reply = await self._vote_handler.vote(request)
        await self._refresh()
        return reply

    async def append(self, request: AppendEntriesRequest) -> AppendEntriesResponse:
        reply = await self._append_handler.append(request)
        await self._refresh()
        return reply

    async def submit(self, command: CreateFileCommand) -> ApplyResult:
        result = await self._submitter.submit(command, _trace_id())
        await self._refresh()
        return result

    async def read(self) -> Catalog:
        catalog = await self._reader.read(_trace_id())
        await self._refresh()
        return catalog

    def progress(self) -> Progress:
        """Return the last refreshed snapshot without touching the worker."""
        return self._progress

    async def _cycle(self) -> None:
        request = await self._on_worker(
            partial(self._terms.poll_election, self._node, self._log.last_entry)
        )
        if request is not None:
            if await self._vote_requester.run_election(request, uuid4()):
                await self._replicator.become_leader()
        leading = await self._on_worker(
            lambda: self._terms.role == "leader" and self._terms.leader == self._node
        )
        if leading:
            await self._replicator.become_leader()
            await self._replicator.replicate(uuid4())
        await self._on_worker(partial(replay_committed, self._log, self._machine))
        await self._refresh()

    def _close_stores(self) -> None:
        self._store.close()
        self._log.close()
        self._machine.close()

    async def run(self) -> None:
        """Drive elections, replication and replay until cancelled."""
        try:
            while True:
                try:
                    await self._cycle()
                except OperationError:
                    # Transient voter or peer failure: retry next cycle.
                    pass
                await asyncio.sleep(self._config.heartbeat_ms / 1000)
        finally:
            try:
                self._worker.submit(self._close_stores).result()
            except (RuntimeError, OSError, sqlite3.Error):
                pass
            self._worker.shutdown(wait=False)


def build(
    node: Voter,
    config: NodeConfig,
    data_dir: Path,
    transport: Transport,
) -> tuple[ConsensusService, ConsensusService, Callable[[], Awaitable[None]], Callable[[], Progress]]:
    """Build the service for M3 with keyword arguments as in INTERFACES.md."""
    service = ConsensusService(node, config, data_dir, transport)
    return service, service, service.run, service.progress
