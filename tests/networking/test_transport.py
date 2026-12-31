"""Loop 2.1: one happy-path envelope exchange over (mock) HTTP."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from distributedfs.common.errors import OperationError
from distributedfs.common.messages import MessageEnvelope
from distributedfs.common.models import NodeConfig, StorageAck
from distributedfs.networking.transport import build_transport
from tests.networking.doubles import FakeClock, FakeEvents, FakeFaults

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
TRACE = UUID("11111111-1111-4111-8111-111111111111")
ACK = StorageAck(
    node="storage-1", request_id=TRACE, sha256="a" * 64, size=1,
)
REPLY_LOGICAL = 5


def make_transport(handler, node="metadata-1", config=CONFIG):
    """Transport wired to doubles and a mock HTTP handler."""
    clock, events, faults = FakeClock(), FakeEvents(), FakeFaults()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    transport = build_transport(node, config, clock, events, faults, http_client=client)
    return transport, clock, events, faults


def ack_handler_factory(captured: dict):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["trace_header"] = request.headers.get("X-Trace-Id")
        envelope = json.loads(request.content)
        captured["envelope"] = envelope
        reply = MessageEnvelope[StorageAck](
            sender="storage-1",
            trace_id=UUID(envelope["trace_id"]),
            message_id=uuid4(),
            logical=REPLY_LOGICAL,
            body=ACK,
        )
        return httpx.Response(200, content=reply.model_dump_json().encode())

    return handler


@pytest.mark.asyncio
async def test_envelope_exchange_happy_path():
    captured: dict = {}
    transport, clock, events, _ = make_transport(ack_handler_factory(captured))

    result = await transport.post(
        "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
    )

    assert result == ACK
    # request side: correct peer URL, trace header, wrapped + stamped envelope
    assert captured["url"] == "http://storage-1:8000/internal/storage/put"
    assert captured["trace_header"] == str(TRACE)
    sent = captured["envelope"]
    assert sent["sender"] == "metadata-1"
    assert sent["trace_id"] == str(TRACE)
    assert UUID(sent["message_id"]) != TRACE
    assert sent["logical"] == 1 and sent["body"]["node"] == "storage-1"
    # events: one send (our stamp), one receive (merged reply stamp)
    assert [(e.kind, e.logical) for e in events.records] == [("send", 1), ("receive", 6)]
    assert events.records[0].message_id == UUID(sent["message_id"])
    assert clock.received == [REPLY_LOGICAL]


@pytest.mark.asyncio
async def test_unknown_peer_is_rejected_before_any_http():
    calls: list = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, content=b"{}")

    transport, _, events, _ = make_transport(handler)
    with pytest.raises(OperationError):
        await transport.post("metadata-99", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert calls == [] and events.records == []


def test_node_outside_profile_cannot_build_transport():
    def handler(request):  # pragma: no cover - must never be called
        raise AssertionError("no HTTP expected")

    with pytest.raises(ValueError):
        make_transport(handler, node="metadata-4")  # not in development profile
