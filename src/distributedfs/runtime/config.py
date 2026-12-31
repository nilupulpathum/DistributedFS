"""Startup configuration: profile identity and timeout invariants.

The runtime selects a node with ``DFS_NODE`` and a profile with
``DFS_CONFIG``. A node may only serve under an identity listed in that
profile, and the profile timers must satisfy, in milliseconds::

    heartbeat < election_min < election_max
    heartbeat < suspect < down
    rpc < client

``NodeConfig`` (shared contract) enforces shape and distinct membership;
the ordering and profile-membership checks live here because they are
runtime startup policy, not wire format. Any violation fails closed with
``NodeConfigError`` before the node serves anything.
"""
import os
from collections.abc import Mapping
from pathlib import Path

from pydantic import ValidationError

from distributedfs.common.models import NodeConfig


class NodeConfigError(ValueError):
    """Missing, malformed or inconsistent startup configuration."""


def validate_node_config(node: str | None, config: NodeConfig) -> NodeConfig:
    """Return ``config`` if ``node`` belongs to it and its timers are ordered."""
    members = config.metadata + config.storage
    if not node or node not in members:
        raise NodeConfigError(
            f"node identity {node!r} is not in the selected profile {members!r}"
        )
    if not config.heartbeat_ms < config.election_min_ms < config.election_max_ms:
        raise NodeConfigError(
            "expected heartbeat_ms < election_min_ms < election_max_ms, got "
            f"{config.heartbeat_ms} < {config.election_min_ms} < {config.election_max_ms}"
        )
    if not config.heartbeat_ms < config.suspect_ms < config.down_ms:
        raise NodeConfigError(
            "expected heartbeat_ms < suspect_ms < down_ms, got "
            f"{config.heartbeat_ms} < {config.suspect_ms} < {config.down_ms}"
        )
    if not config.rpc_ms < config.client_ms:
        raise NodeConfigError(
            f"expected rpc_ms < client_ms, got {config.rpc_ms} < {config.client_ms}"
        )
    return config


def load_node_config(node: str | None, config_path: Path) -> NodeConfig:
    """Load and validate the profile at ``config_path`` for ``node``."""
    try:
        raw = Path(config_path).read_bytes()
    except OSError as exc:
        raise NodeConfigError(f"cannot read config {config_path}: {exc}") from exc
    try:
        config = NodeConfig.model_validate_json(raw)
    except ValidationError as exc:
        raise NodeConfigError(f"malformed config {config_path}: {exc}") from exc
    return validate_node_config(node, config)


def load_startup_config(environ: Mapping[str, str] | None = None) -> NodeConfig:
    """Resolve ``DFS_NODE``/``DFS_CONFIG`` from the environment and validate.

    ``environ`` defaults to ``os.environ``; tests inject a plain mapping.
    Missing variables are configuration errors, never silent defaults: the
    Compose files always set both, so absence means a mislaunched process.
    """
    env = os.environ if environ is None else environ
    config_path = env.get("DFS_CONFIG")
    if not config_path:
        raise NodeConfigError("DFS_CONFIG is not set")
    return load_node_config(env.get("DFS_NODE"), Path(config_path))
