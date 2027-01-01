"""Verified rejoin gate (Member 3, Loop 3.5).

``rejoin`` returns only when catch-up is *verified*, in this order:

1. poll M2 ``progress()`` until ``applied >= commit`` (bounded by an
   injected monotonic deadline — never wall clock);
2. run M4 ``Files.repair()`` once and let it verify/restore copies;
3. poll progress once more and require it still caught up (entries may
   have committed during repair).

Any failure — deadline, repair error, or regression during repair —
raises ``OperationError(unavailable)``; the caller keeps the node gated
and may retry ``rejoin``. Membership and the node's volume/identity are
never touched here: the runtime restarts the node with the same
``DFS_NODE`` and ``/data`` volume, this gate only decides when it may
serve again.
"""
import asyncio
import time
from collections.abc import Callable

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.protocols import Files

Progress = Callable[[], tuple[str, int, str | None, int, int]]


def _unavailable(detail: str) -> OperationError:
    return OperationError(ErrorResponse(code="unavailable", detail=detail))


class LocalRecovery:
    """``Recovery`` protocol implementation over injected progress/repair."""

    def __init__(
        self,
        progress: Progress,
        files: Files | None = None,
        *,
        now_ns: Callable[[], int] = time.monotonic_ns,
        timeout_ms: int = 5_000,
        poll_interval_s: float = 0.05,
    ) -> None:
        self._progress = progress
        self._files = files
        self._now_ns = now_ns
        self._timeout_ns = timeout_ms * 1_000_000
        self._poll_interval_s = poll_interval_s

    def _caught_up(self) -> bool:
        _role, _term, _leader, commit, applied = self._progress()
        return applied >= commit

    async def _wait_caught_up(self, deadline_ns: int) -> None:
        while not self._caught_up():
            if self._now_ns() > deadline_ns:
                raise _unavailable("rejoin timed out waiting for catch-up")
            await asyncio.sleep(self._poll_interval_s)

    async def rejoin(self) -> None:
        deadline_ns = self._now_ns() + self._timeout_ns
        await self._wait_caught_up(deadline_ns)
        if self._files is not None:
            try:
                await self._files.repair()
            except OperationError as exc:
                raise _unavailable(
                    f"repair failed during rejoin: {exc.error.detail}"
                ) from exc
        if not self._caught_up():
            raise _unavailable("progress regressed during repair; rejoin incomplete")
