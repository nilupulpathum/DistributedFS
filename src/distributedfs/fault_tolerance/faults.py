"""Validated in-memory fault rules (Member 3, Loop 3.4).

Storage and validation only — matching rules against live traffic is
Stage 4 transport wiring. Validation follows INTERFACES.md:

- ``delay``: positive milliseconds and explicit peers
- ``drop`` / ``partition``: zero milliseconds and explicit peers
- ``skew``: non-zero milliseconds, no peers (it offsets this node's
  wall clock; the latest installed skew wins)

Peers must be configured members other than this node, without
duplicates. A rejected rule mutates nothing. ``clear`` empties all
rules (and the wall offset) and is idempotent — call it between trials.
"""
from distributedfs.common.models import FaultRule, NodeConfig, NodeId
from distributedfs.runtime.config import validate_node_config


class LocalFaultControl:
    """``FaultControl`` protocol implementation (in-memory, demo only)."""

    def __init__(self, node: NodeId, config: NodeConfig) -> None:
        validate_node_config(node, config)
        self._node = node
        self._members = frozenset(config.metadata + config.storage)
        self._rules: list[FaultRule] = []

    def install(self, rule: FaultRule) -> None:
        self._validate(rule)
        self._rules.append(rule)

    def clear(self) -> None:
        self._rules.clear()

    def rules(self) -> tuple[FaultRule, ...]:
        """Snapshot of installed rules in install order."""
        return tuple(self._rules)

    def delay_ms_for(self, peer: str) -> int:
        """Maximum delay among rules matching ``peer`` (0 if none)."""
        return max(
            (r.milliseconds for r in self._rules
             if r.kind == "delay" and peer in r.peers),
            default=0,
        )

    def drops(self, peer: str) -> bool:
        """True if any drop rule matches ``peer``."""
        return any(
            r.kind == "drop" and peer in r.peers for r in self._rules
        )

    def partitions(self, peer: str) -> bool:
        """True if any partition rule matches ``peer``."""
        return any(
            r.kind == "partition" and peer in r.peers for r in self._rules
        )

    def wall_offset_ms(self) -> int:
        """Offset from the latest installed skew rule (0 if none)."""
        offset = 0
        for rule in self._rules:
            if rule.kind == "skew":
                offset = rule.milliseconds
        return offset

    def _validate(self, rule: FaultRule) -> None:
        if rule.kind == "skew":
            if rule.peers:
                raise ValueError("skew rules must not name peers")
            if rule.milliseconds == 0:
                raise ValueError("skew rule requires a non-zero millisecond offset")
            return
        if rule.kind == "delay" and rule.milliseconds <= 0:
            raise ValueError("delay rules require positive milliseconds")
        if rule.kind in ("drop", "partition") and rule.milliseconds != 0:
            raise ValueError(f"{rule.kind} rules require zero milliseconds")
        if not rule.peers:
            raise ValueError(f"{rule.kind} rules require explicit peers")
        if len(set(rule.peers)) != len(rule.peers):
            raise ValueError(f"{rule.kind} rule has duplicate peers")
        for peer in rule.peers:
            if peer == self._node:
                raise ValueError(f"{rule.kind} rule must not target self")
            if peer not in self._members:
                raise ValueError(f"{rule.kind} rule names unknown peer {peer!r}")
