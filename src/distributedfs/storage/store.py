"""Atomic, durable, content-verified local object storage."""
from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import os
from pathlib import Path
from uuid import UUID, uuid4

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.models import MAX_BYTES, Blob, FileKey, StorageAck, Store
from distributedfs.common.protocols import Storage

_OBJECTS_DIR = "objects"


def _object_filename(request_id: UUID, sha256: str) -> str:
    """Return a safe, deterministic filename independent of client filenames."""
    return f"{request_id}-{sha256}.bin"


def _decode_and_verify(blob: Blob) -> bytes:
    """Decode strict standard base64 and verify size and SHA-256 digest."""
    if any(ch.isspace() for ch in blob.content_b64):
        raise OperationError(
            ErrorResponse(code="invalid", detail="base64 payload must not contain whitespace")
        )
    try:
        data = base64.b64decode(blob.content_b64.encode("ascii"), validate=True)
    except (ValueError, binascii.Error, UnicodeEncodeError) as exc:
        raise OperationError(ErrorResponse(code="invalid", detail="invalid base64 payload")) from exc

    if len(data) > MAX_BYTES or len(data) != blob.size:
        raise OperationError(ErrorResponse(code="invalid", detail="decoded byte size mismatch"))

    if hashlib.sha256(data).hexdigest() != blob.sha256:
        raise OperationError(ErrorResponse(code="invalid", detail="sha256 digest mismatch"))

    return data


def _fsync_dir(directory: Path) -> None:
    """Best-effort directory fsync for POSIX durability."""
    if os.name == "nt":
        return
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_atomic_sync(objects_dir: Path, target: Path, data: bytes, expected: FileKey) -> None:
    """Write verified bytes atomically via temp file + fsync + replace."""
    objects_dir.mkdir(parents=True, exist_ok=True)
    if target.exists():
        existing = target.read_bytes()
        if len(existing) == expected.size and hashlib.sha256(existing).hexdigest() == expected.sha256:
            return
        raise OperationError(ErrorResponse(code="corrupt", detail="existing stored object corrupt"))

    tmp_path = objects_dir / f".{target.name}.{uuid4().hex}.tmp"
    try:
        with open(tmp_path, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        _fsync_dir(objects_dir)
    except OSError as exc:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise OperationError(
            ErrorResponse(code="unavailable", detail="storage persistence failed")
        ) from exc


def _read_verified_sync(target: Path, key: FileKey) -> bytes:
    """Read object bytes from disk and verify size and SHA-256."""
    if not target.exists():
        raise OperationError(ErrorResponse(code="missing", detail="object not found"))
    try:
        data = target.read_bytes()
    except OSError as exc:
        raise OperationError(
            ErrorResponse(code="unavailable", detail="storage read failed")
        ) from exc

    if len(data) != key.size or hashlib.sha256(data).hexdigest() != key.sha256:
        raise OperationError(ErrorResponse(code="corrupt", detail="stored object corrupt"))
    return data


class LocalStorage(Storage):
    """Per-node local volume storage implementing the Storage protocol."""

    def __init__(self, node: Store, data_dir: Path) -> None:
        self._node = node
        self._objects_dir = data_dir / _OBJECTS_DIR
        self._locks: dict[tuple[UUID, str], asyncio.Lock] = {}

    def _lock_for(self, request_id: UUID, sha256: str) -> asyncio.Lock:
        key = (request_id, sha256)
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    async def put(self, blob: Blob) -> StorageAck:
        data = _decode_and_verify(blob)
        expected = FileKey(request_id=blob.request_id, sha256=blob.sha256, size=blob.size)
        target = self._objects_dir / _object_filename(blob.request_id, blob.sha256)

        async with self._lock_for(blob.request_id, blob.sha256):
            await asyncio.to_thread(_write_atomic_sync, self._objects_dir, target, data, expected)

        return StorageAck(
            node=self._node,
            request_id=blob.request_id,
            sha256=blob.sha256,
            size=blob.size,
        )

    async def fetch(self, key: FileKey) -> Blob:
        target = self._objects_dir / _object_filename(key.request_id, key.sha256)
        data = await asyncio.to_thread(_read_verified_sync, target, key)
        return Blob(
            request_id=key.request_id,
            sha256=key.sha256,
            size=key.size,
            content_b64=base64.b64encode(data).decode("ascii"),
        )


def build(node: Store, data_dir: Path) -> Storage:
    """Construct a LocalStorage instance for the given storage node and volume."""
    return LocalStorage(node=node, data_dir=data_dir)


def count(data_dir: Path) -> int:
    """Return the number of committed object files in the local storage volume."""
    objects_dir = data_dir / _OBJECTS_DIR
    if not objects_dir.is_dir():
        return 0
    return sum(1 for entry in objects_dir.iterdir() if entry.is_file() and entry.suffix == ".bin")
