"""Loop 5.5 acceptance tests: runtime assembly + serving (injected factories)."""
import asyncio
from pathlib import Path

import httpx
import pytest
import uvicorn

from distributedfs.common.models import NodeConfig
from distributedfs.runtime.assembly import build_runtime, serve
from tests.networking.doubles import FakeClock, FakeEvents
from tests.runtime.test_dispatch import FakeRaft, FakeStorage
from tests.runtime.test_files_routes import UPLOAD, FakeFiles

ROOT = Path(__file__).resolve().parents[2]
CONFIG = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
DATA = ROOT / "evidence" / "test-data"  # factories are fakes; nothing written


class FakeConsensusFactory:
    def __init__(self):
        self.calls = []
        self.started = asyncio.Event()
        self.cancelled = False
        self.rpc = FakeRaft()

    def __call__(self, node, config, data_dir, transport):
        self.calls.append((node, config, data_dir, transport))

        async def run():
            self.started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                self.cancelled = True
                raise

        progress = lambda: ("leader", 2, node, 4, 4)  # noqa: E731
        return self.rpc, object(), run, progress


@pytest.fixture
def voter_bundle(tmp_path):
    consensus = FakeConsensusFactory()
    files = FakeFiles()
    seen = {}

    def files_factory(node, config, transport, consensus_obj):
        seen["args"] = (node, config, transport, consensus_obj)
        return files

    bundle = build_runtime(
        "metadata-1", CONFIG, tmp_path,
        clock=FakeClock(start=9), events=FakeEvents(),
        consensus_factory=consensus, files_factory=files_factory,
    )
    return bundle, consensus, files, seen


async def get(client, path):
    return await client.get(path)


@pytest.mark.asyncio
async def test_voter_bundle_wires_factories_and_routes(voter_bundle):
    bundle, consensus, files, seen = voter_bundle
    node, config, transport, consensus_obj = seen["args"]
    assert node == "metadata-1" and transport is bundle.transport
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=bundle.app), base_url="http://test",
    )
    status = await client.get("/status")
    assert status.status_code == 200
    body = status.json()
    assert body["role"] == "leader" and body["commit"] == 4 and body["logical"] == 9
    created = await client.post("/files", content=UPLOAD.model_dump_json().encode())
    assert created.status_code == 200
    await bundle.aclose()


@pytest.mark.asyncio
async def test_storage_bundle_wires_count_and_storage_route(tmp_path):
    storage = FakeStorage()

    def storage_factory(node, data_dir):
        return storage

    bundle = build_runtime(
        "storage-1", CONFIG, tmp_path,
        clock=FakeClock(), events=FakeEvents(),
        storage_factory=storage_factory, object_count=lambda: 7,
    )
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=bundle.app), base_url="http://test",
    )
    status = (await client.get("/status")).json()
    assert status["role"] == "storage" and status["objects"] == 7
    assert (await client.get("/files")).status_code == 404
    await bundle.aclose()


@pytest.mark.asyncio
async def test_start_and_aclose_manage_consensus_task(voter_bundle):
    bundle, consensus, _files, _seen = voter_bundle
    await bundle.start()
    await asyncio.wait_for(consensus.started.wait(), timeout=2)
    await bundle.aclose()
    assert consensus.cancelled is True
    await bundle.aclose()  # idempotent


@pytest.mark.asyncio
async def test_serve_answers_status_over_real_tcp(voter_bundle):
    bundle, _consensus, _files, _seen = voter_bundle
    server = uvicorn.Server(uvicorn.Config(
        bundle.app, host="127.0.0.1", port=0, log_level="warning",
    ))
    task = asyncio.create_task(serve(bundle, server=server))
    try:
        for _ in range(100):
            if server.started:
                break
            await asyncio.sleep(0.02)
        assert server.started
        port = server.servers[0].sockets[0].getsockname()[1]
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as client:
            response = await client.get("/status")
        assert response.status_code == 200
        assert response.json()["role"] == "leader"
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, timeout=5)
