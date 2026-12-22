"""Send one leader's empty AppendEntries round through the shared peer transport."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import TypeVar
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse, LogEntry
from distributedfs.common.models import NodeConfig, Voter
from distributedfs.common.protocols import Transport

from .terms import TermTracker

T = TypeVar("T")


class HeartbeatSender:
    """Use the leader's tracker, log tail and single SQLite worker.

    The caller owns the worker, the periodic schedule and envelope identity.
    The log reader must raise on failure and return None only for a known empty log.
    """

    def __init__(
        self,
        node: Voter,
        config: NodeConfig,
        terms: TermTracker,
        worker: ThreadPoolExecutor,
        transport: Transport,
    ) -> None:
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        self._node = node
        self._peers = tuple(peer for peer in config.metadata if peer != node)
        self._timeout = config.rpc_ms / 1000
        self._terms = terms
        self._worker = worker
        self._transport = transport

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

    def _prepare(
        self, last_entry: Callable[[], LogEntry | None], leader_commit: int
    ) -> AppendEntriesRequest | None:
        # Only the current leader may stamp a round with its term and identity.
        if self._terms.role != "leader" or self._terms.leader != self._node:
            return None
        tail = last_entry()
        if tail is not None and tail.term > self._terms.state.current_term:
            raise ValueError("Local log term exceeds the persisted current term")
        last_index = tail.index if tail is not None else 0
        if not 0 <= leader_commit <= last_index:
            raise ValueError("Commit index must be within the local log")
        return AppendEntriesRequest(
            term=self._terms.state.current_term,
            leader=self._node,
            prev_index=last_index,
            prev_term=tail.term if tail is not None else 0,
            entries=(),
            leader_commit=leader_commit,
        )

    async def _ask(
        self, peer: Voter, request: AppendEntriesRequest, trace_id: UUID
    ) -> tuple[Voter, AppendEntriesResponse | None]:
        try:
            async with asyncio.timeout(self._timeout):
                reply = await self._transport.post(
                    peer,
                    "/internal/raft/append-entries",
                    request,
                    AppendEntriesResponse,
                    trace_id,
                )
        except (OperationError, OSError):
            # An unreachable peer cannot extend this leader's authority.
            return peer, None
        return peer, reply

    async def send(
        self,
        last_entry: Callable[[], LogEntry | None],
        leader_commit: int,
        trace_id: UUID,
    ) -> frozenset[Voter]:
        """Send one empty AppendEntries to every peer and return same-term acknowledgements."""
        request = await self._on_worker(lambda: self._prepare(last_entry, leader_commit))
        if request is None:
            return frozenset()

        acknowledged: set[Voter] = set()
        tasks = [asyncio.create_task(self._ask(peer, request, trace_id)) for peer in self._peers]
        try:
            for completed in asyncio.as_completed(tasks):
                peer, reply = await completed
                if reply is None:
                    continue
                # Even a refusal from a later term must end this leadership.
                status = await self._on_worker(partial(self._terms.observe, reply))
                if status == "current" and reply.term == request.term and reply.success:
                    acknowledged.add(peer)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        # A heartbeat or higher term may have arrived while a reply was queued.
        if await self._on_worker(lambda: self._terms.is_leader(request)):
            return frozenset(acknowledged)
        return frozenset()
