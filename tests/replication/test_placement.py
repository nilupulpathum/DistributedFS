"""Scripted-peer tests for replica placement and distinct receipt verification."""
from __future__ import annotations

import base64
import hashlib
from uuid import UUID

import pytest

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import Blob, Contract, NodeConfig, NodeId, StorageAck
from distributedfs.replication.placement import stage_blob

TRACE_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
REQ_ID = UUID("11111111-1111-4111-8111-111111111111")
WRONG_REQ_ID = UUID("99999999-9999-4999-8999-999999999999")


def make_config() -> NodeConfig:
    return NodeConfig(
        metadata=("metadata-1", "metadata-2", "metadata-3"),
        storage=("storage-1", "storage-2", "storage-3"),
        heartbeat_ms=100,
        election_min_ms=300,
        election_max_ms=600,
        suspect_ms=400,
        down_ms=1000,
        rpc_ms=250,
        client_ms=1500,
    )


def make_blob(data: bytes = b"replica-bytes") -> Blob:
    return Blob(
        request_id=REQ_ID,
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
        content_b64=base64.b64encode(data).decode("ascii"),
    )


class ScriptedTransport:
    """Test double returning scripted StorageAcks or OperationErrors per peer."""

    def __init__(self, responses: dict[NodeId, StorageAck | OperationError]) -> None:
        self.responses = responses
        self.calls: list[tuple[NodeId, str, UUID]] = []

    async def post(
        self,
        peer: NodeId,
        path: str,
        body: Contract,
        response: type[Contract],
        trace_id: UUID,
    ) -> Contract:
        self.calls.append((peer, path, trace_id))
        outcome = self.responses[peer]
        if isinstance(outcome, OperationError):
            raise outcome
        return outcome


@pytest.mark.asyncio
async def test_stage_all_three_succeed_returns_sorted_replicas() -> None:
    cfg = make_config()
    blob = make_blob()
    transport = ScriptedTransport(
        {
            store: StorageAck(
                node=store,
                request_id=blob.request_id,
                sha256=blob.sha256,
                size=blob.size,
            )
            for store in cfg.storage
        }
    )

    replicas = await stage_blob(cfg, transport, blob, TRACE_ID)

    assert replicas == ("storage-1", "storage-2", "storage-3")
    assert {peer for peer, _, _ in transport.calls} == {"storage-1", "storage-2", "storage-3"}
    assert all(path == "/internal/storage/put" and tid == TRACE_ID for _, path, tid in transport.calls)


@pytest.mark.asyncio
async def test_stage_two_succeed_one_fails_returns_two_replicas() -> None:
    cfg = make_config()
    blob = make_blob()
    transport = ScriptedTransport(
        {
            "storage-1": StorageAck(
                node="storage-1", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
            "storage-2": OperationError(ErrorResponse(code="unavailable", detail="store down")),
            "storage-3": StorageAck(
                node="storage-3", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
        }
    )

    replicas = await stage_blob(cfg, transport, blob, TRACE_ID)

    assert replicas == ("storage-1", "storage-3")


@pytest.mark.asyncio
async def test_stage_only_one_valid_raises_insufficient_replicas() -> None:
    cfg = make_config()
    blob = make_blob()
    transport = ScriptedTransport(
        {
            "storage-1": StorageAck(
                node="storage-1", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
            "storage-2": OperationError(ErrorResponse(code="timeout", detail="timed out")),
            "storage-3": OperationError(ErrorResponse(code="unavailable", detail="down")),
        }
    )

    with pytest.raises(OperationError) as exc_info:
        await stage_blob(cfg, transport, blob, TRACE_ID)

    assert exc_info.value.error.code == "insufficient_replicas"


@pytest.mark.asyncio
async def test_stage_rejects_wrong_or_duplicate_sender_node_in_ack() -> None:
    cfg = make_config()
    blob = make_blob()
    # storage-2 claims to be storage-1 (wrong sender + duplicate identity); storage-3 is down.
    transport = ScriptedTransport(
        {
            "storage-1": StorageAck(
                node="storage-1", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
            "storage-2": StorageAck(
                node="storage-1", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
            "storage-3": OperationError(ErrorResponse(code="unavailable", detail="down")),
        }
    )

    with pytest.raises(OperationError) as exc_info:
        await stage_blob(cfg, transport, blob, TRACE_ID)

    assert exc_info.value.error.code == "insufficient_replicas"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_fields",
    [
        {"request_id": WRONG_REQ_ID},
        {"sha256": "0" * 64},
        {"size": 0},
    ],
)
async def test_stage_rejects_mismatched_ack_fields(bad_fields: dict[str, object]) -> None:
    cfg = make_config()
    blob = make_blob()
    bad_ack_data = {
        "node": "storage-2",
        "request_id": blob.request_id,
        "sha256": blob.sha256,
        "size": blob.size,
        **bad_fields,
    }
    transport = ScriptedTransport(
        {
            "storage-1": StorageAck(
                node="storage-1", request_id=blob.request_id, sha256=blob.sha256, size=blob.size
            ),
            "storage-2": StorageAck(**bad_ack_data),
            "storage-3": OperationError(ErrorResponse(code="unavailable", detail="down")),
        }
    )

    with pytest.raises(OperationError) as exc_info:
        await stage_blob(cfg, transport, blob, TRACE_ID)

    assert exc_info.value.error.code == "insufficient_replicas"
