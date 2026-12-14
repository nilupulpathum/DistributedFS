# Member 4 plan · Storage replication and consistency

Branch `member4`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../OWNERSHIP.md).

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

**Validation** — `python -m pytest -q tests/contracts tests/storage tests/replication`. Add focused tests before claiming implementation.

## Progress journal

No member implementation or test results yet. Append one entry per increment with date, loop, work, actual tests, results, blockers, integration notes and next task. Include the previous commit hash and push decision in the next entry so a commit never needs its own future hash. Verify the latest hash via `git log -1 --oneline`.
