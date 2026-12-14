"""Docker entry point reserved for Member 3."""

import os

if __name__ == "__main__":
    raise SystemExit(
        f"{os.getenv('DFS_NODE', 'unknown')}: starter only. "
        "Node runtime is pending Member 3 integration."
    )
