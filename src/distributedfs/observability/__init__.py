from collections.abc import Iterable
import threading
from pathlib import Path
from uuid import UUID

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import EventRecord, NodeId


class Events:
    def __init__(self, node: NodeId, data_dir: Path) -> None:
        self.node = node
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._events_file = self.data_dir / f"{node}.jsonl"
        self._lock = threading.Lock()

    def record(self, event: EventRecord) -> None:
        line = event.model_dump_json() + "\n"
        with self._lock:
            try:
                with self._events_file.open("a", encoding="utf-8") as fh:
                    fh.write(line)
                    fh.flush()
            except OSError as exc:
                raise OperationError(
                    ErrorResponse(
                        code="unavailable",
                        detail=f"Failed to persist event for {self.node}: {exc}",
                    )
                ) from exc


def build_events(node: NodeId, data_dir: Path) -> Events:
    return Events(node, data_dir)


def order_events(events: Iterable[EventRecord]) -> list[EventRecord]:
    return sorted(events, key=lambda event: (event.logical, event.node))


def missing_endpoints(events: Iterable[EventRecord]) -> list[EventRecord]:
    sends: dict[UUID, list[EventRecord]] = {}
    receives: dict[UUID, list[EventRecord]] = {}

    for event in events:
        if event.message_id is None:
            continue
        if event.kind == "send":
            sends.setdefault(event.message_id, []).append(event)
        elif event.kind == "receive":
            receives.setdefault(event.message_id, []).append(event)

    missing: list[EventRecord] = []
    all_ids = set(sends) | set(receives)
    for msg_id in all_ids:
        send_list = sends.get(msg_id, [])
        receive_list = receives.get(msg_id, [])
        if len(send_list) == 1 and len(receive_list) == 1:
            continue
        paired = min(len(send_list), len(receive_list))
        missing.extend(send_list[paired:])
        missing.extend(receive_list[paired:])
    return missing
