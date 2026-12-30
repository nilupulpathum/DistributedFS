# Member 1 plan · Time, ordering and clients

Branch `member1`. Loop 1 adds deterministic skewed message-pair fixtures and is locally validated. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Reconstruct ordered traces from EventRecord pairs, break logical ties by node ID, flag missing endpoints, and compare the physical-time baseline. Keep client history work separate.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `tests/ordering/` | Define skewed send/receive fixtures | Fixed UUID pairs and injected wall/monotonic sources | Complete: known message identity, higher receive logical value and reversed physical pair are independently checked |
| 2a | `src/distributedfs/ordering/` | Student implements local/send `tick()` | `Clock`, temporary volume | Complete: each tick returns a positive larger stamp; concurrent calls return distinct stamps; corruption and failed writes fail closed |
| 2b | `src/distributedfs/ordering/` | Student implements `receive(remote)` | Clock | Complete: lower/equal/higher positive counters return `max(local, remote) + 1`; non-positive remote input fails explicitly |
| 2c | `tests/ordering/` | Verify restart counter durability | Clock, temporary volume | Complete: rebuilding after local and receive stamps returns a stamp greater than the last exposed value |
| 3a | `src/distributedfs/observability/` | Student implements `Events.record(event)` JSONL append | EventRecord, temporary sink | Complete: valid events round-trip as one JSON line each in append order |
| 3b | `src/distributedfs/observability/` | Reconstruct and compare ordered traces | EventRecord, synthetic pairs | Tie by node ID, flag missing pairs, compare skewed baseline |
| 4 | `src/distributedfs/client/` | Build CLI parsing, then each command separately | Mock API and ErrorResponse | Leader hints bounded, same UUID on retry, verified output and errors |
| 5 | `scripts/workload.py` | Drive two writers with a common start barrier | CLI fixture | Both timestamped outcomes retained including read values |
| 6 | `scripts/demo.py` | Collect trace comparison and timing evidence | M3 controls | Repeat E3 with equal workloads and report overhead |

Use one observable change per loop. Split multi-part stages before starting them. For loop 1, intended commit subject is `test: add skewed ordering message fixtures`; the owned test paths are `tests/ordering/conftest.py` and `tests/ordering/test_fixtures.py`. The boundary case is a receive event with earlier wall time but later logical value. Use doubles until peers integrate.

Loops 2a and 2b are validated. Loop 2a is committed and pushed as `04e3319 feat: implement local Lamport ticks`. The required public factory is `ordering.build_clock(node, data_dir)`. Loop 2c checks restart durability separately.

For loop 2b, intended commit subject is `feat: implement Lamport receive updates`. Tests begin from a local counter of 2 and independently cover lower (1), equal (2), and higher (7) remote values, plus non-positive rejection.

Loop 2b's intended subject is `feat: implement Lamport receive updates`; its four focused cases pass. Loop 2c reconstructs the clock using the same data directory and verifies that the next stamp is not reused.

Loop 2c is validated with intended subject `test: verify Lamport counter restart durability`. Rebuild the factory against the same temporary data directory after both a local tick and a receive update.

Loop 2c is locally validated. Next, loop 3a tests a single `Events.record(event)` append into an injected temporary sink; trace reconstruction is deferred to 3b.

Loop 3a is validated with intended commit subject `feat: append structured event records`. The test appends two typed EventRecord values, parses each JSONL line back to the original model, and checks call order.

Next, loop 3b reconstructs ordered traces from paired EventRecord values, ties by node ID, detects missing endpoints and compares physical-time order under skew.

**Initial dependency strategy** — Use a fake wall and monotonic source, fixed UUIDs, a temporary event sink and HTTPX MockTransport returning a leader hint, timeout and committed result.

**Validation** — `python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/ordering/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
