# Member 4 plan · Storage replication and consistency

Branch `member4`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Loop 5: Implement `Files.create(upload)` in `src/distributedfs/replication/` coordinating validation, `stage_blob`, `Consensus.submit`, and conflict mapping (`name_conflict` / `id_reused` -> 409).

| Loop | Stage | Area | Objective | Dependency | Test and exit condition | Status |
|---|---|---|---|---|---|---|
| 1 | 1 | `tests/storage/` | Specify valid, corrupt, boundary (0 B / 64 KiB), and repeated put fixtures | Temporary volume | 9 failing spec tests (`test_storage.py`) + 16 contract tests pass; Ruff clean | Done |
| 2 | 2 | `src/distributedfs/storage/` | Implement `storage.build`, `storage.count`, and atomic durable `Storage.put` | `Blob`, `StorageAck` | 25 tests pass (`test_storage.py` + contracts); no positive ack for invalid content; identical retry safe | Done |
| 3 | 2 | `src/distributedfs/storage/`, `tests/storage/` | Verify `Storage.fetch` missing/corrupt detection with explicit fault tests | `FileKey`, `Blob` | 30 tests pass; missing/tampered bytes raise `OperationError(missing/corrupt)` | Done |
| 4 | 3 | `src/distributedfs/replication/` | Student implements placement and distinct receipt checks | Scripted peers | 37 tests pass; duplicate/wrong receipt rejected; `< 2` valid stores -> `insufficient_replicas` | Done |
| 5 | 4 | `src/distributedfs/replication/` | Coordinate `Files.create`, retries, and conflict mapping | Fake `Consensus` | Only `created` yields success; `name_conflict`/`id_reused` -> 409; orphan hidden | Next |
| 6 | 5 | `src/distributedfs/replication/` | Add `Files.list_files` and verified `Files.download` fallback | Frozen `Catalog` | Corrupt first copy skipped; all bad fail visibly | Pending |
| 7 | 6 | `src/distributedfs/replication/` | Student implements `Files.repair` of missing and damaged copies | Recovery callback, verified source | Third copy restored; no change to committed metadata | Pending |
| 8 | 6 | `tests/integration/replication/` | Add real-peer integration tests for E0, E5, and E6 | Peer services | Receipts, conflicts, and repair verified across stores | Pending |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Use temporary directories per store, a scripted transport with missing and duplicate receipts and a stub Consensus returning frozen Catalog and ApplyResult fixtures. Never simulate a real election.

**Validation** — `python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/replication/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
