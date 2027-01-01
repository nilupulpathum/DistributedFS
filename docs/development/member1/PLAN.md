# Member 1 plan · Time, ordering and clients

Branch `member1`. Loop 1 adds deterministic skewed message-pair fixtures and is locally validated. Preserve [role boundaries](../../OWNERSHIP.md).

**Current increment** — Implement `list` with a validated GET `/files` response and explicit API errors.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `tests/ordering/` | Define skewed send/receive fixtures | Fixed UUID pairs and injected wall/monotonic sources | Complete: known message identity, higher receive logical value and reversed physical pair are independently checked |
| 2a | `src/distributedfs/ordering/` | Student implements local/send `tick()` | `Clock`, temporary volume | Complete: each tick returns a positive larger stamp; concurrent calls return distinct stamps; corruption and failed writes fail closed |
| 2b | `src/distributedfs/ordering/` | Student implements `receive(remote)` | Clock | Complete: lower/equal/higher positive counters return `max(local, remote) + 1`; non-positive remote input fails explicitly |
| 2c | `tests/ordering/` | Verify restart counter durability | Clock, temporary volume | Complete: rebuilding after local and receive stamps returns a stamp greater than the last exposed value |
| 3a | `src/distributedfs/observability/` | Student implements `Events.record(event)` JSONL append | EventRecord, temporary sink | Complete: valid events round-trip as one JSON line each in append order |
| 3b | `src/distributedfs/observability/` | Student implements deterministic `order_events(events)` | EventRecord fixtures | Complete: sort by logical value, break equal values by node ID, ignore wall-clock order |
| 3c | `src/distributedfs/observability/` | Student implements `missing_endpoints(events)` | EventRecord with fixed message IDs | Complete: report surplus endpoints by message ID; ignore local records and complete pairs |
| 3d | `tests/ordering/` | Compare logical order with physical baseline | Skewed paired events and `order_events()` | Complete: wall sorting puts receive first with a negative delta; logical sorting puts send first with a positive delta |
| 4a | `src/distributedfs/client/` | Parse documented CLI commands | `argparse` | Complete: parse `status`, `list`, `upload PATH`, `download FILENAME --output PATH`; reject missing commands or arguments |
| 4b | `src/distributedfs/client/` | Implement `status` | Mock API and ErrorResponse | Complete: GET `/status`; validate and print `ClusterStatus` or report API error/timeout |
| 4c1 | `src/distributedfs/client/` | Build one validated upload request | Mock API, temporary source, fixed UUIDs | Complete: bound source read to 64 KiB + 1, POST contract payload, verify created result and explicit API errors |
| 4c2 | `src/distributedfs/client/` | Follow configured leader hints | Mock API and ErrorResponse | Complete: follow only configured voter IDs; try each voter at most once within the attempt-cycle deadline |
| 4c3 | `src/distributedfs/client/` | Retry an ambiguous upload timeout | Mock API and ErrorResponse | Complete: retry one timeout with the same request ID, trace ID and payload; stop after a second timeout or deadline |
| 4d | `src/distributedfs/client/` | Implement `list` | Mock API and ErrorResponse | GET `/files`; print verified catalog or report API error |
| 4e | `src/distributedfs/client/` | Implement `download` | Mock API, ErrorResponse, temporary output | GET `/files/{filename}`; verify bytes and handle damaged data or unwritable output |
| 5 | `scripts/workload.py` | Drive two writers with a common start barrier | CLI fixture | Both timestamped outcomes retained including read values |
| 6 | `scripts/demo.py` | Collect trace comparison and timing evidence | M3 controls | Repeat E3 with equal workloads and report overhead |

Use one observable change per loop. Split multi-part stages before starting them. For loop 1, intended commit subject is `test: add skewed ordering message fixtures`; the owned test paths are `tests/ordering/conftest.py` and `tests/ordering/test_fixtures.py`. The boundary case is a receive event with earlier wall time but later logical value. Use doubles until peers integrate.

Loops 2a–2c are validated. Loop 2a is committed and pushed as `04e3319 feat: implement local Lamport ticks`. The required public factory is `ordering.build_clock(node, data_dir)`.

For loop 2b, intended commit subject is `feat: implement Lamport receive updates`. Tests begin from a local counter of 2 and independently cover lower (1), equal (2), and higher (7) remote values, plus non-positive rejection.

Loop 2b's intended subject is `feat: implement Lamport receive updates`; its four focused cases pass. Loop 2c reconstructs the clock using the same data directory and verifies that the next stamp is not reused.

Loop 2c is validated with intended subject `test: verify Lamport counter restart durability`. Rebuild the factory against the same temporary data directory after both a local tick and a receive update.

Loop 2c is locally validated. Next, loop 3a tests a single `Events.record(event)` append into an injected temporary sink; trace reconstruction is deferred to 3b.

Loop 3a is validated with intended commit subject `feat: append structured event records`. The test appends two typed EventRecord values, parses each JSONL line back to the original model, and checks call order.

Loop 3b is validated with intended subject `feat: order events by Lamport stamp`. Missing endpoints and physical-baseline comparison are separated into loops 3c and 3d.

Loop 3c tests message-ID pairing and reports surplus send or receive endpoints. Loop 3d compares logical order against a skewed physical-time baseline.

Loop 3c acceptance test: include one complete pair, a duplicate send for that ID, a send-only ID, a receive-only ID and a local event with no message ID. Match endpoints one-to-one and return only surplus or unmatched message endpoints. Intended commit subject: `feat: detect incomplete message pairs`.

Loop 3d is validated with intended subject `test: compare logical and wall trace order`. The paired fixture has a negative receive-minus-send wall delta, but `order_events()` keeps send before receive with a positive logical delta.

Loop 4a is validated with intended subject `feat: parse client commands`. Loop 4b is validated with intended subject `feat: add status CLI command`, using the existing GET `/status` interface. Upload is split into 4c1 request construction, 4c2 configured leader hints and 4c3 timeout retry.

Loop 4c2 is validated with intended subject `feat: follow configured upload leader hints`. Loop 4c3 adds one bounded timeout retry; next is loop 4d, `list`.

**Initial dependency strategy** — Use a fake wall and monotonic source, fixed UUIDs, a temporary event sink and HTTPX MockTransport returning a leader hint, timeout and committed result.

**Validation** — `python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/ordering/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
