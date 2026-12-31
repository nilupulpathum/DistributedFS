from datetime import datetime, timezone
from uuid import UUID

from distributedfs.common.models import EventRecord
from distributedfs.observability import missing_endpoints


def test_missing_endpoints_reports_only_unmatched_message_ids() -> None:
    trace_id = UUID("11111111-1111-4111-8111-111111111111")
    complete_id = UUID("22222222-2222-4222-8222-222222222222")
    send_only_id = UUID("33333333-3333-4333-8333-333333333333")
    receive_only_id = UUID("44444444-4444-4444-8444-444444444444")
    records = (
        EventRecord(
            node="metadata-1",
            trace_id=trace_id,
            message_id=complete_id,
            kind="send",
            action="append_entries",
            logical=4,
            wall=datetime(2026, 12, 30, 10, 0, 4, tzinfo=timezone.utc),
            monotonic_ns=400,
        ),
        EventRecord(
            node="metadata-2",
            trace_id=trace_id,
            message_id=complete_id,
            kind="receive",
            action="append_entries",
            logical=5,
            wall=datetime(2026, 12, 30, 10, 0, 3, tzinfo=timezone.utc),
            monotonic_ns=300,
        ),
        EventRecord(
            node="metadata-1",
            trace_id=trace_id,
            message_id=send_only_id,
            kind="send",
            action="request_vote",
            logical=6,
            wall=datetime(2026, 12, 30, 10, 0, 6, tzinfo=timezone.utc),
            monotonic_ns=600,
        ),
        EventRecord(
            node="metadata-1",
            trace_id=trace_id,
            message_id=complete_id,
            kind="send",
            action="append_entries_duplicate",
            logical=9,
            wall=datetime(2026, 12, 30, 10, 0, 9, tzinfo=timezone.utc),
            monotonic_ns=900,
        ),
        EventRecord(
            node="metadata-3",
            trace_id=trace_id,
            message_id=receive_only_id,
            kind="receive",
            action="request_vote",
            logical=7,
            wall=datetime(2026, 12, 30, 10, 0, 5, tzinfo=timezone.utc),
            monotonic_ns=500,
        ),
        EventRecord(
            node="metadata-1",
            trace_id=trace_id,
            message_id=None,
            kind="local",
            action="tick",
            logical=8,
            wall=datetime(2026, 12, 30, 10, 0, 8, tzinfo=timezone.utc),
            monotonic_ns=800,
        ),
    )

    missing = missing_endpoints(records)

    assert {(event.message_id, event.kind) for event in missing} == {
        (complete_id, "send"),
        (send_only_id, "send"),
        (receive_only_id, "receive"),
    }
