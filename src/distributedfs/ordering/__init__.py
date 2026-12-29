import threading
from pathlib import Path

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import NodeId


class Clock:
    def __init__(self, node: NodeId, data_dir: Path) -> None:
        self.node = node
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._counter_file = self.data_dir / f"{node}.clock"
        self._lock = threading.Lock()
        self._counter = self._load()

    def _load(self) -> int:
        if not self._counter_file.exists():
            return 0
        text = self._counter_file.read_text(encoding="utf-8").strip()
        if not text.isdigit():
            raise OperationError(
                ErrorResponse(
                    code="corrupt",
                    detail=f"Corrupt clock counter for {self.node}: {text!r}",
                )
            )
        return int(text)

    def _persist(self, value: int) -> None:
        tmp = self._counter_file.with_suffix(".clock.tmp")
        tmp.write_text(str(value), encoding="utf-8")
        tmp.replace(self._counter_file)

    def tick(self) -> int:
        with self._lock:
            new_value = self._counter + 1
            try:
                self._persist(new_value)
            except OSError as exc:
                raise OperationError(
                    ErrorResponse(
                        code="unavailable",
                        detail=f"Failed to persist clock counter for {self.node}: {exc}",
                    )
                ) from exc
            self._counter = new_value
            return new_value
    def receive(self, remote: int) -> int:
        if remote <= 0:
            raise OperationError(
                ErrorResponse(
                    code="invalid",
                    detail=f"Remote counter must be positive, got {remote}",
                )
            )
        with self._lock:
            new_value = max(self._counter, remote) + 1
            try:
                self._persist(new_value)
            except OSError as exc:
                raise OperationError(
                    ErrorResponse(
                        code="unavailable",
                        detail=f"Failed to persist clock counter for {self.node}: {exc}",
                    )
                ) from exc
            self._counter = new_value
            return new_value

def build_clock(node: NodeId, data_dir: Path) -> Clock:
    return Clock(node, data_dir)
