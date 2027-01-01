"""Loop 4.4 acceptance tests: skew offsets wall timestamps only."""
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from distributedfs.common.models import FaultRule, StorageAck
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.transport import build_transport
from tests.networking.doubles import FakeClock, FakeEvents
from tests.networking.test_delay_fault import FakeSleep
from tests.networking.test_transport import ACK, CONFIG, TRACE, ack_handler_factory

BASE = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)


def make(handler):
    faults = LocalFaultControl("metadata-1", CONFIG)
    events = FakeEvents()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    transport = build_transport(
        "metadata-1", CONFIG, FakeClock(), events, faults,
        http_client=client, sleep=FakeSleep(), wall_now=lambda: BASE,
    )
    return transport, faults, events


@pytest.mark.asyncio
async def test_skew_shifts_event_wall_timestamps_only():
    captured: dict = {}
    transport, faults, events = make(ack_handler_factory(captured))
    faults.install(FaultRule(kind="skew", milliseconds=5000))
    result = await transport.post(
        "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
    )
    assert result == ACK  # traffic unaffected by skew
    assert events.records  # send+receive recorded
    assert all(e.wall == BASE + timedelta(seconds=5) for e in events.records)
    assert all(e.monotonic_ns >= 0 for e in events.records)


@pytest.mark.asyncio
async def test_negative_skew_and_clear_restores_base_wall():
    captured: dict = {}
    transport, faults, events = make(ack_handler_factory(captured))
    faults.install(FaultRule(kind="skew", milliseconds=-2000))
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert all(e.wall == BASE - timedelta(seconds=2) for e in events.records[:2])
    faults.clear()
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert all(e.wall == BASE for e in events.records[2:])


@pytest.mark.asyncio
async def test_no_skew_rule_means_unshifted_wall():
    captured: dict = {}
    transport, faults, events = make(ack_handler_factory(captured))
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert all(e.wall == BASE for e in events.records)
