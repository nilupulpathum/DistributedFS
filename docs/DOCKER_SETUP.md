# Docker setup

Use Docker Engine with Compose v2 and Linux containers, or Docker Desktop running Linux containers. Git and available loopback ports 8001–8005 and 8101–8103 are required. Python 3.12 runs in the image. Host Python 3.12 is useful for editing, the eventual CLI and demo controls. Run from the repository root.

## Starter checks

```bash
docker compose version
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q
```

All services share the same teaching image, which includes tests and development dependencies. Rebuild after editing because source is copied. The run command replaces the pending entry point. **Starting services now intentionally exits with a starter message.** No API listens yet. If Docker is unavailable, use the host checks for contract work only.

### Host checks for contributors

```bash
python -m venv .venv
```

Activate using `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. If activation is restricted, invoke the environment's Python directly.

```bash
python -m pip install -r requirements-dev.txt -e .
python -m pip check
python -m pytest -q
```

Run Git-based ownership and repository checks from the host clone. The Docker build intentionally excludes Git history and planning documents. The project metadata declares package ranges. requirements.txt pins runtime and requirements-dev.txt pins the full teaching environment including tests and Ruff. Change these together after approval.

## After member implementation

Full demonstration in a fresh terminal with DFS_PROFILE unset:

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail 30
docker compose stop metadata-1
docker compose start metadata-1
docker compose down
```

For development, first stop the full project. Set `$env:DFS_PROFILE = "development"` in PowerShell or `export DFS_PROFILE=development` in Bash. Select exactly these services and a distinct project name:

```bash
docker compose -p dfsdev up --build -d metadata-1 metadata-2 metadata-3 storage-1 storage-2 storage-3
docker compose -p dfsdev ps
docker compose -p dfsdev down
```

Clear with `Remove-Item Env:DFS_PROFILE` in PowerShell or `unset DFS_PROFILE` in Bash. Do not switch membership on the same volumes. Both projects use the same host ports and cannot run together. Regular down preserves named volumes. Never remove volumes for a recovery demonstration. For independent trials use new filenames and UUIDs or a distinct project name with untouched volumes.

The Docker network uses service DNS and port 8000. Host clients use localhost mappings in compose.yaml. Keep admin routes local. Inspect logs if a node exits, check for port collisions, verify DFS_NODE belongs to its configured profile and confirm each /data mount is unique. In the starter, exit is expected.
