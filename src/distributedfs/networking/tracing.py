"""Trace-context propagation (Member 3, Loop 2.3).

One client operation keeps one ``X-Trace-Id`` across all retries and
nested peer calls. The current trace lives in a ``ContextVar``: asyncio
tasks copy the context at creation, so children spawned inside an
operation inherit the trace, while sibling tasks spawned outside any
operation each create their own. ``Transport.post`` binds its explicit
``trace_id`` for the duration of the call (and restores the previous
value afterwards), so nested code can simply call ``current_trace()``.
"""
from contextvars import ContextVar, Token
from uuid import UUID, uuid4

_current_trace: ContextVar[UUID | None] = ContextVar(
    "distributedfs_current_trace", default=None
)


def current_trace() -> UUID:
    """Return the ambient trace, creating and binding a fresh one if unset."""
    trace = _current_trace.get()
    if trace is None:
        trace = uuid4()
        _current_trace.set(trace)
    return trace


def bind_current_trace(trace_id: UUID | None) -> Token[UUID | None]:
    """Bind ``trace_id`` in this context; pair with ``reset_current_trace``."""
    return _current_trace.set(trace_id)


def reset_current_trace(token: Token[UUID | None]) -> None:
    """Restore the value from before the matching ``bind_current_trace``."""
    _current_trace.reset(token)
