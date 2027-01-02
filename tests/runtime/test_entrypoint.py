"""Loop 1.2: the runtime entry point fails closed before serving.

``load_startup_config`` resolves DFS_NODE/DFS_CONFIG from the environment;
``python -m distributedfs.runtime`` must surface a NodeConfigError as a
non-zero exit without reaching the deliberate starter exit, and must reach
that starter exit only after validation passes.
"""
import httpx
import os
import socket
import subprocess
import sys
import time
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


def test_entrypoint_serves_status_after_validation_passes(tmp_path):
    """Post-sync (Loop 5.6): valid config starts a real node server."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k not in ("DFS_NODE", "DFS_CONFIG")}
    env.update({
        "DFS_NODE": "metadata-2", "DFS_CONFIG": DEMO,
        "DFS_DATA_DIR": str(tmp_path), "DFS_PORT": str(port),
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "distributedfs.runtime"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.time() + 15
        status = None
        while time.time() < deadline:
            try:
                response = httpx.get(f"http://127.0.0.1:{port}/status", timeout=1)
                if response.status_code == 200:
                    status = response.json()
                    break
            except httpx.HTTPError:
                pass
            if proc.poll() is not None:
                break
            time.sleep(0.1)
        assert status is not None, "server did not answer /status in time"
        assert status["node"] == "metadata-2"
        assert status["role"] in ("follower", "candidate", "leader")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
