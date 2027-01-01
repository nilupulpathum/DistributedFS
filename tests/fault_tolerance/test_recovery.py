"""Loop 3.5 acceptance tests: Recovery.rejoin verified catch-up gate."""
import pytest

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.fault_tolerance.recovery import LocalRecovery


class ScriptedProgress:
    """Returns successive snapshots, then repeats the last one forever."""

    def __init__(self, snapshots, log):
        self._snapshots = list(snapshots)
        self._log = log
        self.calls = 0

    def __call__(self):
        self.calls += 1
        self._log.append("progress")
        if len(self._snapshots) > 1:
            return self._snapshots.pop(0)
        return self._snapshots[0]


class FakeFiles:
    def __init__(self, log, error=None):
        self._log = log
        self._error = error
        self.repair_calls = 0

    async def repair(self):
        self.repair_calls += 1
        self._log.append("repair")
        if self._error is not None:
            raise self._error


class FakeClock:
    """Monotonic ns advancing by a fixed step on every read."""

    def __init__(self, step_ns=1_000_000):
        self.now = 0
        self.step_ns = step_ns

    def __call__(self):
        value = self.now
        self.now += self.step_ns
        return value


def snapshot(commit, applied):
    return ("follower", 2, "metadata-1", commit, applied)


def make(snapshots, *, files_error=None, timeout_ms=10_000):
    log: list[str] = []
    progress = ScriptedProgress(snapshots, log)
    files = FakeFiles(log, error=files_error)
    recovery = LocalRecovery(
        progress, files, now_ns=FakeClock(), timeout_ms=timeout_ms, poll_interval_s=0,
    )
    return recovery, log, progress, files


@pytest.mark.asyncio
async def test_rejoin_returns_only_after_caught_up_and_repair_verified():
    recovery, log, progress, files = make([
        snapshot(commit=5, applied=3),
        snapshot(commit=5, applied=4),
        snapshot(commit=5, applied=5),
    ])
    await recovery.rejoin()
    assert files.repair_calls == 1
    # order: poll lagging -> repair once caught up -> final confirming poll
    assert log[0] == "progress" and log.count("repair") == 1
    assert log.index("repair") > 0 and log[-1] == "progress"


@pytest.mark.asyncio
async def test_rejoin_when_already_caught_up_still_verifies_repair():
    recovery, log, progress, files = make([snapshot(commit=0, applied=0)])
    await recovery.rejoin()
    assert files.repair_calls == 1
    assert log == ["progress", "repair", "progress"]


@pytest.mark.asyncio
async def test_rejoin_times_out_bounded_when_never_caught_up():
    recovery, log, progress, files = make(
        [snapshot(commit=5, applied=3)], timeout_ms=10,
    )
    with pytest.raises(OperationError) as excinfo:
        await recovery.rejoin()
    assert excinfo.value.error.code == "unavailable"
    assert files.repair_calls == 0  # repair only after catch-up
    assert progress.calls < 100  # bounded polling, fake clock 1ms/step, 10ms budget


@pytest.mark.asyncio
async def test_repair_failure_means_rejoin_unavailable():
    error = OperationError(ErrorResponse(code="unavailable", detail="no valid source"))
    recovery, log, progress, files = make(
        [snapshot(commit=1, applied=1)], files_error=error,
    )
    with pytest.raises(OperationError) as excinfo:
        await recovery.rejoin()
    assert excinfo.value.error.code == "unavailable"
    assert files.repair_calls == 1
    assert log == ["progress", "repair"]  # no success-declaring final poll
