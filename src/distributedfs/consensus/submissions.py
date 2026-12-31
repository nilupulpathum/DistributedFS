"""The leader's write path: append, replicate, commit, apply, resolve."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import TypeVar
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import LogEntry
from distributedfs.common.models import ApplyResult, CreateFileCommand, NodeConfig, Voter
from distributedfs.metadata.state_machine import MetadataStateMachine

from .log import RaftLog
from .replication import LeaderReplicator
from .replay import replay_committed
from .terms import TermTracker

T = TypeVar("T")


class LeaderSubmitter:
    """Resolve one command only after ordered application of its entry.

    Submissions are serialized on this node's lock. The replicator steps are
    bounded by the RPC timeout; the runtime owns the overall client timeout,
    after which a retry with the same ID returns the ledger's first outcome.
    """

    def __init__(
        self,
        node: Voter,
        config: NodeConfig,
        terms: TermTracker,
        log: RaftLog,
        machine: MetadataStateMachine,
        worker: ThreadPoolExecutor,
        replicator: LeaderReplicator,
    ) -> None:
        if node not in config.metadata:
            raise ValueError("Local node must be a configured voter")
        self._node = node
        self._timeout = config.rpc_ms / 1000
        self._terms = terms
        self._log = log
        self._machine = machine
        self._worker = worker
        self._replicator = replicator
        self._lock = asyncio.Lock()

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

    def _append(self, command: CreateFileCommand) -> tuple[int, int]:
        if self._terms.role != "leader" or self._terms.leader != self._node:
            raise self._not_leader("Not the leader", self._terms.leader)
        term = self._terms.state.current_term
        index = self._log.last_index() + 1
        self._log.append((LogEntry(index=index, term=term, command=command),))
        return term, index

    def _finish(
        self, term: int, index: int, command: CreateFileCommand
    ) -> ApplyResult:
        if not (
            self._terms.role == "leader"
            and self._terms.leader == self._node
            and self._terms.state.current_term == term
        ):
            raise self._not_leader("Leadership changed during submission", self._terms.leader)
        if self._log.commit_index() < index:
            raise OperationError(
                ErrorResponse(
                    code="no_quorum",
                    detail="Command not yet committed",
                    leader=self._node,
                )
            )
        replay_committed(self._log, self._machine)
        result = self._machine.result_for(command)
        if result is None:
            raise OperationError(
                ErrorResponse(code="unavailable", detail="Committed command has no result")
            )
        return result

    async def submit(self, command: CreateFileCommand, trace_id: UUID) -> ApplyResult:
        """Append one entry and resolve it only after committed application."""
        async with self._lock:
            await self._replicator.become_leader()
            term, index = await self._on_worker(partial(self._append, command))
            if not await self._replicator.replicate(trace_id):
                hint = await self._on_worker(lambda: self._terms.leader)
                raise self._not_leader("Leadership changed during replication", hint)
            return await self._on_worker(partial(self._finish, term, index, command))
