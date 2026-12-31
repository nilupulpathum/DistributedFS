"""Identity, profile and timeout invariants for node startup (loop 1.1).

A node must serve only under an identity that belongs to the profile it
loaded, and the profile timers must be internally ordered. Both are checked
against the real config/*.json profiles and the real compose.yaml service
names, not invented fixtures alone.
"""
from pathlib import Path

import pytest
import yaml

from distributedfs.common.models import NodeConfig
from distributedfs.runtime.config import (
    NodeConfigError,
    load_node_config,
    validate_node_config,
)

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ("development", "demonstration")


def load_profile(name: str) -> NodeConfig:
    return NodeConfig.model_validate_json((ROOT / f"config/{name}.json").read_bytes())


@pytest.mark.parametrize("profile", PROFILES)
def test_every_profile_node_is_accepted(profile):
    config = load_profile(profile)
    for node in config.metadata + config.storage:
        assert validate_node_config(node, config) is config
        assert load_node_config(node, ROOT / f"config/{profile}.json") == config


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("bad_node", ["", "metadata-99", "storage-9", "node-1", "METADATA-1"])
def test_unknown_or_missing_identity_is_rejected(profile, bad_node):
    with pytest.raises(NodeConfigError):
        validate_node_config(bad_node, load_profile(profile))


def test_missing_identity_is_rejected():
    with pytest.raises(NodeConfigError):
        validate_node_config(None, load_profile("development"))


def test_node_outside_selected_profile_is_rejected():
    # metadata-4/5 exist in demonstration but not in the 3-voter development
    # profile; starting one under development config must fail closed.
    dev = load_profile("development")
    for node in ("metadata-4", "metadata-5"):
        with pytest.raises(NodeConfigError):
            validate_node_config(node, dev)


@pytest.mark.parametrize(
    "change",
    [
        {"heartbeat_ms": 800},  # heartbeat !< election_min (800)
        {"election_min_ms": 1500},  # election_min !< election_max (1500)
        {"heartbeat_ms": 1000},  # heartbeat !< suspect (1000)
        {"suspect_ms": 2500},  # suspect !< down (2500)
        {"rpc_ms": 5000},  # rpc !< client (5000)
    ],
)
def test_timeout_ordering_violations_are_rejected(change):
    data = load_profile("demonstration").model_dump()
    data.update(change)
    config = NodeConfig(**data)
    with pytest.raises(NodeConfigError):
        validate_node_config("metadata-1", config)


def test_missing_and_malformed_config_files_are_rejected(tmp_path):
    with pytest.raises(NodeConfigError):
        load_node_config("metadata-1", tmp_path / "absent.json")
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(NodeConfigError):
        load_node_config("metadata-1", broken)


def test_compose_services_carry_their_own_identity():
    doc = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
    demo = load_profile("demonstration")
    for name, spec in doc["services"].items():
        assert spec["environment"]["DFS_NODE"] == name
        assert spec["environment"]["DFS_CONFIG"] == (
            "/app/config/${DFS_PROFILE:-demonstration}.json"
        )
        assert spec["volumes"] == [f"{name}-data:/data"]
        # every Compose service identity is valid under the default profile
        assert validate_node_config(name, demo) is demo
    # the development start set (docker compose docs) is exactly the dev profile
    dev = load_profile("development")
    assert set(dev.metadata + dev.storage) == {
        "metadata-1", "metadata-2", "metadata-3",
        "storage-1", "storage-2", "storage-3",
    }
