"""Temporary-volume specification tests for local storage put and fetch."""
import base64
import hashlib
from pathlib import Path
from uuid import UUID

import pytest

from distributedfs import storage
from distributedfs.common.errors import OperationError
from distributedfs.common.models import MAX_BYTES, Blob, FileKey, StorageAck

pytestmark = pytest.mark.skipif(
    not hasattr(storage, "build"),
    reason="storage implementation is not available yet",
)

REQ_ID_1 = UUID("11111111-1111-4111-8111-111111111111")
REQ_ID_2 = UUID("22222222-2222-4222-8222-222222222222")
REQ_ID_3 = UUID("33333333-3333-4333-8333-333333333333")


def make_blob(
    data: bytes,
    *,
    request_id: UUID = REQ_ID_1,
    sha256: str | None = None,
    size: int | None = None,
    content_b64: str | None = None,
) -> Blob:
    """Construct a Blob fixture with optional intentional corruption."""
    return Blob(
        request_id=request_id,
        sha256=sha256 if sha256 is not None else hashlib.sha256(data).hexdigest(),
        size=size if size is not None else len(data),
        content_b64=content_b64 if content_b64 is not None else base64.b64encode(data).decode("ascii"),
    )


def key_for(blob: Blob) -> FileKey:
    """Extract the immutable FileKey from a Blob."""
    return FileKey(request_id=blob.request_id, sha256=blob.sha256, size=blob.size)


@pytest.mark.asyncio
async def test_put_and_fetch_valid_blob(tmp_path: Path) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    blob = make_blob(b"hello distributedfs", request_id=REQ_ID_1)

    ack = await store.put(blob)

    assert ack == StorageAck(
        node="storage-1",
        request_id=blob.request_id,
        sha256=blob.sha256,
        size=blob.size,
    )
    assert storage.count(tmp_path) == 1

    fetched = await store.fetch(key_for(blob))
    assert fetched == blob
    assert base64.b64decode(fetched.content_b64, validate=True) == b"hello distributedfs"


@pytest.mark.asyncio
@pytest.mark.parametrize("payload,req_id", [(b"", REQ_ID_1), (b"x" * MAX_BYTES, REQ_ID_2)])
async def test_put_empty_and_max_size_blobs(tmp_path: Path, payload: bytes, req_id: UUID) -> None:
    store = storage.build(node="storage-2", data_dir=tmp_path)
    blob = make_blob(payload, request_id=req_id)

    ack = await store.put(blob)

    assert ack.node == "storage-2"
    assert ack.size == len(payload)
    assert ack.sha256 == blob.sha256
    assert storage.count(tmp_path) == 1
    assert await store.fetch(key_for(blob)) == blob


@pytest.mark.asyncio
async def test_put_wrong_digest_rejected(tmp_path: Path) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    bad_blob = make_blob(b"actual bytes", sha256="0" * 64)

    with pytest.raises(OperationError) as exc_info:
        await store.put(bad_blob)

    assert exc_info.value.error.code == "invalid"
    assert storage.count(tmp_path) == 0


@pytest.mark.asyncio
async def test_put_wrong_size_rejected(tmp_path: Path) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    data = b"five!"
    bad_blob = make_blob(data, size=len(data) + 1)

    with pytest.raises(OperationError) as exc_info:
        await store.put(bad_blob)

    assert exc_info.value.error.code == "invalid"
    assert storage.count(tmp_path) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_b64", ["not-valid-base64!", "YQ==\n", "Y Q=="])
async def test_put_invalid_base64_rejected(tmp_path: Path, bad_b64: str) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    bad_blob = make_blob(b"a", content_b64=bad_b64)

    with pytest.raises(OperationError) as exc_info:
        await store.put(bad_blob)

    assert exc_info.value.error.code == "invalid"
    assert storage.count(tmp_path) == 0


@pytest.mark.asyncio
async def test_put_repeated_identical_blob_is_idempotent(tmp_path: Path) -> None:
    store = storage.build(node="storage-3", data_dir=tmp_path)
    blob = make_blob(b"idempotent payload", request_id=REQ_ID_3)

    first_ack = await store.put(blob)
    second_ack = await store.put(blob)

    assert first_ack == second_ack
    assert first_ack.node == "storage-3"
    assert storage.count(tmp_path) == 1
    assert await store.fetch(key_for(blob)) == blob


@pytest.mark.asyncio
async def test_fetch_missing_key_raises_missing(tmp_path: Path) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    missing_key = FileKey(request_id=REQ_ID_1, sha256=hashlib.sha256(b"absent").hexdigest(), size=6)

    with pytest.raises(OperationError) as exc_info:
        await store.fetch(missing_key)

    assert exc_info.value.error.code == "missing"


@pytest.mark.asyncio
async def test_fetch_corrupt_disk_bytes_raises_corrupt(tmp_path: Path) -> None:
    store = storage.build(node="storage-1", data_dir=tmp_path)
    blob = make_blob(b"verified content", request_id=REQ_ID_1)
    await store.put(blob)

    stored_path = tmp_path / "objects" / f"{blob.request_id}-{blob.sha256}.bin"
    stored_path.write_bytes(b"corrupt! content")

    with pytest.raises(OperationError) as exc_info:
        await store.fetch(key_for(blob))

    assert exc_info.value.error.code == "corrupt"


@pytest.mark.asyncio
async def test_fetch_truncated_disk_bytes_raises_corrupt(tmp_path: Path) -> None:
    store = storage.build(node="storage-2", data_dir=tmp_path)
    blob = make_blob(b"full payload bytes", request_id=REQ_ID_2)
    await store.put(blob)

    stored_path = tmp_path / "objects" / f"{blob.request_id}-{blob.sha256}.bin"
    stored_path.write_bytes(b"full")

    with pytest.raises(OperationError) as exc_info:
        await store.fetch(key_for(blob))

    assert exc_info.value.error.code == "corrupt"


@pytest.mark.asyncio
async def test_fetch_size_mismatch_in_key_raises_corrupt(tmp_path: Path) -> None:
    store = storage.build(node="storage-2", data_dir=tmp_path)
    blob = make_blob(b"exact bytes", request_id=REQ_ID_2)
    await store.put(blob)

    wrong_size_key = FileKey(request_id=blob.request_id, sha256=blob.sha256, size=blob.size + 1)
    with pytest.raises(OperationError) as exc_info:
        await store.fetch(wrong_size_key)

    assert exc_info.value.error.code == "corrupt"


@pytest.mark.asyncio
async def test_put_retry_detects_corrupt_existing_object(tmp_path: Path) -> None:
    store = storage.build(node="storage-3", data_dir=tmp_path)
    blob = make_blob(b"original bytes", request_id=REQ_ID_3)
    await store.put(blob)

    stored_path = tmp_path / "objects" / f"{blob.request_id}-{blob.sha256}.bin"
    stored_path.write_bytes(b"tampered bytes")

    with pytest.raises(OperationError) as exc_info:
        await store.put(blob)

    assert exc_info.value.error.code == "corrupt"
