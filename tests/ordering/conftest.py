"""Deterministic event fixtures for ordering tests."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import pytest

from distributedfs.common.models import EventRecord


@dataclass
class FakeClockSources:
    """Injectable wall and monotonic readings for event construction."""

    wall: datetime
    monotonic: int

    def wall_now(self) -> datetime:
        return self.wall

    def monotonic_ns(self) -> int:
        return self.monotonic


@pytest.fixture
def skewed_message_pair() -> tuple[EventRecord, EventRecord]:
    """A known causal pair whose receiving node's wall clock is behind."""
    message_id = UUID("11111111-1111-4111-8111-111111111111")
    trace_id = UUID("22222222-2222-4222-8222-222222222222")
    send_clock = FakeClockSources(
        wall=datetime(2026, 1, 1, 12, 0, 5, tzinfo=timezone.utc), monotonic=100
    )
    receive_clock = FakeClockSources(
        wall=datetime(2026, 1, 1, 12, 0, 1, tzinfo=timezone.utc), monotonic=200
    )
    send = EventRecord(
        node="metadata-1",
        trace_id=trace_id,
        message_id=message_id,
        kind="send",
        action="append_entries",
        logical=7,
        wall=send_clock.wall_now(),
        monotonic_ns=send_clock.monotonic_ns(),
    )
    receive = EventRecord(
        node="metadata-2",
        trace_id=trace_id,
        message_id=message_id,
        kind="receive",
        action="append_entries",
        logical=8,
        wall=receive_clock.wall_now(),
        monotonic_ns=receive_clock.monotonic_ns(),
    )
    return send, receive
