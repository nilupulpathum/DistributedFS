"""Loop 2.3: trace-context propagation via contextvars."""

import asyncio
import json
from uuid import UUID, uuid4

import httpx
import pytest

from distributedfs.common.messages import MessageEnvelope
from distributedfs.common.models import StorageAck
from distributedfs.networking.tracing import (
    bind_current_trace,
    current_trace,
    reset_current_trace,
)
from tests.networking.test_transport import ACK, REPLY_LOGICAL, TRACE, make_transport


async def child_trace() -> UUID:
    return current_trace()


def ack_response(trace_id: UUID) -> httpx.Response:
    reply = MessageEnvelope[StorageAck](
        sender="storage-1", trace_id=trace_id, message_id=uuid4(),
        logical=REPLY_LOGICAL, body=ACK,
    )
    return httpx.Response(200, content=reply.model_dump_json().encode())


@pytest.mark.asyncio
async def test_current_trace_creates_once_and_sticks():
    token = bind_current_trace(None)
    try:
        first = current_trace()
        assert isinstance(first, UUID)
        assert current_trace() == first
    finally:
        reset_current_trace(token)


@pytest.mark.asyncio
async def test_bound_trace_propagates_to_child_tasks():
    token = bind_current_trace(TRACE)
    try:
        results = await asyncio.gather(child_trace(), child_trace())
        children = await asyncio.gather(
            *(asyncio.create_task(child_trace()) for _ in range(2))
        )
        assert results == [TRACE, TRACE]
        assert children == [TRACE, TRACE]
        assert current_trace() == TRACE
    finally:
        reset_current_trace(token)


@pytest.mark.asyncio
async def test_unbound_sibling_tasks_get_distinct_traces():
    token = bind_current_trace(None)
    try:
        children = await asyncio.gather(
            *(asyncio.create_task(child_trace()) for _ in range(2))
        )
        assert children[0] != children[1]
    finally:
        reset_current_trace(token)


@pytest.mark.asyncio
async def test_transport_binds_trace_for_nested_code_and_restores_after():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["during"] = current_trace()
        return ack_response(TRACE)

    token = bind_current_trace(None)
    try:
        transport, *_ = make_transport(handler)
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
        assert seen["during"] == TRACE
        # binding was scoped to the call: afterwards a fresh trace is created
        assert current_trace() != TRACE
    finally:
        reset_current_trace(token)


@pytest.mark.asyncio
async def test_nested_post_inherits_trace_via_current_trace():
    inner_seen: dict = {}

    def inner_handler(request: httpx.Request) -> httpx.Response:
        inner_seen["trace"] = UUID(json.loads(request.content)["trace_id"])
        return ack_response(TRACE)

    inner_transport, *_ = make_transport(inner_handler)

    async def outer_handler(request: httpx.Request) -> httpx.Response:
        # nested peer call made from inside handling of the outer call,
        # using only the ambient trace context
        result = await inner_transport.post(
            "storage-1", "/internal/storage/put", ACK, StorageAck, current_trace(),
        )
        assert result == ACK
        return ack_response(TRACE)

    outer_transport, *_ = make_transport(outer_handler)
    token = bind_current_trace(TRACE)
    try:
        result = await outer_transport.post(
            "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
        )
        assert result == ACK
        assert inner_seen["trace"] == TRACE
    finally:
        reset_current_trace(token)
