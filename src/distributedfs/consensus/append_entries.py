"""Receiver side of Raft AppendEntries for a fixed voter configuration."""

import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, AppendEntriesResponse
from distributedfs.common.models import NodeConfig

from .log import RaftLog
from .terms import TermTracker


class AppendEntriesHandler:
    """Run log checks on the same single-thread executor that owns SQLite.

    The caller checks envelope sender identity before dispatch. A failed prefix
    check is a normal refusal; corrupted local state raises instead.
    """

    def __init__(
        self,
        config: NodeConfig,
        terms: TermTracker,
        log: RaftLog,
        worker: ThreadPoolExecutor,
    ) -> None:
        self._config = config
        self._terms = terms
        self._log = log
        self._worker = worker
        self._lock = asyncio.Lock()

    async def append(self, request: AppendEntriesRequest) -> AppendEntriesResponse:
        """Bound both queueing and disk time. A timed-out write may still commit."""
        if request.leader not in self._config.metadata:
            raise OperationError(ErrorResponse(code="invalid", detail="Unknown leader"))

        try:
            async with asyncio.timeout(self._config.rpc_ms / 1000), self._lock:
                loop = asyncio.get_running_loop()
                return await loop.run_in_executor(self._worker, self._decide, request)
        except TimeoutError as exc:
            raise OperationError(ErrorResponse(code="timeout", detail="Append timed out")) from exc
        except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:
            raise OperationError(
                ErrorResponse(code="unavailable", detail="Voter state unavailable")
            ) from exc

    def _decide(self, request: AppendEntriesRequest) -> AppendEntriesResponse:
        # Observe a higher term before the prefix check: a stale leader must
        # learn the current term even when its log does not match.
        status = self._terms.observe(request)
        term = self._terms.state.current_term
        if status == "stale":
            return AppendEntriesResponse(term=term, success=False, match_index=0)

        if request.prev_index > self._log.last_index():
            return AppendEntriesResponse(term=term, success=False, match_index=0)
        if self._log.term_at(request.prev_index) != request.prev_term:
            return AppendEntriesResponse(term=term, success=False, match_index=0)

        for offset, item in enumerate(request.entries, start=1):
            if item.index != request.prev_index + offset:
                raise ValueError("Entries must continue the verified prefix")
            if item.term > request.term:
                raise ValueError("Entry term exceeds the leader term")

        # Raft repairs only a conflicting suffix. Matching entries stay.
        for item in request.entries:
            stored = self._log.entry(item.index)
            if stored is None:
                break
            if stored.term != item.term:
                self._log.truncate_from(item.index)
                break
            if stored != item:
                raise ValueError("Matching index and term hold a different command")

        tail = self._log.last_index()
        self._log.append(tuple(item for item in request.entries if item.index > tail))

        # Never commit entries this request did not verify.
        matched = request.prev_index + len(request.entries)
        target = min(request.leader_commit, matched)
        if target > self._log.commit_index():
            self._log.commit(target)
        return AppendEntriesResponse(term=term, success=True, match_index=matched)
