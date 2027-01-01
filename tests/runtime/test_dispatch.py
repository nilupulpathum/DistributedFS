"""Loop 5.3 acceptance tests: internal raft/storage envelope dispatch."""
import hashlib
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import (
    AppendEntriesRequest,
    AppendEntriesResponse,
    MessageEnvelope,
    RequestVoteRequest,
    RequestVoteResponse,
)
from distributedfs.common.models import Blob, FileKey, NodeConfig, StorageAck
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.runtime.app import build_app
from tests.networking.doubles import FakeClock

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
TRACE = UUID("11111111-1111-4111-8111-111111111111")
DIGEST = hashlib.sha256(b"a").hexdigest()
BLOB = Blob(request_id=TRACE, sha256=DIGEST, size=1, content_b64="YQ==")
KEY = FileKey(request_id=TRACE, sha256=DIGEST, size=1)


class FakeRaft:
    def __init__(self, error=None):
        self.vote_calls = []
        self.append_calls = []
        self._error = error

    async def vote(self, request):
        self.vote_calls.append(request)
        if self._error:
            raise self._error
        return RequestVoteResponse(term=request.term, granted=True)

    async def append(self, request):
        self.append_calls.append(request)
        return AppendEntriesResponse(term=request.term, success=True, match_index=0)


class FakeStorage:
    def __init__(self, ack_node="storage-1", fetch_blob=None):
        self.put_calls = []
        self.fetch_calls = []
        self._ack_node = ack_node
        self._fetch_blob = fetch_blob or BLOB

    async def put(self, blob):
        self.put_calls.append(blob)
        return StorageAck(
            node=self._ack_node, request_id=blob.request_id,
            sha256=blob.sha256, size=blob.size,
        )

    async def fetch(self, key):
        self.fetch_calls.append(key)
        return self._fetch_blob


def envelope(sender, body):
    return MessageEnvelope[type(body)](
        sender=sender, trace_id=TRACE, message_id=uuid4(), logical=3, body=body,
    ).model_dump_json().encode()


def make_client(node, *, raft=None, storage=None):
    app = build_app(
        node, CONFIG, FakeClock(), LocalFaultControl(node, CONFIG),
        raft=raft, storage=storage,
    )
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test",
    )


VOTE = RequestVoteRequest(term=2, candidate="metadata-2", last_index=0, last_term=0)


@pytest.mark.asyncio
async def test_vote_dispatch_happy_path_and_role_gating():
    raft = FakeRaft()
    client = make_client("metadata-1", raft=raft)
    response = await client.post(
        "/internal/raft/request-vote", content=envelope("metadata-2", VOTE),
    )
    assert response.status_code == 200
    reply = MessageEnvelope[RequestVoteResponse].model_validate_json(response.content)
    assert reply.sender == "metadata-1" and reply.trace_id == TRACE
    assert reply.body.granted is True and reply.body.term == 2
    assert raft.vote_calls == [VOTE]
    # storage routes are not registered on metadata nodes
    assert (await client.post("/internal/storage/put", content=b"{}")).status_code == 404


@pytest.mark.asyncio
async def test_vote_candidate_mismatch_rejected_without_dispatch():
    raft = FakeRaft()
    client = make_client("metadata-1", raft=raft)
    mismatched = RequestVoteRequest(
        term=2, candidate="metadata-3", last_index=0, last_term=0,
    )
    response = await client.post(
        "/internal/raft/request-vote", content=envelope("metadata-2", mismatched),
    )
    assert response.status_code == 400
    assert response.json()["body"]["code"] == "invalid"
    assert raft.vote_calls == []


@pytest.mark.asyncio
async def test_append_leader_mismatch_rejected_without_dispatch():
    raft = FakeRaft()
    client = make_client("metadata-1", raft=raft)
    mismatched = AppendEntriesRequest(
        term=2, leader="metadata-3", prev_index=0, prev_term=0,
        entries=(), leader_commit=0,
    )
    response = await client.post(
        "/internal/raft/append-entries", content=envelope("metadata-2", mismatched),
    )
    assert response.status_code == 400
    assert raft.append_calls == []


@pytest.mark.asyncio
async def test_handler_operation_error_maps_to_enveloped_status():
    error = OperationError(ErrorResponse(code="unavailable", detail="no quorum"))
    client = make_client("metadata-1", raft=FakeRaft(error=error))
    response = await client.post(
        "/internal/raft/request-vote", content=envelope("metadata-2", VOTE),
    )
    assert response.status_code == 503
    body = response.json()["body"]
    assert body["code"] == "unavailable" and body["detail"] == "no quorum"


@pytest.mark.asyncio
async def test_storage_put_fetch_happy_and_role_gating():
    storage = FakeStorage()
    client = make_client("storage-1", storage=storage)
    put = await client.post(
        "/internal/storage/put", content=envelope("metadata-1", BLOB),
    )
    assert put.status_code == 200
    ack = MessageEnvelope[StorageAck].model_validate_json(put.content)
    assert ack.body.node == "storage-1"
    fetch = await client.post(
        "/internal/storage/fetch", content=envelope("metadata-1", KEY),
    )
    assert fetch.status_code == 200
    assert MessageEnvelope[Blob].model_validate_json(fetch.content).body == BLOB
    # raft routes are not registered on storage nodes
    assert (await client.post("/internal/raft/request-vote", content=b"{}")).status_code == 404


@pytest.mark.asyncio
async def test_storage_wrong_ack_node_is_corrupt():
    client = make_client("storage-1", storage=FakeStorage(ack_node="storage-2"))
    response = await client.post(
        "/internal/storage/put", content=envelope("metadata-1", BLOB),
    )
    assert response.status_code == 502
    assert response.json()["body"]["code"] == "corrupt"


@pytest.mark.asyncio
async def test_storage_mismatched_blob_is_corrupt():
    wrong = Blob(request_id=TRACE, sha256="b" * 64, size=1, content_b64="YQ==")
    client = make_client("storage-1", storage=FakeStorage(fetch_blob=wrong))
    response = await client.post(
        "/internal/storage/fetch", content=envelope("metadata-1", KEY),
    )
    assert response.status_code == 502
    assert response.json()["body"]["code"] == "corrupt"
