# Member 1 plan · Time, ordering and clients

Branch `member1`. Loop 1 adds deterministic skewed message-pair fixtures and is locally validated. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Student-authored `Clock.receive(remote)` with focused lower, equal and higher remote-counter tests. Restart durability remains a separate loop.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `tests/ordering/` | Define skewed send/receive fixtures | Fixed UUID pairs and injected wall/monotonic sources | Complete: known message identity, higher receive logical value and reversed physical pair are independently checked |
| 2a | `src/distributedfs/ordering/` | Student implements local/send `tick()` | `Clock`, temporary volume | Complete: each tick returns a positive larger stamp; concurrent calls return distinct stamps; corruption and failed writes fail closed |
| 2b | `src/distributedfs/ordering/` | Student implements `receive(remote)` | Clock | Receiving a larger remote counter advances past it; equal/smaller values still advance locally |
| 2c | `src/distributedfs/ordering/` | Verify restart counter durability | Clock, temporary volume | Rebuilding on the same data directory never reuses a stamp |
| 3 | `src/distributedfs/observability/` | Record JSONL and reconstruct ordered traces | EventRecord, synthetic pairs | Tie by node ID, flag missing pairs, compare skewed baseline |
| 4 | `src/distributedfs/client/` | Build CLI parsing, then each command separately | Mock API and ErrorResponse | Leader hints bounded, same UUID on retry, verified output and errors |
| 5 | `scripts/workload.py` | Drive two writers with a common start barrier | CLI fixture | Both timestamped outcomes retained including read values |
| 6 | `scripts/demo.py` | Collect trace comparison and timing evidence | M3 controls | Repeat E3 with equal workloads and report overhead |

Use one observable change per loop. Split multi-part stages before starting them. For loop 1, intended commit subject is `test: add skewed ordering message fixtures`; the owned test paths are `tests/ordering/conftest.py` and `tests/ordering/test_fixtures.py`. The boundary case is a receive event with earlier wall time but later logical value. Use doubles until peers integrate.

Loop 2a is validated with intended commit subject `feat: implement local Lamport ticks`. The required public factory is `ordering.build_clock(node, data_dir)`. Loop 2b next covers receive semantics only; loop 2c checks restart durability separately.

**Initial dependency strategy** — Use a fake wall and monotonic source, fixed UUIDs, a temporary event sink and HTTPX MockTransport returning a leader hint, timeout and committed result.

**Validation** — `python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/ordering/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
