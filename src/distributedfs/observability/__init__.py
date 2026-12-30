from collections.abc import Iterable
import threading
from pathlib import Path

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
