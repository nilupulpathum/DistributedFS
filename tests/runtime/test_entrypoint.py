"""Loop 1.2: the runtime entry point fails closed before serving.

``load_startup_config`` resolves DFS_NODE/DFS_CONFIG from the environment;
``python -m distributedfs.runtime`` must surface a NodeConfigError as a
non-zero exit without reaching the deliberate starter exit, and must reach
that starter exit only after validation passes.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from distributedfs.runtime.config import load_startup_config, NodeConfigError

ROOT = Path(__file__).resolve().parents[2]
DEMO = str(ROOT / "config" / "demonstration.json")
DEV = str(ROOT / "config" / "development.json")


def test_startup_env_missing_identity_or_config_is_rejected():
    with pytest.raises(NodeConfigError):
        load_startup_config({})
    with pytest.raises(NodeConfigError):
        load_startup_config({"DFS_CONFIG": DEMO})
    with pytest.raises(NodeConfigError):
        load_startup_config({"DFS_NODE": "metadata-1"})


def test_startup_env_valid_profile_is_accepted():
    config = load_startup_config({"DFS_NODE": "metadata-1", "DFS_CONFIG": DEMO})
    assert config.metadata[0] == "metadata-1"
    config = load_startup_config({"DFS_NODE": "storage-3", "DFS_CONFIG": DEV})
    assert config.storage[-1] == "storage-3"


def test_startup_env_mismatched_identity_is_rejected():
    with pytest.raises(NodeConfigError):
        load_startup_config({"DFS_NODE": "metadata-4", "DFS_CONFIG": DEV})


def run_entrypoint(env_overrides: dict[str, str]) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("DFS_NODE", "DFS_CONFIG")}
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-m", "distributedfs.runtime"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30,
    )


def test_entrypoint_rejects_missing_configuration_before_starter_exit():
    result = run_entrypoint({})
    assert result.returncode != 0
    assert "configuration error" in (result.stdout + result.stderr)
    assert "starter only" not in (result.stdout + result.stderr)


def test_entrypoint_rejects_profile_mismatch_before_starter_exit():
    result = run_entrypoint({"DFS_NODE": "metadata-4", "DFS_CONFIG": DEV})
    assert result.returncode != 0
    assert "configuration error" in (result.stdout + result.stderr)
    assert "starter only" not in (result.stdout + result.stderr)


def test_entrypoint_reaches_starter_exit_only_after_validation_passes():
    result = run_entrypoint({"DFS_NODE": "metadata-2", "DFS_CONFIG": DEMO})
    output = result.stdout + result.stderr
    assert "starter only" in output
    assert "configuration error" not in output
