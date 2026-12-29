from concurrent.futures import ThreadPoolExecutor

import pytest

from distributedfs.common.errors import OperationError
from distributedfs.ordering import build_clock


def test_tick_returns_strictly_increasing_local_stamps(tmp_path) -> None:
    clock = build_clock("metadata-1", tmp_path)

    stamps = [clock.tick() for _ in range(3)]

    assert all(stamp > 0 for stamp in stamps)
    assert stamps == sorted(set(stamps))


def test_concurrent_ticks_return_distinct_stamps(tmp_path) -> None:
    clock = build_clock("metadata-1", tmp_path)

    with ThreadPoolExecutor(max_workers=8) as pool:
        stamps = list(pool.map(lambda _: clock.tick(), range(64)))

    assert len(set(stamps)) == 64
    assert all(stamp > 0 for stamp in stamps)


def test_corrupt_persisted_counter_fails_closed(tmp_path) -> None:
    (tmp_path / "metadata-1.clock").write_text("not-a-counter", encoding="utf-8")

    with pytest.raises(OperationError):
        build_clock("metadata-1", tmp_path)


def test_persistence_failure_is_an_operation_error_and_does_not_advance(
    tmp_path, monkeypatch
) -> None:
    clock = build_clock("metadata-1", tmp_path)

    def fail_persist(value: int) -> None:
        raise OSError("simulated write failure")

    with monkeypatch.context() as patcher:
        patcher.setattr(clock, "_persist", fail_persist)
        with pytest.raises(OperationError):
            clock.tick()

    assert clock.tick() == 1
