"""Receiver side of Raft RequestVote for a fixed voter configuration."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import LogEntry, RequestVoteRequest, RequestVoteResponse
from distributedfs.common.models import NodeConfig

from .freshness import candidate_log_is_up_to_date
from .terms import TermTracker


class VoteHandler:
    """Run decisions on the same single-thread executor that owns the SQLite store.

    The caller owns the worker and checks envelope sender identity before dispatch.
    The log reader must raise on failure and return None only for a known empty log.
    """

    def __init__(
        self,
        config: NodeConfig,
        terms: TermTracker,
        last_entry: Callable[[], LogEntry | None],
        worker: ThreadPoolExecutor,
    ) -> None:
        self._config = config
        self._terms = terms
        self._last_entry = last_entry
        self._worker = worker
        self._lock = asyncio.Lock()

    async def vote(self, request: RequestVoteRequest) -> RequestVoteResponse:
        """Bound both queueing and disk time. A timed-out write may still commit."""
        if request.candidate not in self._config.metadata:
            raise OperationError(ErrorResponse(code="invalid", detail="Unknown voter"))

        try:
            async with asyncio.timeout(self._config.rpc_ms / 1000), self._lock:
                loop = asyncio.get_running_loop()
                return await loop.run_in_executor(self._worker, self._decide, request)
        except TimeoutError as exc:
            raise OperationError(ErrorResponse(code="timeout", detail="Vote timed out")) from exc
        except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:
            raise OperationError(
                ErrorResponse(code="unavailable", detail="Voter state unavailable")
            ) from exc

    def _decide(self, request: RequestVoteRequest) -> RequestVoteResponse:
        # Observe higher terms even when log freshness will disqualify the candidate.
        stale = self._terms.observe(request) == "stale"
        state = self._terms.state
        eligible = not stale and state.voted_for in (None, request.candidate)
        granted = (
            eligible
            and candidate_log_is_up_to_date(request, self._last_entry())
            and self._terms.record_vote(request.candidate)
        )
        return RequestVoteResponse(term=state.current_term, granted=granted)
