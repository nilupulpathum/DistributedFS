"""Fresh leader reads gated by the current term and a majority round."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import TypeVar
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import Catalog, NodeConfig, Voter
from distributedfs.metadata.state_machine import MetadataStateMachine

from .heartbeats import HeartbeatSender
from .log import RaftLog
from .replay import replay_committed
from .terms import TermTracker

T = TypeVar("T")


class LeaderReader:
    """Serve a read only after confirming leadership for this request.

    The heartbeat sender must share this node's tracker, worker and transport.
    The runtime owns the overall client timeout around the call.
    """

    def __init__(
        self,
        node: Voter,
        config: NodeConfig,
        terms: TermTracker,
        log: RaftLog,
        machine: MetadataStateMachine,
        worker: ThreadPoolExecutor,
        heartbeats: HeartbeatSender,
    ) -> None:
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        self._node = node
        self._majority = len(config.metadata) // 2 + 1
        self._timeout = config.rpc_ms / 1000
        self._terms = terms
        self._log = log
        self._machine = machine
        self._worker = worker
        self._heartbeats = heartbeats

    @staticmethod
    def _not_leader(detail: str, leader: Voter | None) -> OperationError:
        return OperationError(ErrorResponse(code="not_leader", detail=detail, leader=leader))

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

    def _leadership(self, term: int) -> tuple[bool, Voter | None]:
        still = (
            self._terms.role == "leader"
            and self._terms.leader == self._node
            and self._terms.state.current_term == term
        )
        return still, self._terms.leader

    def _begin(self) -> tuple[int, int]:
        # Only a leader that has committed an entry from its own term may read:
        # that commitment proves this leadership to the majority rule.
        still, hint = self._leadership(self._terms.state.current_term)
        if not still:
            raise self._not_leader("Not the leader", hint)
        term = self._terms.state.current_term
        commit = self._log.commit_index()
        if commit == 0 or self._log.term_at(commit) != term:
            raise self._not_leader("Current-term entry is not committed", self._node)
        return term, commit

    def _finish(self, term: int) -> Catalog:
        still, hint = self._leadership(term)
        if not still:
            raise self._not_leader("Leadership changed during read", hint)
        replay_committed(self._log, self._machine)
        return self._machine.snapshot()

    async def read(self, trace_id: UUID) -> Catalog:
        """Confirm a fresh majority, apply through commit, return the catalog."""
        term, commit = await self._on_worker(self._begin)
        acknowledged = await self._heartbeats.send(self._log.last_entry, commit, trace_id)

        still, hint = await self._on_worker(partial(self._leadership, term))
        if not still:
            raise self._not_leader("Leadership changed during read", hint)
        if len(acknowledged) + 1 < self._majority:
            raise OperationError(
                ErrorResponse(
                    code="no_quorum",
                    detail="Leader confirmation quorum unavailable",
                    leader=self._node,
                )
            )
        return await self._on_worker(partial(self._finish, term))
