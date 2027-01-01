"""Loop 4.1 acceptance tests: delay rules applied to outbound calls."""
import httpx
import pytest

from distributedfs.common.models import FaultRule, StorageAck
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.transport import build_transport
from tests.networking.doubles import FakeClock, FakeEvents
from tests.networking.test_transport import ACK, CONFIG, TRACE, ack_handler_factory


class FakeSleep:
    def __init__(self):
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def make(handler, sleep):
    faults = LocalFaultControl("metadata-1", CONFIG)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    transport = build_transport(
        "metadata-1", CONFIG, FakeClock(), FakeEvents(), faults,
        http_client=client, sleep=sleep,
    )
    return transport, faults


@pytest.mark.asyncio
async def test_matching_delay_sleeps_max_rule_once():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=30))
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=50))
    result = await transport.post(
        "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
    )
    assert result == ACK
    assert sleep.calls == [0.05]  # maximum matching delay, applied once


@pytest.mark.asyncio
async def test_non_matching_peer_is_not_delayed():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-2",), milliseconds=50))
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert sleep.calls == []


@pytest.mark.asyncio
async def test_delay_is_capped_at_rpc_budget():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=900))
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert sleep.calls == [CONFIG.rpc_ms / 1000]  # 0.5s cap, not 0.9s


@pytest.mark.asyncio
async def test_clear_restores_no_delay():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=50))
    faults.clear()
    await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert sleep.calls == []
