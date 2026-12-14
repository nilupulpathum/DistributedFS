"""Shape checks only. No simulated agreement, timing, detection or file replication."""
import importlib
import pkgutil
from pathlib import Path
from uuid import UUID

import pytest
import yaml
from pydantic import ValidationError

import distributedfs
from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, LogEntry, MessageEnvelope
from distributedfs.common.models import CreateFileCommand, NodeConfig, Upload

ROOT = Path(__file__).resolve().parents[2]
ID = UUID("11111111-1111-4111-8111-111111111111")
INFO = dict(request_id=ID, filename="notes.txt", sha256="a" * 64, size=1)
STORES = ("storage-1", "storage-2")


def test_import_packages():
    for module in pkgutil.walk_packages(distributedfs.__path__, "distributedfs."):
        importlib.import_module(module.name)


@pytest.mark.parametrize("profile,count", [("development", 3), ("demonstration", 5)])
def test_config(profile, count):
    config = NodeConfig.model_validate_json((ROOT / f"config/{profile}.json").read_bytes())
    assert config.metadata == tuple(f"metadata-{i+1}" for i in range(count))
    assert config.storage == ("storage-1", "storage-2", "storage-3")
    assert config.heartbeat_ms < config.election_min_ms < config.election_max_ms
    assert config.heartbeat_ms < config.suspect_ms < config.down_ms
    assert config.rpc_ms < config.client_ms


def test_compose_services():
    doc = yaml.safe_load((ROOT / "compose.yaml").read_text())
    cfg = NodeConfig.model_validate_json((ROOT / "config/demonstration.json").read_bytes())
    assert set(doc["services"]) == set(cfg.metadata + cfg.storage)
    assert set(doc["volumes"]) == {n + "-data" for n in doc["services"]}
    for name, spec in doc["services"].items():
        port = (8000 if name in cfg.metadata else 8100) + int(name[-1])
        assert spec["ports"] == [f"127.0.0.1:{port}:8000"]
        assert spec["environment"]["DFS_NODE"] == name
        assert spec["environment"]["DFS_CONFIG"] == "/app/config/${DFS_PROFILE:-demonstration}.json"
        assert spec["volumes"] == [f"{name}-data:/data"]
        assert spec["networks"] == ["cluster"]


def test_append_round_trip_no_file_bytes():
    command = CreateFileCommand(**INFO, replicas=STORES)
    entry = LogEntry(index=1, term=1, command=command)
    body = AppendEntriesRequest(term=1, leader="metadata-1", prev_index=0,
                                prev_term=0, entries=(entry,), leader_commit=0)
    model = MessageEnvelope[AppendEntriesRequest]
    wire = model(sender="metadata-1", trace_id=ID, message_id=ID, logical=1, body=body)
    encoded = wire.model_dump_json()
    assert "content_b64" not in encoded
    assert model.model_validate_json(encoded) == wire


@pytest.mark.parametrize("change", [
    {"replicas": STORES[:1]}, {"replicas": STORES[:1] * 2},
    {"replicas": ("metadata-1", "storage-2")}, {"content_b64": "YQ=="},
    {"filename": "../escape"}, {"sha256": "bad"}, {"size": 65537}, {"size": -1},
])
def test_invalid_command(change):
    with pytest.raises(ValidationError):
        CreateFileCommand(**({**INFO, "replicas": STORES} | change))


@pytest.mark.parametrize("size", [0, 65536])
def test_file_size_bounds(size):
    assert Upload(**(INFO | {"size": size}), content_b64="").size == size


def test_error_contract():
    error = ErrorResponse(code="not_leader", detail="retry", leader="metadata-3")
    assert OperationError(error).error == error
    with pytest.raises(ValidationError):
        ErrorResponse(code="success", detail="unexpected")
