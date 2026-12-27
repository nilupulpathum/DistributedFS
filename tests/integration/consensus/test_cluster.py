"""Integrated three-voter behaviour through real built services.

The transport double delivers vote and append calls to the target service in
process and can partition nodes. Envelope sender checks belong to M3's real
transport and are not simulated here.
"""

import asyncio
import hashlib
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import suppress
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio

from distributedfs.common.errors import ErrorResponse, OperationError
from distributedfs.common.messages import AppendEntriesRequest, RequestVoteRequest
from distributedfs.common.models import CreateFileCommand, NodeConfig, Voter
from distributedfs.consensus import build
from distributedfs.consensus.service import ConsensusService, Progress

pytestmark = pytest.mark.asyncio
ROOT = Path(__file__).resolve().parents[3]
BASE = NodeConfig.model_validate_json((ROOT / "config/development.json").read_bytes())
FAST = BASE.model_copy(
    update={"heartbeat_ms": 25, "election_min_ms": 200, "election_max_ms": 300}
)
DEMO_BASE = NodeConfig.model_validate_json((ROOT / "config/demonstration.json").read_bytes())
FAST5 = DEMO_BASE.model_copy(
    update={"heartbeat_ms": 25, "election_min_ms": 200, "election_max_ms": 300}
)
NODES = FAST.metadata


def command(number: int, filename: str) -> CreateFileCommand:
    return CreateFileCommand(
        request_id=UUID(int=number),
        filename=filename,
        size=1,
        sha256=hashlib.sha256(b"a").hexdigest(),
        replicas=("storage-1", "storage-2"),
    )


class LocalTransport:
    """Route peer calls to the registered service unless partitioned."""

    def __init__(self, node: Voter, cluster: "Cluster") -> None:
        self._node = node
        self._cluster = cluster

    async def post(
        self, peer: Voter, path: str, body: object, response: type, trace_id: UUID
    ) -> object:
        if (self._node, peer) in self._cluster.blocked:
            raise OperationError(ErrorResponse(code="timeout", detail="partitioned"))
        target = self._cluster.services[peer]
        if path.endswith("request-vote"):
            assert isinstance(body, RequestVoteRequest)
            return await target.vote(body)
        assert isinstance(body, AppendEntriesRequest)
        return await target.append(body)


class Cluster:
    def __init__(self, root: Path, config: NodeConfig = FAST) -> None:
        self._root = root
        self._config = config
        self._nodes = config.metadata
        self.services: dict[Voter, ConsensusService] = {}
        self._run_fns: dict[Voter, Callable[[], Awaitable[None]]] = {}
        self._progress_fns: dict[Voter, Callable[[], Progress]] = {}
        self._tasks: dict[Voter, asyncio.Task[None]] = {}
        self.blocked: set[tuple[Voter, Voter]] = set()
        self.alive: set[Voter] = set()

    def build_node(self, node: Voter) -> None:
        transport = LocalTransport(node, self)
        service, _, run, progress = build(
            node=node, config=self._config, data_dir=self._root / node, transport=transport
        )
        self.services[node] = service
        self._run_fns[node] = run
        self._progress_fns[node] = progress
        self.alive.add(node)

    def start(self, node: Voter) -> None:
        self._tasks[node] = asyncio.create_task(self._run_fns[node]())

    def start_all(self) -> None:
        for node in self._nodes:
            self.start(node)

    async def stop(self, node: Voter) -> None:
        self.alive.discard(node)
        task = self._tasks.pop(node, None)
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def close(self) -> None:
        for node in list(self.alive):
            await self.stop(node)

    def progress(self, node: Voter) -> Progress:
        return self._progress_fns[node]()

    def leaders(self) -> list[Voter]:
        return [node for node in self.alive if self.progress(node)[0] == "leader"]

    def partition(self, *groups: tuple[Voter, ...]) -> None:
        group_of = {
            node: index for index, group in enumerate(groups) for node in group
        }
        for source, source_group in group_of.items():
            for target, target_group in group_of.items():
                if source_group != target_group:
                    self.blocked.add((source, target))

    def heal(self) -> None:
        self.blocked.clear()

    async def wait_for(self, predicate: Callable[[], bool], description: str) -> None:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if predicate():
                return
            await asyncio.sleep(0.01)
        raise AssertionError(f"timed out waiting for {description}")

    async def wait_leader(self, exclude: frozenset[Voter] = frozenset()) -> Voter:
        await self.wait_for(
            lambda: [n for n in self.leaders() if n not in exclude], "a leader"
        )
        return [n for n in self.leaders() if n not in exclude][0]

    def current_leader(self) -> Voter | None:
        leaders = self.leaders()
        if not leaders:
            return None
        return max(leaders, key=lambda n: self.progress(n)[1])

    async def submit(self, item: CreateFileCommand) -> object:
        """Submit through the highest-term leader, retrying leadership changes."""
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            leader = self.current_leader()
            if leader is not None:
                try:
                    return await self.services[leader].submit(item)
                except OperationError as error:
                    if error.error.code not in ("not_leader", "no_quorum", "timeout", "unavailable"):
                        raise
            await asyncio.sleep(0.02)
        raise AssertionError(
            f"timed out submitting { {n: self.progress(n) for n in self._nodes} }"
        )

    async def read(self) -> object:
        """Read through the highest-term leader, retrying leadership changes."""
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            leader = self.current_leader()
            if leader is not None:
                try:
                    return await self.services[leader].read()
                except OperationError as error:
                    if error.error.code not in ("not_leader", "no_quorum", "timeout", "unavailable"):
                        raise
            await asyncio.sleep(0.02)
        raise AssertionError("timed out reading through any leader")


