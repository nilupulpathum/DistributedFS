"""Loop 4.2 acceptance tests: drop rules override delay, send nothing."""
import httpx
import pytest

from distributedfs.common.errors import OperationError
from distributedfs.common.models import FaultRule, StorageAck
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.transport import build_transport
from tests.networking.doubles import FakeClock, FakeEvents
from tests.networking.test_delay_fault import FakeSleep
from tests.networking.test_transport import ACK, CONFIG, TRACE, ack_handler_factory


def make(handler, sleep):
    faults = LocalFaultControl("metadata-1", CONFIG)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    transport = build_transport(
        "metadata-1", CONFIG, FakeClock(), FakeEvents(), faults,
        http_client=client, sleep=sleep,
    )
    return transport, faults


@pytest.mark.asyncio
async def test_matching_drop_fails_without_sending_or_sleeping():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=50))
    faults.install(FaultRule(kind="drop", peers=("storage-1",), milliseconds=0))
    with pytest.raises(OperationError) as excinfo:
        await transport.post("storage-1", "/internal/storage/put", ACK, StorageAck, TRACE)
    assert excinfo.value.error.code == "unavailable"
    assert "url" not in captured  # handler never invoked: nothing was sent
    assert sleep.calls == []  # drop overrides delay: no sleeping either


@pytest.mark.asyncio
async def test_non_matching_drop_has_no_effect():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="drop", peers=("storage-2",), milliseconds=0))
    result = await transport.post(
        "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
    )
    assert result == ACK
    assert captured["url"].startswith("http://storage-1")


@pytest.mark.asyncio
async def test_clear_restores_communication_after_drop():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make(ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="drop", peers=("storage-1",), milliseconds=0))
    faults.clear()
    result = await transport.post(
        "storage-1", "/internal/storage/put", ACK, StorageAck, TRACE,
    )
    assert result == ACK
    assert "url" in captured
