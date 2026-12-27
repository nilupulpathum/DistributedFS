"""Leader-side Raft replication state for one fixed voter configuration."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Literal, TypeVar
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse, LogEntry
from distributedfs.common.models import NodeConfig, Voter
from distributedfs.common.protocols import Transport

from .log import RaftLog
from .terms import TermTracker

T = TypeVar("T")
Outcome = Literal["done", "retry", "stop"]


class LeaderReplicator:
    """Track next and match indexes per peer for the current leadership.

    The caller owns the worker and the periodic schedule. State is rebuilt
    whenever leadership or the term changes, and every reply is checked against
    the round that produced it.
    """

    def __init__(
        self,
        node: Voter,
        config: NodeConfig,
        terms: TermTracker,
        log: RaftLog,
        worker: ThreadPoolExecutor,
        transport: Transport,
    ) -> None:
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        self._node = node
        self._peers = tuple(peer for peer in config.metadata if peer != node)
        self._timeout = config.rpc_ms / 1000
        self._terms = terms
        self._log = log
        self._worker = worker
        self._transport = transport
        self._term = 0
        self._next: dict[Voter, int] = {}
        self._match: dict[Voter, int] = {}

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

    def _is_current_leader(self, term: int) -> bool:
        return (
            self._terms.role == "leader"
            and self._terms.leader == self._node
            and self._terms.state.current_term == term
        )

    def _ensure_current_term_entry(self) -> None:
        """Establish an entry from this term so earlier entries can commit."""
        term = self._terms.state.current_term
        tail = self._log.last_entry()
        if tail is None or tail.term != term:
            self._log.append(
                (LogEntry(index=self._log.last_index() + 1, term=term, command=None),)
            )

    def _prepare_round(self) -> int | None:
        """Start a leadership's replication state if it was not started explicitly."""
        if self._terms.role != "leader":
            return None
        term = self._terms.state.current_term
        if term != self._term:
            # Conservative fallback: assume peers know nothing and replicate
            # from the beginning. `become_leader` starts optimistically.
            self._next = {peer: 1 for peer in self._peers}
            self._match = {peer: 0 for peer in self._peers}
            self._term = term
            self._ensure_current_term_entry()
        return term

    def _start_leadership(self) -> bool:
        if self._terms.role != "leader":
            return False
        term = self._terms.state.current_term
        if term == self._term:
            # Already started for this leadership; keep peer progress.
            return True
        last = self._log.last_index()
        self._next = {peer: last + 1 for peer in self._peers}
        self._match = {peer: 0 for peer in self._peers}
        self._term = term
        self._ensure_current_term_entry()
        return True

    async def become_leader(self) -> bool:
        """Initialize per-peer indexes after winning an election, before new entries."""
        return await self._on_worker(self._start_leadership)

    def _build(self, peer: Voter, term: int) -> AppendEntriesRequest | None:
        if not self._is_current_leader(term):
            return None
        prev_index = self._next[peer] - 1
        return AppendEntriesRequest(
            term=term,
            leader=self._node,
            prev_index=prev_index,
            prev_term=self._log.term_at(prev_index),
            entries=self._log.suffix(prev_index + 1),
            leader_commit=self._log.commit_index(),
        )

    def _apply(
        self, peer: Voter, request: AppendEntriesRequest, reply: AppendEntriesResponse
    ) -> Outcome:
        status = self._terms.observe(reply)
        if status != "current" or not self._is_current_leader(request.term):
            return "stop"
        if reply.success:
            # A success verifies the prefix; never trust a reply beyond what
            # this request could have covered.
            upper = request.prev_index + len(request.entries)
            matched = min(
                max(reply.match_index, request.prev_index, self._match[peer]),
                upper,
                self._log.last_index(),
            )
            self._match[peer] = matched
            self._next[peer] = matched + 1
            return "done"
        # A refused prefix backs up one entry, but never below a known match.
        if self._next[peer] > self._match[peer] + 1:
            self._next[peer] -= 1
            return "retry"
        return "stop"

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
            # An unreachable peer keeps its current indexes for a later round.
            return peer, None
        return peer, reply

    async def _replicate_peer(self, peer: Voter, term: int, trace_id: UUID) -> None:
        while True:
            request = await self._on_worker(partial(self._build, peer, term))
            if request is None:
                return
            _, reply = await self._ask(peer, request, trace_id)
            if reply is None:
                return
            outcome = await self._on_worker(partial(self._apply, peer, request, reply))
            if outcome != "retry":
                return

    def _advance_commit(self, term: int) -> bool:
        """Commit the highest majority-matched entry only if it is from this term.

        An entry from an earlier term may be on every voter and still not be
        committed directly; committing a current-term entry commits the prefix.
        """
        if not self._is_current_leader(term):
            return False
        matches = sorted((*self._match.values(), self._log.last_index()), reverse=True)
        majority = len(matches) // 2 + 1
        target = matches[majority - 1]
        if target > self._log.commit_index() and self._log.term_at(target) == term:
            self._log.commit(target)
        return True

    async def replicate(self, trace_id: UUID) -> bool:
        """Send one bounded round to every peer and report whether still leader."""
        term = await self._on_worker(self._prepare_round)
        if term is None:
            return False
        results = await asyncio.gather(
            *(self._replicate_peer(peer, term, trace_id) for peer in self._peers),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result
        return await self._on_worker(partial(self._advance_commit, term))