@pytest_asyncio.fixture
async def cluster(tmp_path: Path) -> AsyncIterator[Cluster]:
    net = Cluster(tmp_path)
    for node in NODES:
        net.build_node(node)
    net.start_all()
    try:
        yield net
    finally:
        await net.close()


async def test_unique_leader_write_survives_replacement_and_healing(cluster: Cluster) -> None:
    await cluster.wait_leader()
    result = await cluster.submit(command(1, "a.txt"))
    assert result.outcome == "created"
    await cluster.wait_for(lambda: len(cluster.leaders()) == 1, "one settled leader")
    leader = cluster.leaders()[0]
    first_term = cluster.progress(leader)[1]
    for node in NODES:
        await cluster.wait_for(
            lambda n=node: cluster.progress(n)[4] == cluster.progress(leader)[4],
            f"{node} applying the committed write",
        )

    # Crash the leader: partition it away, then stop its run loop.
    cluster.partition((leader,), tuple(n for n in NODES if n != leader))
    await cluster.stop(leader)

    replacement = await cluster.wait_leader(exclude=frozenset({leader}))
    assert replacement != leader
    assert cluster.progress(replacement)[1] > first_term

    catalog = await cluster.read()
    assert [item.filename for item in catalog.files] == ["a.txt"]

    second = await cluster.submit(command(2, "b.txt"))
    assert second.outcome == "created"

    # Restart the crashed node on the same data and let it catch up.
    cluster.heal()
    cluster.build_node(leader)
    cluster.start(leader)
    await cluster.wait_for(
        lambda: cluster.progress(leader)[4] == cluster.progress(replacement)[4],
        "restarted node catching up",
    )
    assert cluster.progress(leader)[0] == "follower"
    assert cluster.progress(leader)[1] == cluster.progress(replacement)[1]

    catalog = await cluster.read()
    assert [item.filename for item in catalog.files] == ["a.txt", "b.txt"]


async def test_isolated_old_leader_cannot_serve_reads(cluster: Cluster) -> None:
    await cluster.wait_leader()
    await cluster.submit(command(1, "a.txt"))
    await cluster.wait_for(lambda: len(cluster.leaders()) == 1, "one settled leader")
    leader = cluster.leaders()[0]
    others = tuple(n for n in NODES if n != leader)

    cluster.partition((leader,), others)
    await cluster.wait_for(
        lambda: any(
            cluster.progress(n)[0] == "leader"
            and cluster.progress(n)[1] > cluster.progress(leader)[1]
            for n in others
        ),
        "a replacement leader in a higher term",
    )
    replacement = next(
        n
        for n in others
        if cluster.progress(n)[0] == "leader"
        and cluster.progress(n)[1] > cluster.progress(leader)[1]
    )
    result = await cluster.submit(command(2, "b.txt"))
    assert result.outcome == "created"

    # The isolated leader has had no majority confirmation since the partition.
    with pytest.raises(OperationError) as error:
        await cluster.services[leader].read()
    assert error.value.error.code == "no_quorum"

    cluster.heal()
    await cluster.wait_for(
        lambda: cluster.progress(leader)[0] == "follower"
        and cluster.progress(leader)[1] == cluster.progress(replacement)[1],
        "old leader stepping down after healing",
    )
    with pytest.raises(OperationError) as error:
        await cluster.services[leader].read()
    assert error.value.error.code == "not_leader"


@pytest_asyncio.fixture
async def demo_cluster(tmp_path: Path) -> AsyncIterator[Cluster]:
    net = Cluster(tmp_path, FAST5)
    for node in FAST5.metadata:
        net.build_node(node)
    net.start_all()
    try:
        yield net
    finally:
        await net.close()


async def test_five_voters_commit_with_a_majority_of_three(demo_cluster: Cluster) -> None:
    net = demo_cluster
    await net.wait_leader()
    result = await net.submit(command(1, "a.txt"))
    assert result.outcome == "created"
    await net.wait_for(lambda: len(net.leaders()) == 1, "one settled leader")
    leader = net.leaders()[0]
    first_term = net.progress(leader)[1]
    for node in FAST5.metadata:
        await net.wait_for(
            lambda n=node: net.progress(n)[4] == net.progress(leader)[4],
            f"{node} applying the committed write",
        )

    # Lose two of five: isolate the leader and crash one follower. The
    # remaining three voters are exactly a majority and must elect and commit.
    crashed = next(n for n in FAST5.metadata if n != leader)
    others = tuple(n for n in FAST5.metadata if n != leader)
    net.partition((leader,), others)
    await net.stop(crashed)

    await net.wait_for(
        lambda: any(
            net.progress(n)[0] == "leader" and net.progress(n)[1] > first_term
            for n in FAST5.metadata
            if n not in (leader, crashed)
        ),
        "a replacement leader elected by the remaining three",
    )
    replacement = next(
        n
        for n in FAST5.metadata
        if n not in (leader, crashed)
        and net.progress(n)[0] == "leader"
        and net.progress(n)[1] > first_term
    )
    second = await net.submit(command(2, "b.txt"))
    assert second.outcome == "created"

    with pytest.raises(OperationError) as error:
        await net.services[leader].read()
    assert error.value.error.code == "no_quorum"

    # Heal and restart the crashed voter on its old data; everyone converges.
    net.heal()
    net.build_node(crashed)
    net.start(crashed)
    await net.wait_for(
        lambda: net.progress(crashed)[4] == net.progress(replacement)[4],
        "crashed voter catching up",
    )
    await net.wait_for(
        lambda: net.progress(leader)[0] == "follower"
        and net.progress(leader)[1] == net.progress(replacement)[1],
        "isolated leader stepping down after healing",
    )

    catalog = await net.read()
    assert [item.filename for item in catalog.files] == ["a.txt", "b.txt"]
