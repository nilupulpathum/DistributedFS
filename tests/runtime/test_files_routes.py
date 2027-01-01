"""Loop 5.4 acceptance tests: public /files routes (bare, metadata-only)."""
import hashlib
import uuid
from pathlib import Path
from uuid import UUID

import httpx
import pytest

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import (
    ApplyResult,
    Blob,
    Catalog,
    FileMetadata,
    NodeConfig,
    Upload,
)
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.networking.tracing import current_trace
from distributedfs.runtime.app import build_app
from tests.networking.doubles import FakeClock

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
TRACE = UUID("11111111-1111-4111-8111-111111111111")
DIGEST = hashlib.sha256(b"a").hexdigest()
UPLOAD = Upload(
    request_id=TRACE, filename="a.txt", sha256=DIGEST, size=1, content_b64="YQ==",
)
FILE = FileMetadata(
    request_id=TRACE, filename="a.txt", sha256=DIGEST, size=1,
    replicas=("storage-1", "storage-2"), index=1,
)
BLOB = Blob(request_id=TRACE, sha256=DIGEST, size=1, content_b64="YQ==")


class FakeFiles:
    def __init__(self, outcome="created", list_error=None):
        self.create_calls = []
        self.outcome = outcome
        self._list_error = list_error
        self.trace_seen = None

    async def create(self, upload):
        self.create_calls.append(upload)
        self.trace_seen = current_trace()
        if self.outcome == "created":
            return ApplyResult(request_id=upload.request_id, outcome="created", file=FILE)
        return ApplyResult(
            request_id=upload.request_id, outcome=self.outcome, file=None,
        )

    async def list_files(self):
        self.trace_seen = current_trace()
        if self._list_error:
            raise self._list_error
        other = FILE.model_copy(update={"filename": "b.txt"})
        return Catalog(applied=3, files=(other, FILE))  # deliberately unsorted

    async def download(self, filename):
        if filename != "a.txt":
            raise OperationError(ErrorResponse(code="missing", detail="no such file"))
        return BLOB

    async def repair(self):  # pragma: no cover - not used in this loop
        raise AssertionError("repair is not a public route")


def make_client(node, files):
    app = build_app(
        node, CONFIG, FakeClock(), LocalFaultControl(node, CONFIG), files=files,
    )
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test",
    )


@pytest.mark.asyncio
async def test_post_files_created_binds_supplied_trace():
    files = FakeFiles()
    client = make_client("metadata-1", files)
    response = await client.post(
        "/files", content=UPLOAD.model_dump_json().encode(),
        headers={"X-Trace-Id": str(TRACE), "Content-Type": "application/json"},
    )
    assert response.status_code == 200
    assert ApplyResult.model_validate_json(response.content).outcome == "created"
    assert files.create_calls == [UPLOAD]
    assert files.trace_seen == TRACE


@pytest.mark.asyncio
async def test_post_files_generates_trace_when_absent():
    files = FakeFiles()
    client = make_client("metadata-1", files)
    response = await client.post("/files", content=UPLOAD.model_dump_json().encode())
    assert response.status_code == 200
    assert isinstance(files.trace_seen, uuid.UUID)


@pytest.mark.asyncio
async def test_post_files_conflict_outcome_is_bare_409():
    files = FakeFiles(outcome="name_conflict")
    client = make_client("metadata-1", files)
    response = await client.post("/files", content=UPLOAD.model_dump_json().encode())
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "name_conflict" and "sender" not in body  # bare


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw,status,code",
    [
        (b"not json", 400, "invalid"),
        (
            b'{"request_id":"11111111-1111-4111-8111-111111111111",'
            b'"filename":"a.txt","sha256":"' + b"a" * 64 +
            b'","size":65537,"content_b64":"YQ=="}',
            413, "too_large",
        ),
    ],
)
async def test_post_files_malformed_and_oversized_never_reach_handler(raw, status, code):
    files = FakeFiles()
    client = make_client("metadata-1", files)
    response = await client.post("/files", content=raw)
    assert response.status_code == status
    assert response.json()["code"] == code
    assert files.create_calls == []


@pytest.mark.asyncio
async def test_get_files_sorted_and_download_round_trip():
    files = FakeFiles()
    client = make_client("metadata-1", files)
    listing = await client.get("/files")
    assert listing.status_code == 200
    catalog = Catalog.model_validate_json(listing.content)
    assert [f.filename for f in catalog.files] == ["a.txt", "b.txt"]
    got = await client.get("/files/a.txt")
    assert got.status_code == 200
    assert Blob.model_validate_json(got.content) == BLOB
    missing = await client.get("/files/nope.txt")
    assert missing.status_code == 404
    assert missing.json()["code"] == "missing"


@pytest.mark.asyncio
async def test_files_handler_error_is_bare_mapped_status():
    error = OperationError(ErrorResponse(code="unavailable", detail="no leader"))
    client = make_client("metadata-1", FakeFiles(list_error=error))
    response = await client.get("/files")
    assert response.status_code == 503
    assert response.json()["code"] == "unavailable"


@pytest.mark.asyncio
async def test_public_files_routes_not_registered_on_storage_nodes():
    client = make_client("storage-1", FakeFiles())
    assert (await client.get("/files")).status_code == 404
    assert (await client.post("/files", content=b"{}")).status_code == 404
