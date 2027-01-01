"""Loop 4.3 acceptance tests: partition rules block matching outbound calls."""
import httpx
import pytest

from distributedfs.common.errors import OperationError
from distributedfs.common.models import FaultRule, StorageAck
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.transport import build_transport
from tests.networking.doubles import FakeClock, FakeEvents
from tests.networking.test_delay_fault import FakeSleep
from tests.networking.test_transport import ACK, CONFIG, TRACE, ack_handler_factory


def make(node, handler, sleep):
    faults = LocalFaultControl(node, CONFIG)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    transport = build_transport(
        node, CONFIG, FakeClock(), FakeEvents(), faults,
        http_client=client, sleep=sleep,
    )
    return transport, faults


async def post(transport, peer):
    return await transport.post(peer, "/internal/storage/put", ACK, StorageAck, TRACE)


@pytest.mark.asyncio
async def test_matching_partition_blocks_without_sending_or_sleeping():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make("metadata-1", ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="delay", peers=("storage-1",), milliseconds=50))
    faults.install(FaultRule(kind="partition", peers=("storage-1",), milliseconds=0))
    with pytest.raises(OperationError) as excinfo:
        await post(transport, "storage-1")
    assert excinfo.value.error.code == "unavailable"
    assert "url" not in captured and sleep.calls == []


@pytest.mark.asyncio
async def test_non_matching_partition_has_no_effect():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make("metadata-1", ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="partition", peers=("storage-2",), milliseconds=0))
    result = await post(transport, "storage-1")
    assert result == ACK


@pytest.mark.asyncio
async def test_partition_blocks_both_directions_when_installed_reciprocally():
    captured_ab: dict = {}
    captured_ba: dict = {}
    sleep = FakeSleep()
    transport_ab, faults_ab = make("metadata-1", ack_handler_factory(captured_ab), sleep)
    transport_ba, faults_ba = make("metadata-2", ack_handler_factory(captured_ba), sleep)
    # reciprocal installs, as scripts/faults.py will do for every cross pair
    faults_ab.install(FaultRule(kind="partition", peers=("metadata-2",), milliseconds=0))
    faults_ba.install(FaultRule(kind="partition", peers=("metadata-1",), milliseconds=0))
    with pytest.raises(OperationError):
        await post(transport_ab, "metadata-2")
    with pytest.raises(OperationError):
        await post(transport_ba, "metadata-1")
    assert "url" not in captured_ab and "url" not in captured_ba


@pytest.mark.asyncio
async def test_clear_restores_communication_after_partition():
    captured: dict = {}
    sleep = FakeSleep()
    transport, faults = make("metadata-1", ack_handler_factory(captured), sleep)
    faults.install(FaultRule(kind="partition", peers=("storage-1",), milliseconds=0))
    faults.clear()
    result = await post(transport, "storage-1")
    assert result == ACK
    assert "url" in captured
