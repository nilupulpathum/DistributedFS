"""Loop 3.4 acceptance tests: FaultControl install/clear container semantics."""
from pathlib import Path

import pytest

from distributedfs.common.models import FaultRule, NodeConfig
from distributedfs.fault_tolerance.faults import LocalFaultControl

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())


def make() -> LocalFaultControl:
    return LocalFaultControl("metadata-1", CONFIG)


def test_install_appends_and_clear_empties_idempotently():
    faults = make()
    faults.clear()  # clear on empty is a no-op, not an error
    faults.install(FaultRule(kind="delay", peers=("metadata-2",), milliseconds=100))
    faults.install(FaultRule(kind="drop", peers=("storage-1",), milliseconds=0))
    assert [r.kind for r in faults.rules()] == ["delay", "drop"]
    faults.clear()
    assert faults.rules() == ()
    faults.clear()
    assert faults.rules() == ()


@pytest.mark.parametrize(
    "rule",
    [
        FaultRule(kind="delay", peers=("metadata-2",), milliseconds=0),
        FaultRule(kind="delay", peers=("metadata-2",), milliseconds=-5),
        FaultRule(kind="delay", peers=(), milliseconds=100),
        FaultRule(kind="drop", peers=("metadata-2",), milliseconds=5),
        FaultRule(kind="partition", peers=("metadata-2",), milliseconds=-1),
        FaultRule(kind="partition", peers=(), milliseconds=0),
        FaultRule(kind="skew", peers=("metadata-2",), milliseconds=5000),
        FaultRule(kind="skew", peers=(), milliseconds=0),
        FaultRule(kind="delay", peers=("metadata-4",), milliseconds=100),  # not in dev profile
        FaultRule(kind="delay", peers=("metadata-1",), milliseconds=100),  # self
        FaultRule(kind="drop", peers=("storage-1", "storage-1"), milliseconds=0),
    ],
)
def test_invalid_rules_are_rejected_without_mutating(rule):
    faults = make()
    faults.install(FaultRule(kind="delay", peers=("metadata-3",), milliseconds=50))
    before = faults.rules()
    with pytest.raises(ValueError):
        faults.install(rule)
    assert faults.rules() == before


def test_skew_latest_wins_and_clear_resets_offset():
    faults = make()
    assert faults.wall_offset_ms() == 0
    faults.install(FaultRule(kind="skew", milliseconds=5000))
    assert faults.wall_offset_ms() == 5000
    faults.install(FaultRule(kind="skew", milliseconds=-2000))
    assert faults.wall_offset_ms() == -2000
    faults.clear()
    assert faults.wall_offset_ms() == 0


def test_constructor_rejects_node_outside_profile():
    with pytest.raises(ValueError):
        LocalFaultControl("metadata-4", CONFIG)  # not in development profile
