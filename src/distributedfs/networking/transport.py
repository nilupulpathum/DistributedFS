"""Bounded, traced HTTP envelope transport (Member 3, Stage 2).

``Transport.post`` wraps every internal body in a ``MessageEnvelope``
(sender, trace_id, fresh message_id, Lamport stamp from the injected
Clock), records send/receive events through the injected Events, validates
and unwraps the reply envelope, and returns the typed body.

Loop 2.1 is the happy path only: deadline enforcement, error mapping and
fault gates land in Loops 2.2/4.x. The injected ``faults`` object is held
for those loops and not consulted yet.
"""
import time
from datetime import UTC, datetime
from typing import TypeVar
from uuid import UUID, uuid4

import httpx

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import MessageEnvelope
from distributedfs.common.models import Contract, EventRecord, NodeConfig, NodeId
from distributedfs.common.protocols import Clock, Events, FaultControl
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
    ) -> None:
        # reuse Loop 1.1 startup policy: refuse to build for a node that is
        # not a member of the loaded profile
        validate_node_config(node, config)
        self._node = node
        self._config = config
        self._clock = clock
        self._events = events
        self._faults = faults  # consulted from Stage 4 loops onwards
        self._http_client = http_client

    def _record(self, kind: str, action: str, trace_id: UUID,
                message_id: UUID, logical: int) -> None:
        self._events.record(EventRecord(
            node=self._node,
            trace_id=trace_id,
            message_id=message_id,
            kind=kind,  # type: ignore[arg-type]  # kind is "send"/"receive" here
            action=action,
            logical=logical,
            wall=datetime.now(UTC),
            monotonic_ns=time.monotonic_ns(),
        ))

    async def post(self, peer: NodeId, path: str, body: Contract,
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
            http_response = await client.post(
                f"http://{peer}:8000{path}",
                content=envelope.model_dump_json().encode(),
                headers={"X-Trace-Id": str(trace_id),
                         "Content-Type": "application/json"},
            )
        finally:
            if self._http_client is None:
                await client.aclose()
        http_response.raise_for_status()  # interim; mapped properly in Loop 2.2
        reply = MessageEnvelope[response].model_validate_json(http_response.content)
        self._record(
            "receive", path, trace_id, reply.message_id,
            self._clock.receive(reply.logical),
        )
        return reply.body


def build_transport(node: NodeId, config: NodeConfig, clock: Clock, events: Events,
                    faults: FaultControl,
                    http_client: httpx.AsyncClient | None = None) -> EnvelopeTransport:
    """Factory from INTERFACES.md; ``http_client`` is a test injection point."""
    return EnvelopeTransport(node, config, clock, events, faults,
                             http_client=http_client)
