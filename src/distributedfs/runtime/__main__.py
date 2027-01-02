"""Docker entry point (Member 3 runtime).

Startup configuration is validated before anything serves (Loop 1.2):
a missing or mismatched DFS_NODE/DFS_CONFIG exits non-zero with a
``configuration error``. With valid configuration, peer factories are
discovered and the assembled node is served (Loop 5.5); until the
``dev`` sync lands those factories on this branch, the deliberate
starter exit fires instead — never a fake-serving process.
"""

import asyncio
import os
from pathlib import Path

import uvicorn

from distributedfs.runtime.assembly import build_runtime, discover_factories, serve
from distributedfs.runtime.config import NodeConfigError, load_startup_config


def main() -> None:
    try:
        config = load_startup_config()
    except NodeConfigError as exc:
        raise SystemExit(f"configuration error: {exc}") from exc
    node = os.environ["DFS_NODE"]  # validated present by load_startup_config
    factories = discover_factories()
    if factories is None:
        raise SystemExit(
            f"{node}: starter only. Node runtime is pending Member 3 "
            "integration. (peer factories unavailable)"
        )
    data_dir = Path(os.environ.get("DFS_DATA_DIR", "/data"))
    storage_count = factories.get("storage_count")
    bundle = build_runtime(
        node, config, data_dir,
        clock=factories["clock_factory"](node, data_dir),
        events=factories["events_factory"](node, data_dir),
        consensus_factory=factories.get("consensus_factory"),
        files_factory=factories.get("files_factory"),
        storage_factory=factories.get("storage_factory"),
        object_count=(lambda: storage_count(data_dir)) if storage_count else None,
    )
    port = int(os.environ.get("DFS_PORT", "8000"))
    server = uvicorn.Server(uvicorn.Config(bundle.app, host="0.0.0.0", port=port))
    asyncio.run(serve(bundle, server=server))


if __name__ == "__main__":
    main()
