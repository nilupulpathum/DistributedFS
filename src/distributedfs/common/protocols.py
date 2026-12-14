"""Structural interfaces only. Consumers inject concrete implementations."""
from typing import Protocol, TypeVar
from uuid import UUID

from .messages import (
    AppendEntriesRequest, AppendEntriesResponse, LogEntry, RequestVoteRequest,
    RequestVoteResponse,
)
from .models import (
    ApplyResult, Blob, Catalog, ClusterStatus, Contract, CreateFileCommand,
    EventRecord, FaultRule, FileKey, Filename, NodeHealth, NodeId, StorageAck,
    Upload,
)

T = TypeVar("T", bound=Contract)


class Clock(Protocol):
    def tick(self) -> int: ...
    def receive(self, remote: int) -> int: ...


class Events(Protocol):
    def record(self, event: EventRecord) -> None: ...


class Transport(Protocol):
    async def post(self, peer: NodeId, path: str, body: Contract,
                   response: type[T], trace_id: UUID) -> T: ...


class RaftRPC(Protocol):
    async def vote(self, request: RequestVoteRequest) -> RequestVoteResponse: ...
    async def append(self, request: AppendEntriesRequest) -> AppendEntriesResponse: ...


class Consensus(Protocol):
    async def submit(self, command: CreateFileCommand) -> ApplyResult: ...
    async def read(self) -> Catalog: ...


class StateMachine(Protocol):
    def apply(self, entry: LogEntry) -> ApplyResult | None: ...
    def snapshot(self) -> Catalog: ...


class HealthMonitor(Protocol):
    def observe(self, peer: NodeId, now_ns: int) -> None: ...
    def evaluate(self, now_ns: int) -> tuple[NodeHealth, ...]: ...


class FaultControl(Protocol):
    def install(self, rule: FaultRule) -> None: ...
    def clear(self) -> None: ...


class Recovery(Protocol):
    async def rejoin(self) -> None: ...


class Storage(Protocol):
    async def put(self, blob: Blob) -> StorageAck: ...
    async def fetch(self, key: FileKey) -> Blob: ...


class Files(Protocol):
    async def create(self, upload: Upload) -> ApplyResult: ...
    async def download(self, filename: Filename) -> Blob: ...
    async def list_files(self) -> Catalog: ...
    async def repair(self) -> None: ...


class Status(Protocol):
    def current(self) -> ClusterStatus: ...
