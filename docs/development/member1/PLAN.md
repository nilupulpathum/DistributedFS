# Member 1 plan · Time, ordering and clients

Branch `member1`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Define message-pair fixtures with physical inversions and an injectable clock.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/ordering/` | Define skewed send/receive fixtures | Fixed UUID pairs | Known causal edges and a reversed physical pair are independently checkable |
| 2 | `src/distributedfs/ordering/` | Student implements local and send ticks, then receive and restart persistence in separate loops | Clock, temporary volume | Receive from a larger counter advances past it, restart never reuses a stamp |
| 3 | `src/distributedfs/observability/` | Record JSONL and reconstruct ordered traces | EventRecord, synthetic pairs | Tie by node ID, flag missing pairs, compare skewed baseline |
| 4 | `src/distributedfs/client/` | Build CLI parsing, then each command separately | Mock API and ErrorResponse | Leader hints bounded, same UUID on retry, verified output and errors |
| 5 | `scripts/workload.py` | Drive two writers with a common start barrier | CLI fixture | Both timestamped outcomes retained including read values |
| 6 | `scripts/demo.py` | Collect trace comparison and timing evidence | M3 controls | Repeat E3 with equal workloads and report overhead |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Use a fake wall and monotonic source, fixed UUIDs, a temporary event sink and HTTPX MockTransport returning a leader hint, timeout and committed result.

**Validation** — `python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/ordering/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
