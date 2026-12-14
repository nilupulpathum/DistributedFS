# Member 4 plan · Storage replication and consistency

Branch `member4`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Specify temporary-volume tests for a valid object, a wrong digest and a repeated put.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/storage/` | Specify valid, corrupt and repeated put fixtures | Temporary volume | Verify key, size and digest for expected result |
| 2 | `src/distributedfs/storage/` | Build safe durable local writes and verified fetch in separate loops | Blob and StorageAck | No positive ack for invalid content, identical retry safe |
| 3 | `src/distributedfs/replication/` | Student implements placement and distinct receipt checks | Scripted peers | Duplicate or wrong receipt rejected, two valid stores permit submission |
| 4 | `src/distributedfs/replication/` | Coordinate submission, retries and conflict mapping | Fake Consensus | Only applied creation yields success, orphan remains hidden |
| 5 | `src/distributedfs/replication/` | Add listing and verified download fallback | Frozen catalog | Corrupt first copy skipped, all bad fail visibly |
| 6 | `src/distributedfs/replication/` | Student implements repair of missing and damaged copies | Recovery callback and verified source | Third copy restored, no change to committed metadata |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Use temporary directories per store, a scripted transport with missing and duplicate receipts and a stub Consensus returning frozen Catalog and ApplyResult fixtures. Never simulate a real election.

**Validation** — `python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/replication/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
