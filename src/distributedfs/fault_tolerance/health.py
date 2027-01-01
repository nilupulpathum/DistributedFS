"""Failure suspicion from monotonic contact times (Member 3, Loop 3.1).

Health is local, advisory suspicion only: it never votes, never changes
membership, and never uses wall-clock time. A peer with no observed
contact is ALIVE (no timer runs before first contact); once observed, a
peer becomes SUSPECTED iff the silence since last contact strictly
exceeds ``suspect_ms``, and DOWN iff the silence strictly exceeds
``down_ms``. Renewed contact after a peer was *reported* SUSPECTED or
DOWN enters RECOVERING (Loop 3.3) instead of snapping back to ALIVE; a
second subsequent contact clears RECOVERING to ALIVE, while renewed
silence past the thresholds reports SUSPECTED/DOWN again.
"""
from distributedfs.common.models import NodeConfig, NodeHealth, NodeId
from distributedfs.runtime.config import validate_node_config


class HealthMonitor:
    """``HealthMonitor`` protocol implementation over injected time."""

    def __init__(self, node: NodeId, config: NodeConfig) -> None:
        validate_node_config(node, config)
        self._node = node
        self._peers = tuple(
            peer for peer in config.metadata + config.storage if peer != node
        )
        self._suspect_ns = config.suspect_ms * 1_000_000
        self._down_ns = config.down_ms * 1_000_000
        self._last_contact_ns: dict[str, int | None] = {
            peer: None for peer in self._peers
        }
        # last state actually reported by evaluate(); drives RECOVERING
        self._reported: dict[str, str] = {peer: "ALIVE" for peer in self._peers}
        self._recovering: dict[str, bool] = {peer: False for peer in self._peers}

    def observe(self, peer: NodeId, now_ns: int) -> None:
        if peer not in self._last_contact_ns:
            raise ValueError(f"unknown or self peer {peer!r} for node {self._node!r}")
        if self._reported[peer] in ("SUSPECTED", "DOWN"):
            self._recovering[peer] = True
        elif self._recovering[peer]:
            self._recovering[peer] = False  # second contact: recovery complete
        self._last_contact_ns[peer] = now_ns

    def evaluate(self, now_ns: int) -> tuple[NodeHealth, ...]:
        result: list[NodeHealth] = []
        for peer, last in self._last_contact_ns.items():
            if last is None:
                state = "ALIVE"
            elif now_ns - last > self._down_ns:
                state = "DOWN"
            elif now_ns - last > self._suspect_ns:
                state = "SUSPECTED"
            elif self._recovering[peer]:
                state = "RECOVERING"
            else:
                state = "ALIVE"
            if state in ("SUSPECTED", "DOWN"):
                self._recovering[peer] = False  # silent again: not recovering
            self._reported[peer] = state
            result.append(NodeHealth(node=peer, state=state))
        return tuple(result)


def build_health_monitor(node: NodeId, config: NodeConfig) -> "HealthMonitor":
    """Factory mirroring the other Stage-5 assembly factories."""
    return HealthMonitor(node, config)
