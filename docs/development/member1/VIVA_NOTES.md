# Member 1 · Viva practice

**Starting questions** — Why does a smaller Lamport value fail to prove causation? How do you break ties? Why use a monotonic timer for durations? Avoid subtracting timers from different nodes.

## Loop 1 — skewed message-pair fixtures

**Questions and student answers (2026-12-28)**

1. **Why can receive wall time be earlier than send wall time?** The hosts' wall clocks may have different offsets; a sender clock sufficiently ahead of the receiver can make its later receive observation numerically smaller. Message delivery determines physical causality, not wall timestamp order.
2. **What does a shared message ID establish?** It correlates the send and receive endpoints and supports trace pairing or missing-receive detection. It does not order unrelated events or replace logical clocks and causal edges.
3. **Why not subtract monotonic readings from different nodes?** Monotonic clocks have host-local, unrelated origins. Their cross-host difference is not elapsed network time; duration measurement must use a valid local interval or a protocol with paired observations.

**Feedback:** Correct. The invariant is to correlate endpoints by message ID, preserve send-before-receive through causal/logical ordering, and treat wall times as potentially inverted observations. Monotonic values are suitable for durations only within one host. The tests establish the fixture's expected case, not production clock correctness.

**Understanding confirmation:** Student confirmed understanding before records were updated. No uncertainty remains for this increment.

## Loop 2a — local/send Clock.tick

**Questions and student answers (2026-12-29)**

1. **Why persist before returning a stamp?** Returning it promises the node will not reuse the value. A crash after return but before save could restart from an older count and issue a duplicate. A failed persist must raise `OperationError` without advancing the in-memory counter.
2. **What does the lock guarantee?** `threading.Lock` serializes read/increment/persist for concurrent calls on one Clock instance. The test does not establish safety across separate instances or processes sharing the same directory.
3. **Why fail closed on malformed saved state?** Resetting to zero could reuse an already-issued stamp and break Lamport ordering. `OperationError` makes corruption visible instead of silently issuing unsafe values.

**Feedback:** Correct. The implementation tests establish per-instance thread safety and error behavior for malformed state and a simulated write failure. They do not establish cross-process locking or restart durability; restart remains a separate planned loop.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 2c — counter restart durability

**Questions and student answers (2026-12-29)**

1. **Why rebuild with the same data directory?** The old instance already has its counter in memory. A new instance forces `_load()` to recover the value from the persisted file.
2. **What does the receive-derived restart test establish?** It verifies that a receive counter is persisted and that reconstruction returns a later stamp. It does not prove process/container crash safety, power-loss flush behavior, or cross-process locking.
3. **Why must the next stamp be greater?** Lamport stamps must not go backward or be reused after restart; duplicate values could collide and undermine event ordering.

**Feedback:** Correct. The tests establish reload through factory reconstruction for local and receive-derived counters. They do not simulate a real process or host crash.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 2b — Clock.receive

**Questions and student answers (2026-12-29)**

1. **Why does receiving 7 with local 2 produce 8?** The receive rule is `max(local, received) + 1`, so the result is greater than both the prior local event and received event.
2. **Why share a lock and persist ordering with `tick()`?** Both paths update one counter and file. The shared lock prevents same-instance races; persisting before return and changing memory only on success avoids exposing an unpersisted stamp.
3. **What does non-positive input rejection establish?** It establishes explicit rejection before counter mutation. It says nothing about malformed persisted state or cross-instance/process races.

**Feedback:** Correct. The tests establish the receive rule for lower, equal and higher positive values and verify invalid-input rejection. They do not exercise separate process locking or restart durability.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 3a — JSONL event recording

**Questions and student answers (2026-12-30)**

1. **Why serialize the typed model?** Pydantic serialization preserves the shared schema and formats UUIDs and datetimes consistently, so records round-trip through `EventRecord.model_validate_json()` without manual field assembly.
2. **What does newline framing and flush provide?** Newlines delimit independent JSONL records. Flush moves buffered bytes to the OS before `record()` returns, but does not guarantee `fsync` to physical media.
3. **What does the lock protect?** It serializes appends on one Events instance. Tests do not establish cross-process writes, write-error injection, or power-loss durability.

**Feedback:** Correct. The test establishes sequential JSONL append and model round-trip behavior. It does not test concurrent or cross-process appends or durable-media flush.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 3b — logical trace ordering

**Questions and student answers (2026-12-30)**

1. **Why logical value before node ID?** Lamport values carry the order signal; node ID is only needed to break ties between equal values.
2. **What does the tie-break establish?** It yields deterministic order across nodes but does not establish causality between tied events.
3. **How does the test exclude wall-clock order?** Its wall timestamps contradict the expected order, while `order_events()` sorts by `(logical, node)`.

**Feedback:** Correct. The test establishes logical sorting and node-ID tie-breaking independently of wall time. It does not detect missing message endpoints or compare a physical baseline; those remain later loops.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 3c — missing message endpoints

**Questions and student answers (2026-12-30)**

1. **Why correlate endpoints by message ID?** Message IDs identify the same message at both nodes. Wall clocks can be skewed, and node ID alone cannot identify a send/receive pair.
2. **Why pair by the smaller endpoint count?** One-to-one matching preserves duplicates; surplus sends or receives show an unmatched endpoint, including a duplicate send or missing receive.
3. **Why ignore local records with no message ID?** They do not represent a message exchange and have no remote endpoint to match.

