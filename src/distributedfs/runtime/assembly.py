"""Node assembly and serving (Member 3, Loop 5.5).

``build_runtime`` composes one node's pieces from injected factories
(M1 clock/events, M2 consensus, M4 storage/files) and M3's own
transport/faults/monitor/status/recovery/app. Peer factories are
optional *as values* — routes whose handler is absent simply are not
registered — so assembly is fully testable with doubles before the
``dev`` sync lands the real implementations. The bundle owns the
consensus background task and the HTTP client it created:
``start()`` launches consensus, ``aclose()`` cancels it and closes
the client (idempotent). ``serve`` runs uvicorn and always closes
the bundle on exit.
"""
import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI

from distributedfs.common.models import NodeConfig, NodeId
from distributedfs.common.protocols import (
    Clock,
    Consensus,
    Events,
    Files,
    RaftRPC,
    Storage,
    Transport,
)
from distributedfs.fault_tolerance.faults import LocalFaultControl
from distributedfs.fault_tolerance.health import HealthMonitor
from distributedfs.fault_tolerance.recovery import LocalRecovery, Progress
from distributedfs.networking.transport import build_transport
from distributedfs.runtime.app import build_app
from distributedfs.runtime.config import validate_node_config
from distributedfs.runtime.status import LocalStatus

ConsensusFactory = Callable[
    [NodeId, NodeConfig, Path, Transport],
    tuple[RaftRPC, Consensus, Callable[[], Awaitable[None]], Progress],
]
FilesFactory = Callable[[NodeId, NodeConfig, Transport, Consensus], Files]
StorageFactory = Callable[[NodeId, Path], Storage]


@dataclass
class RuntimeBundle:
    app: FastAPI
    transport: Transport
    faults: LocalFaultControl
    monitor: HealthMonitor
    status: LocalStatus
    recovery: LocalRecovery | None
    _run_consensus: Callable[[], Awaitable[None]] | None = field(default=None, repr=False)
    _http_client: httpx.AsyncClient | None = field(default=None, repr=False)
    _task: asyncio.Task[None] | None = field(default=None, repr=False)

    async def start(self) -> None:
        if self._run_consensus is not None and self._task is None:
            self._task = asyncio.create_task(self._run_consensus())

    async def aclose(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        if self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None


def _clock_value(clock: Clock) -> int:
    """Current Lamport value without advancing it.

    The Clock protocol has no getter; test doubles expose ``value`` and
    M1's implementation exposes ``_counter``. Reading either avoids a
    status call mutating the clock. A shared-protocol getter is the
    proper long-term fix (contract-change process, M1 steward).
    """
    for attr in ("value", "_counter", "counter"):
        value = getattr(clock, attr, None)
        if isinstance(value, int):
            return value
    return 0


def build_runtime(
    node: NodeId,
    config: NodeConfig,
    data_dir: Path,
    *,
    clock: Clock,
    events: Events,
    consensus_factory: ConsensusFactory | None = None,
    files_factory: FilesFactory | None = None,
    storage_factory: StorageFactory | None = None,
    object_count: Callable[[], int] | None = None,
) -> RuntimeBundle:
    """Compose one node; performs no network or consensus I/O itself."""
    validate_node_config(node, config)
    faults = LocalFaultControl(node, config)
    http_client = httpx.AsyncClient()
    transport = build_transport(
        node, config, clock, events, faults, http_client=http_client,
    )
    monitor = HealthMonitor(node, config)
    is_storage = node in config.storage

    rpc: RaftRPC | None = None
    run_consensus = None
    progress: Progress | None = None
    files_obj: Files | None = None
    storage_obj: Storage | None = None
    if not is_storage and consensus_factory is not None:
        rpc, consensus_obj, run_consensus, progress = consensus_factory(
            node, config, Path(data_dir), transport,
        )
        if files_factory is not None:
            files_obj = files_factory(node, config, transport, consensus_obj)
    if is_storage and storage_factory is not None:
        storage_obj = storage_factory(node, Path(data_dir))

    status = LocalStatus(
        node, config, monitor=monitor, progress=progress,
        logical=lambda: _clock_value(clock),
        object_count=object_count if is_storage else None,
    )
    recovery = LocalRecovery(progress, files_obj) if progress is not None else None
    app = build_app(
        node, config, clock, faults, status=status,
        raft=rpc, storage=storage_obj, files=files_obj,
    )
    return RuntimeBundle(
        app=app, transport=transport, faults=faults, monitor=monitor,
        status=status, recovery=recovery, _run_consensus=run_consensus,
        _http_client=http_client,
    )


async def serve(bundle: RuntimeBundle, server: uvicorn.Server | None = None) -> None:
    """Run the bundle's app; consensus task and client close on exit."""
    await bundle.start()
    srv = server or uvicorn.Server(uvicorn.Config(bundle.app, host="0.0.0.0", port=8000))
    try:
        await srv.serve()
    finally:
        await bundle.aclose()


def discover_factories() -> dict | None:
    """Import peer factories if present; ``None`` until M1 lands here.

    M1 clock/events are required to assemble a node; M2/M4 factories
    are optional (their routes stay unregistered until supplied).
    """
    try:
        from distributedfs.ordering import build_clock
        from distributedfs.observability import build_events
    except ImportError:
        return None
    factories: dict = {"clock_factory": build_clock, "events_factory": build_events}
    try:
        from distributedfs.consensus import build as consensus_build

        factories["consensus_factory"] = consensus_build
    except ImportError:
        pass
    try:
        from distributedfs.replication import build as files_build

        factories["files_factory"] = files_build
    except ImportError:
        pass
    try:
        from distributedfs.storage import build as storage_build
        from distributedfs.storage import count as storage_count

        factories["storage_factory"] = storage_build
        factories["storage_count"] = storage_count
    except ImportError:
        pass
    return factories
