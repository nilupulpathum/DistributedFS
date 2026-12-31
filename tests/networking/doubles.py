"""Test doubles for Member 3 networking tests (Stage 2).

Deterministic Clock/Events/FaultControl stand-ins; real implementations
arrive from M1 (Clock/Events) and Stage 4 (faults) later.
"""
from distributedfs.common.models import EventRecord, FaultRule


class FakeClock:
    """Lamport-style counter with explicit, inspectable state."""

    def __init__(self, start: int = 0) -> None:
        self.value = start
        self.ticks = 0
        self.received: list[int] = []

    def tick(self) -> int:
        self.ticks += 1
        self.value += 1
        return self.value

    def receive(self, remote: int) -> int:
        self.received.append(remote)
        self.value = max(self.value, remote) + 1
        return self.value


class FakeEvents:
    def __init__(self) -> None:
        self.records: list[EventRecord] = []

    def record(self, event: EventRecord) -> None:
        self.records.append(event)


class FakeFaults:
    def __init__(self) -> None:
        self.rules: list[FaultRule] = []

    def install(self, rule: FaultRule) -> None:
        self.rules.append(rule)

    def clear(self) -> None:
        self.rules.clear()
