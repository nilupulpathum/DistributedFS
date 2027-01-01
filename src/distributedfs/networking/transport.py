"""Bounded, traced HTTP envelope transport (Member 3, Stage 2).

``Transport.post`` wraps every internal body in a ``MessageEnvelope``
(sender, trace_id, fresh message_id, Lamport stamp from the injected
Clock), records send/receive events through the injected Events, validates
and unwraps the reply envelope, and returns the typed body.

Loop 2.2 adds the ``rpc_ms`` deadline and typed error mapping
(``OperationError``; exactly one attempt, never an implicit retry).
Stage 4 adds fault gates against the injected faults object, starting
with delay (Loop 4.1): matching outbound calls sleep
``min(max matching delay, rpc_ms)`` before sending.
"""
import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import TypeVar
from uuid import UUID, uuid4

import httpx
from pydantic import ValidationError

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import MessageEnvelope
from distributedfs.common.models import Contract, EventRecord, NodeConfig, NodeId
from distributedfs.common.protocols import Clock, Events, FaultControl
from distributedfs.networking.tracing import bind_current_trace, reset_current_trace
from distributedfs.runtime.config import validate_node_config

T = TypeVar("T", bound=Contract)


class EnvelopeTransport:
    """``Transport`` protocol implementation over HTTPX."""

    def __init__(
        self,
        node: NodeId,
        config: NodeConfig,
        clock: Clock,
        events: Events,
        faults: FaultControl,
        http_client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        wall_now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        # reuse Loop 1.1 startup policy: refuse to build for a node that is
        # not a member of the loaded profile
        validate_node_config(node, config)
        self._node = node
        self._config = config
        self._clock = clock
        self._events = events
        self._faults = faults
        self._http_client = http_client
        self._sleep = sleep
        self._wall_now = wall_now

    def _wall_offset_ms(self) -> int:
        """Installed skew offset, or 0 for faults doubles without it."""
        offset_for = getattr(self._faults, "wall_offset_ms", None)
        return offset_for() if callable(offset_for) else 0

    def _record(self, kind: str, action: str, trace_id: UUID,
                message_id: UUID, logical: int) -> None:
        self._events.record(EventRecord(
            node=self._node,
            trace_id=trace_id,
            message_id=message_id,
            kind=kind,  # type: ignore[arg-type]  # kind is "send"/"receive" here
            action=action,
            logical=logical,
            # skew fault (4.4) offsets ONLY the wall timestamp; monotonic
            # readings and every timer derived from them are untouched
            wall=self._wall_now() + timedelta(milliseconds=self._wall_offset_ms()),
            monotonic_ns=time.monotonic_ns(),
        ))

    async def post(self, peer: NodeId, path: str, body: Contract,
                   response: type[T], trace_id: UUID) -> T:
        # bind the explicit trace for the call's duration so nested code
        # inherits it via current_trace(); restore the prior value after
        token = bind_current_trace(trace_id)
        try:
            return await self._post_inner(peer, path, body, response, trace_id)
        finally:
            reset_current_trace(token)

    async def _post_inner(self, peer: NodeId, path: str, body: Contract,
                          response: type[T], trace_id: UUID) -> T:
        members = self._config.metadata + self._config.storage
        if peer not in members:
            raise OperationError(ErrorResponse(
                code="invalid", detail=f"unknown peer {peer!r} for node {self._node!r}",
            ))
        envelope = MessageEnvelope[type(body)](
            sender=self._node,
            trace_id=trace_id,
            message_id=uuid4(),
            logical=self._clock.tick(),
            body=body,
        )
        self._record("send", path, trace_id, envelope.message_id, envelope.logical)
        client = self._http_client or httpx.AsyncClient()
        try:
            # asyncio.timeout bounds the await even where the HTTPX transport
            # ignores client timeouts (e.g. MockTransport in tests)
            async with asyncio.timeout(self._config.rpc_ms / 1000):
                await self._apply_delay(peer)
                http_response = await client.post(
                    f"http://{peer}:8000{path}",
                    content=envelope.model_dump_json().encode(),
                    headers={"X-Trace-Id": str(trace_id),
                             "Content-Type": "application/json"},
                    timeout=httpx.Timeout(self._config.rpc_ms / 1000),
                )
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise OperationError(ErrorResponse(
                code="timeout",
                detail=f"request to {peer} timed out after {self._config.rpc_ms} ms",
            )) from exc
        except httpx.TransportError as exc:
            raise OperationError(ErrorResponse(
                code="unavailable", detail=f"request to {peer} failed: {exc!r}",
            )) from exc
        finally:
            if self._http_client is None:
                await client.aclose()
        # exactly one attempt above: state-changing calls are never retried
        # implicitly — a timeout means the outcome is unknown, not absent
        if http_response.status_code != 200:
            raise self._peer_error(peer, trace_id, http_response)
        try:
            reply = MessageEnvelope[response].model_validate_json(http_response.content)
        except ValidationError as exc:
            raise OperationError(ErrorResponse(
                code="invalid", detail=f"malformed reply envelope from {peer}",
            )) from exc
        if reply.sender != peer or reply.trace_id != trace_id:
            raise OperationError(ErrorResponse(
                code="invalid",
                detail=f"reply from {reply.sender!r} does not match peer/trace",
            ))
        self._record(
            "receive", path, trace_id, reply.message_id,
            self._clock.receive(reply.logical),
        )
        return reply.body

    async def _apply_delay(self, peer: NodeId) -> None:
        """Apply matching fault rules: drop first, then delay.

        A matching drop (4.2) or partition (4.3) rule fails the call
        as ``unavailable`` without sending anything and overrides any
        delay. Otherwise sleep the maximum matching delay capped at
        the RPC budget. Faults objects without these helpers (test
        doubles for the base protocol) simply impose nothing.
        """
        drops = getattr(self._faults, "drops", None)
        if callable(drops) and drops(peer):
            raise OperationError(ErrorResponse(
                code="unavailable", detail=f"request to {peer} dropped by fault rule",
            ))
        partitions = getattr(self._faults, "partitions", None)
        if callable(partitions) and partitions(peer):
            raise OperationError(ErrorResponse(
                code="unavailable",
                detail=f"request to {peer} blocked by partition fault rule",
            ))
        delay_for = getattr(self._faults, "delay_ms_for", None)
        if not callable(delay_for):
            return
        effective_ms = min(delay_for(peer), self._config.rpc_ms)
        if effective_ms > 0:
            await self._sleep(effective_ms / 1000)

    @staticmethod
    def _peer_error(peer: NodeId, trace_id: UUID,
                    http_response: httpx.Response) -> OperationError:
        """Map a non-200 reply: enveloped error, then bare error, then fallback."""
        raw = http_response.content
        try:
            env = MessageEnvelope[ErrorResponse].model_validate_json(raw)
        except ValidationError:
            env = None
        if env is not None and env.sender == peer and env.trace_id == trace_id:
            return OperationError(env.body)
        try:
            return OperationError(ErrorResponse.model_validate_json(raw))
        except ValidationError:
            pass
        fallback = {400: "invalid", 413: "too_large", 404: "missing",
                    502: "corrupt", 504: "timeout"}.get(
                        http_response.status_code, "unavailable")
        return OperationError(ErrorResponse(
            code=fallback,  # type: ignore[arg-type]
            detail=f"peer {peer} returned HTTP {http_response.status_code}",
        ))


def build_transport(node: NodeId, config: NodeConfig, clock: Clock, events: Events,
                    faults: FaultControl,
                    http_client: httpx.AsyncClient | None = None,
                    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                    wall_now: Callable[[], datetime] = lambda: datetime.now(UTC),
                    ) -> EnvelopeTransport:
    """Factory from INTERFACES.md; client/sleep/wall_now are injection points."""
    return EnvelopeTransport(node, config, clock, events, faults,
                             http_client=http_client, sleep=sleep, wall_now=wall_now)
