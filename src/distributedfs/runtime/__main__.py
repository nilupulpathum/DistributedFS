"""Docker entry point (Member 3 runtime).

Startup configuration is validated before anything serves: a missing or
mismatched DFS_NODE/DFS_CONFIG exits non-zero with a ``configuration
error``. Only after validation passes does the deliberate starter exit
fire, until the real node services are assembled (Stage 5).
"""

import os

from distributedfs.runtime.config import NodeConfigError, load_startup_config

if __name__ == "__main__":
    try:
        load_startup_config()
    except NodeConfigError as exc:
        raise SystemExit(f"configuration error: {exc}") from exc
    raise SystemExit(
        f"{os.getenv('DFS_NODE', 'unknown')}: starter only. "
        "Node runtime is pending Member 3 integration."
    )
