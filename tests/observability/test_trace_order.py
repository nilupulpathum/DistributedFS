from datetime import datetime, timezone
from uuid import UUID

from distributedfs.common.models import EventRecord
from distributedfs.observability import order_events


def test_order_events_uses_logical_value_then_node_id() -> None:
    trace_id = UUID("11111111-1111-4111-8111-111111111111")
    records = (
        EventRecord(
            node="metadata-2",
            trace_id=trace_id,
            message_id=None,
            kind="local",
            action="event-2",
            logical=7,
            wall=datetime(2026, 12, 29, 10, 0, 7, tzinfo=timezone.utc),
            monotonic_ns=700,
        ),
        EventRecord(
            node="metadata-1",
            trace_id=trace_id,
            message_id=None,
            kind="local",
            action="event-1",
            logical=7,
            wall=datetime(2026, 12, 29, 10, 0, 9, tzinfo=timezone.utc),
            monotonic_ns=900,
        ),
        EventRecord(
            node="metadata-3",
            trace_id=trace_id,
            message_id=None,
            kind="local",
            action="event-3",
            logical=4,
            wall=datetime(2026, 12, 29, 10, 0, 12, tzinfo=timezone.utc),
            monotonic_ns=400,
        ),
        EventRecord(
            node="metadata-4",
            trace_id=trace_id,
            message_id=None,
            kind="local",
            action="event-4",
            logical=8,
            wall=datetime(2026, 12, 29, 10, 0, 6, tzinfo=timezone.utc),
            monotonic_ns=600,
        ),
    )

    ordered = order_events(records)

    assert tuple((event.logical, event.node) for event in ordered) == (
        (4, "metadata-3"),
        (7, "metadata-1"),
        (7, "metadata-2"),
        (8, "metadata-4"),
    )
