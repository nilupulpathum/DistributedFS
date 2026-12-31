from datetime import datetime, timedelta, timezone
from uuid import UUID

from distributedfs.common.models import EventRecord
from distributedfs.observability import build_events


def test_record_appends_parseable_jsonl_events_in_order(tmp_path) -> None:
    events = build_events("metadata-1", tmp_path)
    trace_id = UUID("11111111-1111-4111-8111-111111111111")
    first = EventRecord(
        node="metadata-1",
        trace_id=trace_id,
        message_id=None,
        kind="local",
        action="tick",
        logical=1,
        wall=datetime(2026, 12, 29, tzinfo=timezone.utc),
        monotonic_ns=100,
    )
    second = first.model_copy(
        update={
            "action": "apply",
            "logical": 2,
            "wall": first.wall + timedelta(milliseconds=1),
            "monotonic_ns": 200,
        }
    )

    events.record(first)
    events.record(second)

    sinks = tuple(tmp_path.rglob("*.jsonl"))
    assert len(sinks) == 1
    lines = sinks[0].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert [EventRecord.model_validate_json(line) for line in lines] == [first, second]
