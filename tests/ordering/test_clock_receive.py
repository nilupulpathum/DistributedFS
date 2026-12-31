import pytest

from distributedfs.common.errors import OperationError
from distributedfs.ordering import build_clock


@pytest.mark.parametrize(
    ("remote", "expected"),
    [
        (1, 3),  # lower than the local counter
        (2, 3),  # equal to the local counter
        (7, 8),  # higher than the local counter
    ],
)
def test_receive_advances_past_local_and_remote_counters(
    tmp_path, remote: int, expected: int
) -> None:
    clock = build_clock("metadata-1", tmp_path)
    assert clock.tick() == 1
    assert clock.tick() == 2

    assert clock.receive(remote) == expected


def test_receive_rejects_non_positive_remote_counter(tmp_path) -> None:
    clock = build_clock("metadata-1", tmp_path)

    with pytest.raises(OperationError):
        clock.receive(0)