**Feedback:** Correct. The helper uses message IDs to correlate endpoints and reports multiplicity differences without treating wall-time order as evidence. The test covers one complete pair, duplicate send, send-only and receive-only IDs, and a local event. It does not prove that an endpoint was lost on the network; it identifies incomplete evidence in the supplied trace. Output ordering across different unmatched IDs is unspecified.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 3d — logical order against wall-time baseline

**Questions and student answers (2026-12-31)**

1. **Why does an earlier receive wall timestamp not disprove causality?** Nodes can have unsynchronized, skewed wall clocks, so numeric wall-time order may invert even when message delivery makes receive causally follow send.
2. **What does a positive logical difference establish?** The receive stamp is greater than the send stamp, which is Lamport's required ordering for this happens-before edge.
3. **What does the test establish and leave unverified?** It shows the skewed synthetic pair sorts receive-first by wall time with a negative wall delta, but send-first through `order_events()` with a positive logical delta. It does not exercise live peers, network latency, M3 fault controls or tracing overhead. Student initially associated `missing_endpoints()` with this test, then correctly confirmed that endpoint pairing belongs to the separate loop 3c test.

**Feedback:** Correct after that distinction. The test demonstrates order inversion and Lamport order on the same pair. A negative wall delta is a clock-skew example, not a network-latency measurement. The regression does not call `missing_endpoints()`; loop 3c's test does.

**Understanding confirmation:** Student confirmed the test distinction before the loop records were updated.

## Loop 4a — CLI parsing

**Questions and student answers (2026-12-31)**

1. **Why require a subcommand?** `required=True` makes an invocation without an operation fail with argparse usage instead of silently doing nothing.
2. **Why parse local paths as Path and remote filename as a string?** Local input/output refer to OS paths; the remote filename is a logical store key and should not inherit local path semantics.
3. **What does the parser test leave unverified, and why no HTTP?** It does not test command execution, request construction, responses, retries, errors or file I/O. This increment only parses arguments and invokes no transport.

**Feedback:** Correct. The test isolates documented command syntax and missing-argument errors. `Path` conversion does not itself check path existence or output writability; those checks belong to command execution.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 4b — status command

**Questions and student answers (2026-12-31)**

1. **Why validate status and error bodies?** Shared `ClusterStatus` and `ErrorResponse` validation enforces the wire schema and makes output and error handling structured.
2. **Why does status not follow the leader hint?** GET `/status` is a local view available on followers and does not mutate state; leader routing is needed for leader-only writes.
3. **Why guard `__main__`?** Importing the module must not run argparse. The full-suite import test exposed that side effect; a module guard lets discovery import it safely.

**Feedback:** Correct. The tests verify model validation, API error and timeout handling with MockTransport. They do not verify a live server or compare status across voters. Importing the entrypoint is safe because execution occurs only when run as a module.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 4c1 — single-attempt upload request

**Questions and student answers (2027-01-01)**

1. **Why read only `MAX_BYTES + 1`?** It detects oversize without loading an unbounded local file and can reject after one byte past the limit.
2. **Why create request and trace IDs once?** The request ID provides idempotency; the trace ID correlates the logical operation. Future retries must preserve both IDs and the same bytes.
3. **Why verify result identity and metadata?** It ensures the returned committed result corresponds to this request and its filename, size and digest. Any non-created outcome is a failed upload, not success.

**Feedback:** Correct. The test verifies the contract payload, the matching result, an API conflict and pre-network rejection of oversized input. Retry and leader-hint behavior are intentionally left for later increments.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 4c2 — configured upload leader hints

**Questions and student answers (2027-01-01)**

1. **Why map hints through configured voters?** A hint is a voter ID, not a URL. Config mapping restricts requests to known voters and documented loopback ports.
2. **How does the attempt bound prevent loops?** Each configured voter is tried at most once. Repeated or unconfigured hints fall back to an untried configured voter, so the finite voter set guarantees termination.
3. **Why keep body and trace ID stable?** The attempts belong to one logical upload. Stable request ID/body preserves idempotency; stable trace ID correlates attempts.

**Feedback:** Correct. MockTransport verifies a configured redirect, rejection of an unconfigured hint, and finite rediscovery. Timeout retry and a live cluster remain unverified in this loop.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

## Loop 4c3 — bounded upload timeout retry

**Questions and student answers (2027-01-01)**

1. **Why retry after timeout?** A timeout means no response arrived; it does not prove the server rejected or failed to commit the upload. A same-voter retry can recover from transient delay or a lost response.
2. **Why preserve request identity and bytes?** Stable request UUID and exact payload let the service deduplicate or return the original committed result; the same trace ID correlates both attempts.
3. **Why report unknown after a second timeout?** The client still cannot know whether commit occurred. A single retry and the shared cycle deadline bound attempts and time without falsely claiming success or failure.

**Feedback:** Correct. MockTransport verifies same body/trace ID on retry and the one-retry limit. Actual server deduplication, live network timing, and M4 integration remain unverified.

**Understanding confirmation:** Student confirmed understanding before the loop records were updated.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal. No measured trials are recorded yet.
