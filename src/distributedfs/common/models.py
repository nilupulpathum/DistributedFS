"""Immutable cross-owner DTOs. Domain decisions belong in member packages."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_BYTES = 65_536
NodeId = Annotated[str, StringConstraints(pattern=r"^(metadata-[1-5]|storage-[1-3])$")]
Voter = Annotated[str, StringConstraints(pattern=r"^metadata-[1-5]$")]
Store = Annotated[str, StringConstraints(pattern=r"^storage-[1-3]$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Filename = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")]
Index = Annotated[int, Field(ge=0)]
Positive = Annotated[int, Field(ge=1)]
Health = Literal["ALIVE", "SUSPECTED", "DOWN", "RECOVERING"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class NodeConfig(Contract):
    metadata: tuple[Voter, ...] = Field(min_length=3, max_length=5)
    storage: tuple[Store, Store, Store]
    heartbeat_ms: Positive
    election_min_ms: Positive
    election_max_ms: Positive
    suspect_ms: Positive
    down_ms: Positive
    rpc_ms: Positive
    client_ms: Positive

    @field_validator("metadata", "storage")
    @classmethod
    def distinct_members(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) not in (3, 5) or len(set(value)) != len(value):
            raise ValueError("Expected three or five distinct node IDs")
        return value


class FileKey(Contract):
    request_id: UUID
    sha256: Digest
    size: int = Field(ge=0, le=MAX_BYTES)


class FileInfo(FileKey):
    filename: Filename


class Blob(FileKey):
    content_b64: str = Field(max_length=87_384)


class Upload(FileInfo):
    content_b64: str = Field(max_length=87_384)


class StorageAck(FileKey):
    node: Store


class CreateFileCommand(FileInfo):
    replicas: tuple[Store, ...] = Field(min_length=2, max_length=3)

    @field_validator("replicas")
    @classmethod
    def distinct_locations(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("Duplicate storage ID")
        return value


class FileMetadata(CreateFileCommand):
    index: Positive


class ApplyResult(Contract):
    request_id: UUID
    outcome: Literal["created", "name_conflict", "id_reused"]
    file: FileMetadata | None


class Catalog(Contract):
    applied: Index
    files: tuple[FileMetadata, ...]


class EventRecord(Contract):
    node: NodeId
    trace_id: UUID
    message_id: UUID | None
    kind: Literal["local", "send", "receive"]
    action: str
    logical: Positive
    wall: AwareDatetime
    monotonic_ns: Index


class NodeHealth(Contract):
    node: NodeId
    state: Health


class ClusterStatus(Contract):
    node: NodeId
    role: Literal["leader", "candidate", "follower", "storage"]
    term: Index | None
    leader: Voter | None
    commit: Index | None
    applied: Index | None
    logical: Index
    peers: tuple[NodeHealth, ...]
    objects: Index | None


class FaultRule(Contract):
    kind: Literal["delay", "drop", "partition", "skew"]
    peers: tuple[NodeId, ...] = ()
    milliseconds: int = Field(default=0, ge=-60_000, le=60_000)
