"""Cluster-status assembly (Member 3, Loop 5.2).

``LocalStatus`` composes the read-only ``ClusterStatus`` view from the
injected pieces — it owns none of them: role/term/leader/commit/applied
come from M2's synchronous ``progress()`` for voters, peer health from
M3's ``HealthMonitor`` at injected monotonic now, the logical value from
the runtime's clock holder, and the object count from M4's
``storage.count`` for stores. Voters report ``objects=None``; stores
report the Raft fields as ``None`` (INTERFACES.md). With no progress
source (pre-assembly doubles) a voter reports the safe default
follower/0/None/0/0 rather than inventing leadership.
"""
import time
from collections.abc import Callable

from distributedfs.common.models import ClusterStatus, NodeConfig, NodeId
from distributedfs.common.protocols import HealthMonitor
from distributedfs.runtime.config import validate_node_config

Progress = Callable[[], tuple[str, int, str | None, int, int]]


class LocalStatus:
    """``Status`` protocol implementation over injected providers."""

    def __init__(
        self,
        node: NodeId,
        config: NodeConfig,
        *,
        monitor: HealthMonitor,
        logical: Callable[[], int],
        progress: Progress | None = None,
        object_count: Callable[[], int] | None = None,
        now_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        validate_node_config(node, config)
        self._node = node
        self._is_storage = node in config.storage
        self._monitor = monitor
        self._progress = progress
        self._logical = logical
        self._object_count = object_count
        self._now_ns = now_ns

    def current(self) -> ClusterStatus:
        peers = self._monitor.evaluate(self._now_ns())
        logical = self._logical()
        if self._is_storage:
            return ClusterStatus(
                node=self._node, role="storage", term=None, leader=None,
                commit=None, applied=None, logical=logical, peers=peers,
                objects=self._object_count() if self._object_count else 0,
            )
        if self._progress is not None:
            role, term, leader, commit, applied = self._progress()
        else:
            role, term, leader, commit, applied = "follower", 0, None, 0, 0
        return ClusterStatus(
            node=self._node, role=role, term=term, leader=leader,
            commit=commit, applied=applied, logical=logical, peers=peers,
            objects=None,
        )
