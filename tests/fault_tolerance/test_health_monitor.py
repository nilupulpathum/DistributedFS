"""Loop 3.1 acceptance tests: ALIVE -> SUSPECTED only (student-authored core).

Written by the agent as the acceptance contract. The HealthMonitor
implementation itself is Member 3's own work (see PLAN.md, Loop 3.1).
All times are injected monotonic nanoseconds - no sleeps, no wall clock.
"""
from pathlib import Path

import pytest

from distributedfs.common.models import NodeConfig
from distributedfs.fault_tolerance.health import HealthMonitor

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
SUSPECT_NS = CONFIG.suspect_ms * 1_000_000
PEERS = ("metadata-2", "metadata-3", "storage-1", "storage-2", "storage-3")


def states(monitor: HealthMonitor, now_ns: int) -> dict[str, str]:
    return {h.node: h.state for h in monitor.evaluate(now_ns)}


def test_initially_all_peers_alive_in_config_order_excluding_self():
    monitor = HealthMonitor("metadata-1", CONFIG)
    result = monitor.evaluate(0)
    assert [h.node for h in result] == list(PEERS)
    assert all(h.state == "ALIVE" for h in result)


def test_peer_becomes_suspected_only_after_suspect_interval():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    # boundary: exactly suspect_ms of silence is still ALIVE (strict >)
    assert states(monitor, SUSPECT_NS)["metadata-2"] == "ALIVE"
    # one nanosecond past the interval: SUSPECTED, others untouched (renewed)
    for peer in PEERS[1:]:
        monitor.observe(peer, SUSPECT_NS + 1)
    now = states(monitor, SUSPECT_NS + 1)
    assert now["metadata-2"] == "SUSPECTED"
    assert all(now[p] == "ALIVE" for p in PEERS[1:])


def test_renewed_contact_before_threshold_keeps_peer_alive():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("storage-1", 0)
    monitor.observe("storage-1", SUSPECT_NS)  # renewed inside the window
    assert states(monitor, 2 * SUSPECT_NS)["storage-1"] == "ALIVE"
    assert states(monitor, 2 * SUSPECT_NS + 1)["storage-1"] == "SUSPECTED"


DOWN_NS = CONFIG.down_ms * 1_000_000


def test_peer_becomes_down_only_after_down_interval():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    for peer in PEERS[1:]:
        monitor.observe(peer, DOWN_NS + 1)
    # boundary: exactly down_ms of silence is still SUSPECTED (strict >)
    assert states(monitor, DOWN_NS)["metadata-2"] == "SUSPECTED"
    # 1ns past down_ms: DOWN; freshly renewed peers remain ALIVE
    now = states(monitor, DOWN_NS + 1)
    assert now["metadata-2"] == "DOWN"
    assert all(now[p] == "ALIVE" for p in PEERS[1:])


def test_renewed_contact_after_down_enters_recovering_then_alive():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    assert states(monitor, DOWN_NS + 1)["metadata-2"] == "DOWN"
    t = DOWN_NS + 1
    monitor.observe("metadata-2", t)  # first renewed contact
    assert states(monitor, t)["metadata-2"] == "RECOVERING"
    monitor.observe("metadata-2", t + 1)  # second contact clears recovery
    assert states(monitor, t + 1)["metadata-2"] == "ALIVE"


def test_renewed_contact_after_suspected_enters_recovering():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    assert states(monitor, SUSPECT_NS + 1)["metadata-2"] == "SUSPECTED"
    monitor.observe("metadata-2", SUSPECT_NS + 1)
    assert states(monitor, SUSPECT_NS + 1)["metadata-2"] == "RECOVERING"


def test_renewed_contact_while_alive_never_recovers():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    assert states(monitor, 1)["metadata-2"] == "ALIVE"
    monitor.observe("metadata-2", 2)
    assert states(monitor, 2)["metadata-2"] == "ALIVE"


def test_recovering_peer_going_silent_again_is_suspected_not_stuck():
    monitor = HealthMonitor("metadata-1", CONFIG)
    monitor.observe("metadata-2", 0)
    assert states(monitor, SUSPECT_NS + 1)["metadata-2"] == "SUSPECTED"
    monitor.observe("metadata-2", SUSPECT_NS + 1)
    assert states(monitor, SUSPECT_NS + 1)["metadata-2"] == "RECOVERING"
    # no further contact: silence grows past suspect again
    assert states(monitor, 2 * SUSPECT_NS + 2)["metadata-2"] == "SUSPECTED"


def test_observe_rejects_unknown_and_self_peers():
    monitor = HealthMonitor("metadata-1", CONFIG)
    with pytest.raises(ValueError):
        monitor.observe("metadata-1", 0)  # self is not monitored
    with pytest.raises(ValueError):
        monitor.observe("metadata-99", 0)
