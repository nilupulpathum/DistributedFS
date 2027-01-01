"""Send one candidate's RequestVote round through the shared peer transport."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import RequestVoteRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig, Voter
from distributedfs.common.protocols import Transport

from .terms import TermTracker


class VoteRequester:
    """Use the same tracker and single SQLite worker as the receiving voter."""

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

    async def _ask(
        self, peer: Voter, request: RequestVoteRequest, trace_id: UUID
    ) -> tuple[Voter, RequestVoteResponse | None]:
        try:
            async with asyncio.timeout(self._timeout):
                reply = await self._transport.post(
                    peer, "/internal/raft/request-vote", request, RequestVoteResponse, trace_id
                )
        except (OperationError, OSError):
            # A peer timeout or transport failure contributes no vote.
            return peer, None
        return peer, reply

    async def _on_worker(self, operation: Callable[[], bool]) -> bool:
        try:
            async with asyncio.timeout(self._timeout):
                return await asyncio.get_running_loop().run_in_executor(self._worker, operation)
        except TimeoutError as exc:
            raise OperationError(ErrorResponse(code="timeout", detail="Voter busy")) from exc
        except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:
            raise OperationError(
                ErrorResponse(code="unavailable", detail="Voter state unavailable")
            ) from exc

    async def _active(
        self, request: RequestVoteRequest, reply: RequestVoteResponse | None = None
    ) -> bool:
        def check() -> bool:
            if reply is not None:
                self._terms.observe(reply)
            return self._terms.is_campaigning(request)

        return await self._on_worker(check)

    async def run_election(self, request: RequestVoteRequest, trace_id: UUID) -> bool:
        """Collect one started round and report whether it promoted this candidate."""
        grants = await self.request_votes(request, trace_id)
        # A higher term or a heartbeat may have arrived since collection finished.
        if await self._on_worker(lambda: self._terms.try_promote(request, grants)):
            return True
        # Retry only this still-current round, after a fresh randomized timeout.
        await self._on_worker(lambda: self._terms.retry_campaign(request))
        return False

    async def request_votes(
        self, request: RequestVoteRequest, trace_id: UUID
    ) -> frozenset[Voter]:
        """Return distinct remote grants for this term. Recheck before promotion."""
        if request.candidate != self._node:
            raise OperationError(ErrorResponse(code="invalid", detail="Candidate must be local"))
        if not await self._active(request):
            return frozenset()

        grants: set[Voter] = set()
        tasks = [asyncio.create_task(self._ask(peer, request, trace_id)) for peer in self._peers]
        try:
            for completed in asyncio.as_completed(tasks):
                peer, reply = await completed
                if reply is None:
                    continue
                # Even a denial from a later term must be observed immediately.
                if reply.term > request.term:
                    await self._active(request, reply)
                elif reply.term == request.term and reply.granted:
                    grants.add(peer)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        return frozenset(grants) if await self._active(request) else frozenset()
