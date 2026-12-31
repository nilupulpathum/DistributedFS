"""Loop 2.1: one happy-path envelope exchange over (mock) HTTP."""

import asyncio
import json
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from distributedfs.common.errors import ErrorResponse, OperationError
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


# --- Loop 2.2: error mapping + rpc deadline ---------------------------------


def reply_handler(captured: dict, *, sender="storage-1", trace=TRACE,
                  status=200, body=ACK, raw: bytes | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["calls"] = captured.get("calls", 0) + 1
        if raw is not None:
            return httpx.Response(status, content=raw)
        # build the correctly-typed envelope for the given body class
        env = MessageEnvelope[type(body)](
            sender=sender, trace_id=trace, message_id=uuid4(),
            logical=REPLY_LOGICAL, body=body,
        )
        return httpx.Response(status, content=env.model_dump_json().encode())

    return handler


@pytest.mark.asyncio
async def test_wrong_reply_sender_is_invalid_and_not_merged():
    captured: dict = {}
    handler = reply_handler(captured, sender="storage-2")
    transport, clock, events, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "invalid"
    assert captured["calls"] == 1
    assert [e.kind for e in events.records] == ["send"] and clock.received == []


@pytest.mark.asyncio
async def test_wrong_reply_trace_is_invalid_and_not_merged():
    captured: dict = {}
    handler = reply_handler(captured, trace=uuid4())
    transport, clock, events, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "invalid"
    assert captured["calls"] == 1 and clock.received == []


@pytest.mark.asyncio
async def test_malformed_success_body_is_invalid():
    captured: dict = {}
    handler = reply_handler(captured, raw=b"not json at all")
    transport, _, _, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "invalid"
    assert captured["calls"] == 1


@pytest.mark.asyncio
async def test_enveloped_error_response_is_preserved():
    captured: dict = {}
    error = ErrorResponse(code="unavailable", detail="replica offline")
    handler = reply_handler(captured, status=503, body=error)
    transport, _, _, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error == error
    assert captured["calls"] == 1


@pytest.mark.asyncio
async def test_bare_error_and_unknown_status_fallbacks():
    captured: dict = {}
    bare = ErrorResponse(code="invalid", detail="bad envelope").model_dump_json().encode()
    handler = reply_handler(captured, status=400, raw=bare)
    transport, _, _, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "invalid"

    captured2: dict = {}
    handler2 = reply_handler(captured2, status=500, raw=b"boom")
    transport2, _, _, _ = make_transport(handler2)
    with pytest.raises(OperationError) as excinfo2:
        await transport2.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo2.value.error.code == "unavailable"
    assert captured2["calls"] == 1


@pytest.mark.asyncio
async def test_connect_failure_is_unavailable_single_attempt():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ConnectError("refused", request=request)

    transport, _, _, _ = make_transport(handler)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "unavailable"
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_slow_reply_times_out_at_rpc_deadline_single_attempt():
    calls = {"n": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        await asyncio.sleep(0.3)
        reply = MessageEnvelope[StorageAck](
            sender="storage-1", trace_id=TRACE, message_id=uuid4(),
            logical=REPLY_LOGICAL, body=ACK,
        )
        return httpx.Response(200, content=reply.model_dump_json().encode())

    fast_config = CONFIG.model_copy(update={"rpc_ms": 10})
    transport, clock, events, _ = make_transport(handler, config=fast_config)
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "timeout"
    assert calls["n"] == 1
    assert [e.kind for e in events.records] == ["send"] and clock.received == []
