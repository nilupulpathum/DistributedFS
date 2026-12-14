# Member 3 plan · Fault tolerance and Docker runtime

Branch `member3`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../OWNERSHIP.md).

**Next increment** — Test identity, profile and timeout configuration against the actual Compose service names.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/runtime/` | Check profile, identity and timeout invariants | NodeConfig, Compose | Reject missing or mismatched identity before serving |
| 2 | `src/distributedfs/networking/` | Build one envelope exchange, then error and deadline paths | Clock and events doubles | Requests and replies traced, timeouts bounded |
| 3 | `src/distributedfs/fault_tolerance/` | Student implements suspicion states and rejoin gates incrementally | Controllable time and fake progress | One missed heartbeat does not declare permanent failure |
| 4 | `scripts/faults.py` | Add delay, drop, partition, skew and clear in separate loops | Transport gates, admin handlers | Cross edges blocked both ways, clear restores communication |
| 5 | `scripts/cluster.py` | Wire lifecycle and service factories incrementally | Docker and peer exports | Profiles start in distinct projects and preserve per-node volumes |
| 6 | `tests/integration/` | Exercise failure and rejoin across real containers | Reviewed services | E1, E2, E4 and E7 retain timing evidence |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Inject a deterministic monotonic source, stub Clock and Events, scripted RaftRPC progress, a Files.repair double and mock HTTP responses. Use temporary paths, never a shared data volume.

**Validation** — `python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration`. Add focused tests before claiming implementation.

## Progress journal

No member implementation or test results yet. Append one entry per increment with date, loop, work, actual tests, results, blockers, integration notes and next task. Include the previous commit hash and push decision in the next entry so a commit never needs its own future hash. Verify the latest hash via `git log -1 --oneline`.
