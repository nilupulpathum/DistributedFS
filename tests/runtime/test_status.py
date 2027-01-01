"""Loop 5.2 acceptance tests: Status.current() assembly + GET /status."""
from pathlib import Path

import httpx
import pytest

from distributedfs.common.models import ClusterStatus, NodeConfig
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.fault_tolerance.health import HealthMonitor
from distributedfs.runtime.app import build_app
from distributedfs.runtime.status import LocalStatus
from tests.networking.doubles import FakeClock

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
NOW_NS = 2_000_000_000  # 2s: past suspect (1s), below down (2.5s)


def make_status(node, *, progress=None, objects=None):
    monitor = HealthMonitor(node, CONFIG)
    monitor.observe("metadata-2" if node != "metadata-2" else "metadata-1", 0)
    clock = FakeClock(start=41)
    return LocalStatus(
        node, CONFIG, monitor=monitor, progress=progress,
        logical=lambda: clock.value, object_count=objects,
        now_ns=lambda: NOW_NS,
    )


def test_voter_status_passes_progress_through():
    status = make_status(
        "metadata-1",
        progress=lambda: ("candidate", 3, "metadata-2", 7, 5),
    )
    current = status.current()
    assert current.node == "metadata-1"
    assert (current.role, current.term, current.leader) == ("candidate", 3, "metadata-2")
    assert (current.commit, current.applied) == (7, 5)
    assert current.objects is None  # voters never report object counts
    assert current.logical == 41
    assert {p.node: p.state for p in current.peers}["metadata-2"] == "SUSPECTED"


def test_voter_status_defaults_without_progress():
    current = make_status("metadata-3").current()
    assert (current.role, current.term, current.leader) == ("follower", 0, None)
    assert (current.commit, current.applied) == (0, 0)


def test_storage_status_nulls_raft_fields_and_counts_objects():
    current = make_status("storage-2", objects=lambda: 3).current()
    assert current.role == "storage"
    assert current.term is None and current.leader is None
    assert current.commit is None and current.applied is None
    assert current.objects == 3
    assert current.node == "storage-2"


@pytest.mark.asyncio
async def test_get_status_route_returns_bare_cluster_status():
    status = make_status(
        "metadata-1", progress=lambda: ("leader", 2, "metadata-1", 4, 4),
    )
    app = build_app(
        "metadata-1", CONFIG, FakeClock(),
        LocalFaultControl("metadata-1", CONFIG), status=status,
    )
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test",
    )
    response = await client.get("/status")
    assert response.status_code == 200
    parsed = ClusterStatus.model_validate_json(response.content)
    assert parsed == status.current()
    assert parsed.role == "leader" and parsed.objects is None
