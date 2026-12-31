from datetime import datetime, timezone
from uuid import UUID

from distributedfs.common.models import EventRecord
from distributedfs.observability import order_events

from .conftest import FakeClockSources


def test_skewed_pair_preserves_causal_identity_with_wall_inversion(
    skewed_message_pair: tuple[EventRecord, EventRecord],
) -> None:
    send, receive = skewed_message_pair

    assert send.kind == "send"
    assert receive.kind == "receive"
    assert send.message_id == receive.message_id
    assert send.trace_id == receive.trace_id
    assert send.logical < receive.logical
    assert (receive.wall - send.wall).total_seconds() < 0


def test_fake_clock_sources_are_injected() -> None:
    wall = datetime(2026, 1, 1, tzinfo=timezone.utc)
    sources = FakeClockSources(wall=wall, monotonic=42)

    assert sources.wall_now() is wall
    assert sources.monotonic_ns() == 42


def test_pair_uses_stable_message_and_trace_ids(
    skewed_message_pair: tuple[EventRecord, EventRecord],
) -> None:
    send, receive = skewed_message_pair

    assert send.message_id == UUID("11111111-1111-4111-8111-111111111111")
    assert send.trace_id == UUID("22222222-2222-4222-8222-222222222222")
    assert receive.message_id == send.message_id


def test_logical_trace_order_opposes_skewed_wall_baseline(
    skewed_message_pair: tuple[EventRecord, EventRecord],
) -> None:
    send, receive = skewed_message_pair

    wall_order = sorted((send, receive), key=lambda event: event.wall)
    logical_order = order_events((receive, send))

    assert (receive.wall - send.wall).total_seconds() < 0
    assert receive.logical - send.logical > 0
    assert tuple(event.kind for event in wall_order) == ("receive", "send")
    assert tuple(event.kind for event in logical_order) == ("send", "receive")
