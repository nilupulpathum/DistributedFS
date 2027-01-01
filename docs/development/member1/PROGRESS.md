# Member 1 · Progress

Branch `member1`. Loops 1, 2a, 2b, 2c, 3a, 3b, 3c, 3d, 4a, 4b, 4c1 and 4c2 are committed and pushed as `e350871`, `04e3319`, `6f49b2c`, `80ad50a`, `479c84c`, `3ec55c3`, `6175023`, `500b360`, `443bddd`, `59e7630`, `23f8e0d` and `380c2d3`. Loop 4c3 is validated and awaiting commit. No implementation integration is recorded.

## Loop 1 — deterministic skewed message pair

- **Date / requirement:** 2026-12-28; A02 and P3 test scaffolding.
- **Acceptance:** Fixed IDs identify one send/receive pair; the receive wall time is earlier while its fixture logical value is higher; wall and monotonic sources are injectable.
- **Files:** Created `tests/ordering/conftest.py` and `tests/ordering/test_fixtures.py`.
- **Student contribution:** Supplied and confirmed the viva explanations recorded in [VIVA_NOTES.md](VIVA_NOTES.md). No student implementation code was included.
- **Design / failure case:** The pair is constructed using deterministic independent node readings. A wall-time inversion must not erase the known message pairing or the later logical value.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 19 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check tests/ordering` — passed. `git diff --check` passed before staging. Host pytest/Ruff were unavailable; Docker was used.
- **Doubles / integration:** Fixed UUIDs and `FakeClockSources`; no live peers or production Clock implementation. No contract change. M1 ordering implementation can consume the pair in a later loop.
- **Evidence / limits:** Tests validate fixture semantics only, not Lamport production behavior, distributed timing or integration. No experiment evidence collected.
- **Viva:** Student answered all three questions; answers and feedback are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Commit / push:** `e350871 test: add skewed ordering message fixtures`; pushed to `origin/member1` after explicit approval.

## Loop 2a — local/send Clock.tick

- **Date / requirement:** 2026-12-29; A02.
- **Acceptance:** `build_clock(node, data_dir)` supplies `Clock.tick()` values that strictly increase sequentially and remain distinct across concurrent calls on one instance.
- **Files:** Modified `src/distributedfs/ordering/__init__.py`; created `tests/ordering/test_clock.py`; updated this plan, progress and viva record.
- **Student contribution:** Authored the Clock factory and tick implementation, handled corrupt state and write failures with `OperationError`, and answered all three viva questions. The agent supplied tests and review only.
- **Mechanism / failure cases:** A per-instance thread lock serializes increments. The counter is written to a temporary file and replaced before the new value is returned. Malformed persisted data and failed writes raise `OperationError`; failed writes do not advance in-memory state.
- **Dependency / interface:** Existing `Clock.tick() -> int`, `NodeId`, and `ordering.build_clock(node, data_dir)` contract. Temporary test volume and injected persistence failure. No contract change.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/ordering/test_clock.py` — 4 passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 23 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/ordering tests/ordering` — passed.
- **Evidence / limits:** Tests cover sequential and concurrent calls on one Clock instance, malformed persisted data and a simulated write failure. They do not test concurrent Clock instances/processes or restart durability; restart remains loop 2c. No live peer integration or measured trial.
- **Viva:** Student's explanations and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: implement local Lamport ticks`.
- **Next:** Student-authored receive semantics in loop 2b; counter restart durability in loop 2c.
- **Commit / push:** `04e3319 feat: implement local Lamport ticks`; pushed to `origin/member1` after explicit approval.

## Loop 2b — Clock.receive (in progress)

- **Date / requirement:** 2026-12-29; A02.
- **Acceptance:** With local counter 2, remote 1, 2 and 7 return 3, 3 and 8 respectively. Non-positive remote input fails explicitly.
- **Files:** Modified `src/distributedfs/ordering/__init__.py`; created `tests/ordering/test_clock_receive.py`; updated this plan, progress and viva record.
- **Student contribution:** Authored receive handling and answered all three viva questions. The agent supplied focused tests and review only.
- **Mechanism / failure cases:** Rejects non-positive remote counters. Under the same lock as `tick()`, advances to `max(local, remote) + 1`, persists before return, and updates memory only after successful persistence.
- **Dependency / interface:** Existing `Clock.receive(remote: int) -> int`; `Clock` factory and temporary volume from loop 2a. No contract change.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/ordering/test_clock_receive.py` — 4 passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 27 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/ordering tests/ordering` — passed. `git diff --check` passed.
- **Evidence / limits:** Temporary volume; no live peer integration or measured trial. Tests cover lower/equal/higher input and invalid non-positive input. Restart durability is loop 2c; separate-process races are not tested.
- **Viva:** Student's explanations and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: implement Lamport receive updates`.
- **Next:** Verify restart counter durability in loop 2c after this commit's push decision.
- **Commit / push:** `6f49b2c feat: implement Lamport receive updates`; pushed to `origin/member1` after explicit approval.

## Loop 2c — counter restart durability

- **Date / requirement:** 2026-12-29; A02.
- **Acceptance:** Rebuilding `Clock` with the same data directory after a local tick or receive update makes the next tick greater than the last exposed stamp.
- **Files:** Created `tests/ordering/test_clock_persistence.py`; updated this plan, progress and viva record.
- **Student contribution:** Answered all three viva questions and confirmed understanding. No production code was requested for this verification slice; the agent supplied tests.
- **Dependency / interface:** Existing `ordering.build_clock(node, data_dir)` factory and temporary test volume. No contract change.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/ordering/test_clock_persistence.py` — 2 passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 29 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/ordering tests/ordering` — passed. `git diff --check` passed.
- **Evidence / limits:** Reconstructs a new Clock instance in the same test process and temporary directory. Covers both local tick and receive-derived counter; does not simulate OS/power loss or cross-process access. No live peer integration or measured trial.
- **Viva:** Student's explanations and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `test: verify Lamport counter restart durability`.
- **Next:** JSONL event append in loop 3a.
- **Commit / push:** `80ad50a test: verify Lamport counter restart durability`; pushed to `origin/member1` after explicit approval.

## Loop 3a — JSONL event recording

- **Date / requirement:** 2026-12-29; A02 and P3.
- **Acceptance:** Two valid EventRecord values recorded through `Events.record()` become two parseable JSONL lines in call order.
- **Files:** Modified `src/distributedfs/observability/__init__.py`; created `tests/observability/test_events.py`; updated this plan, progress and viva record.
- **Student contribution:** Authored `Events.record()` and `build_events()`, and answered all three viva questions. The agent supplied the focused test and review only.
- **Mechanism / failure case:** Serializes EventRecord through Pydantic, appends one JSON line per call, flushes, and serializes same-instance writes with a lock. OS write errors map to `OperationError`.
- **Dependency / interface:** Existing `Events.record(event) -> None` and `observability.build_events(node, data_dir)`; temporary sink. No contract change.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/observability/test_events.py` — 1 passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 30 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/observability tests/observability` — passed. `git diff --check` passed.
- **Evidence / limits:** Temporary sink, two sequential records, same-instance lock. Test does not exercise concurrent writes, multiple processes, write-error injection, or fsync/power-loss durability. No live peer integration or measured trial. M3 can consume `events.record(event)` through its existing Transport hook.
- **Viva:** Student's explanations and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: append structured event records`.
- **Next:** Trace reconstruction and skew comparison in loop 3b after this commit's push decision.
- **Commit / push:** `479c84c feat: append structured event records`; pushed to `origin/member1` after explicit approval.

## Loop 3b — logical trace ordering

- **Date / requirement:** 2026-12-30; A02.
- **Acceptance:** Sort EventRecord values by logical counter, then node ID; wall values do not change the logical ordering.
- **Files:** Modified `src/distributedfs/observability/__init__.py`; created `tests/observability/test_trace_order.py`; updated this plan, progress and viva record.
- **Student contribution:** Authored `order_events()` and answered all three viva questions. The agent supplied the focused test and review only.
- **Mechanism / limit:** Sorts on `(logical, node)`. Node ID gives deterministic tie order and does not claim causality among tied events. Message pairing and physical-baseline comparison remain later loops.
- **Dependency / interface:** Existing EventRecord; owned helper `observability.order_events(events)`. No shared contract change.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/observability/test_trace_order.py` — 1 passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 31 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/observability tests/observability` — passed. `git diff --check` passed.
- **Evidence / limits:** Synthetic events whose wall times disagree with logical order; no live peers or measured trial. Does not group by trace ID or identify missing message endpoints; that is loop 3c.
- **Viva:** Student's explanations and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: order events by Lamport stamp`.
- **Next:** Detect missing send/receive endpoints in loop 3c.
- **Commit / push:** `3ec55c3 feat: order events by Lamport stamp`; pushed to `origin/member1` after explicit approval.

## Loop 3c — missing message endpoints

- **Date / requirement:** 2026-12-30; A02.
- **Acceptance:** Given one complete pair, a duplicate send for that ID, a send-only message ID, a receive-only message ID and a local event, return only surplus or unmatched message endpoints.
- **Files:** Modified `src/distributedfs/observability/__init__.py`; created `tests/observability/test_missing_endpoints.py`; updated this plan and progress.
- **Student contribution:** Implemented `missing_endpoints(events)` using per-message send and receive lists, one-to-one count pairing and surplus reporting. The agent supplied the focused regression and reviewed the implementation.
- **Dependency / interface:** Existing `EventRecord`; owned helper `observability.missing_endpoints(events)`. No shared contract change. Input records are not mutated.
- **Design:** Ignore local events without message IDs; correlate by message ID rather than wall time; retain duplicate endpoints and report the count difference.
- **Failure encountered:** The initial implementation did not retain duplicate endpoint multiplicity. The duplicate-send regression exposed it; the student updated the helper to keep endpoint lists.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/observability/test_missing_endpoints.py` — 1 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 32 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/observability tests/observability` — passed. `git diff --check` — passed.
- **Test limits:** The synthetic test verifies a complete pair, duplicate send, send-only ID, receive-only ID and ignored local record. It does not test cross-process event writers, malformed records or real network loss. Output ordering across distinct unmatched message IDs is unspecified.
- **Viva:** Student answered three questions and confirmed understanding; recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: detect incomplete message pairs`.
- **Next:** Commit after reviewing and staging the owned diff; loop 3d compares logical order against a skewed physical-time baseline.

## Loop 3d — logical order against wall-time baseline

- **Date / requirement:** 2026-12-31; A02.
- **Acceptance:** For the fixed send/receive pair, wall sorting places receive before send and yields a negative receive-minus-send wall delta; `order_events()` places send before receive and the logical delta is positive.
- **Files:** Modified `tests/ordering/test_fixtures.py`; updated this plan, progress and viva notes.
- **Student contribution:** Explained the clock-skew and Lamport invariants and corrected the distinction between the loop 3d comparison test and loop 3c endpoint-pairing test. The agent authored the focused regression; no production mechanism was added.
- **Dependency / interface:** Existing fixed `skewed_message_pair` fixture and `observability.order_events()`. No contract or dependency change; loop 3c separately covers `missing_endpoints()`.
- **Design:** Compare the same pair under two sort keys: wall timestamps as the physical baseline and `order_events()` for logical order. The assertions state the signed deltas and event-kind order directly.
- **Failure encountered:** None.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/ordering/test_fixtures.py` — 4 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 33 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check tests/ordering/test_fixtures.py` — passed. `git diff --check` — passed.
- **Test limits:** Synthetic fixture only. It does not establish live peer delivery, actual network latency, M3 transport controls, or tracing overhead. The wall difference is intentionally skewed and must not be presented as latency.
- **Viva:** Student answered all three questions and confirmed the 3c/3d test distinction; recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `test: compare logical and wall trace order`.
- **Commit / push:** `500b360 test: compare logical and wall trace order`; pushed to `origin/member1` after explicit approval.
- **Next:** Parse the documented client commands in loop 4a.

## Loop 4a — CLI parsing

- **Date / requirement:** 2026-12-31; A11/A13.
- **Acceptance:** Parse `status`, `list`, `upload PATH` and `download FILENAME --output PATH` into expected arguments; reject a missing command, upload path or download output with argparse usage exit 2.
- **Files:** Updated `src/distributedfs/client/__init__.py`; added `src/distributedfs/client/cli.py` and `tests/client/test_cli_parser.py`; updated this plan, progress and viva notes.
- **Student contribution:** Answered three viva questions and confirmed the parser boundary. The agent authored the parser and tests; no student implementation is claimed.
- **Dependency / interface:** Python `argparse` and documented runbook syntax. Local paths parse as `Path`; remote filename remains a string. No shared contract or dependency change.
- **Design:** Require a subcommand and required positional/options before command dispatch. Parse only; no file I/O or HTTP operation occurs in this increment.
- **Failure encountered:** The first focused run failed during collection because `distributedfs.client.cli` did not exist; adding the owned parser resolved it.
- **Validation:** `docker compose build metadata-1` — passed. Initial focused test before implementation — expected collection failure (`ModuleNotFoundError: distributedfs.client.cli`). `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/client/test_cli_parser.py` — 7 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 40 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/client tests/client` — passed. `git diff --check` — passed.
- **Test limits:** Parser results only. It does not execute commands, make HTTP requests, read/write files, or verify redirects, timeouts, response bodies or server errors.
- **Viva:** Student's answers and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: parse client commands`.
- **Next:** Implement `status` against a mock API for GET `/status`.

## Loop 4b — status command

- **Date / requirement:** 2026-12-31; A11/A13.
- **Acceptance:** With HTTPX MockTransport, GET `/status` returns a validated `ClusterStatus` printed as JSON and exit 0; an API `ErrorResponse` and a timeout print structured error JSON and exit nonzero.
- **Files:** Modified `src/distributedfs/client/cli.py`; added `src/distributedfs/client/__main__.py` and `tests/client/test_status_command.py`; updated this plan, progress and viva notes.
- **Student contribution:** Answered three viva questions and confirmed understanding. The agent authored the status handler and tests; no student implementation is claimed.
- **Dependency / interface:** Existing HTTPX dependency, `ClusterStatus`, `ErrorResponse`, and GET `/status`. Default host endpoint follows the interface mapping at `http://127.0.0.1:8001`; default timeout is 5 seconds. No shared contract or dependency change.
- **Design:** Validate public response bodies against shared models; emit the validated status as JSON. Convert HTTP timeout/request failures and invalid payloads to explicit `OperationError` values. Use an import guard in `__main__` so test discovery does not execute the command.
- **Failure encountered:** Initial focused tests failed because `main` was absent. The first full suite then found that importing `client.__main__` ran argparse during collection; adding the standard module guard resolved it.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/client/test_status_command.py tests/client/test_cli_parser.py` — 10 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 43 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/client tests/client` — passed. `docker compose run --rm --no-deps metadata-1 python -m distributedfs.client --help` — passed. `git diff --check` — passed.
- **Test limits:** Mocked response and timeout only. No live metadata node, server-side status calculation, actual network, or cross-voter comparison was exercised. The command makes one local status request and does not follow the returned leader hint.
- **Viva:** Student's answers and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: add status CLI command`.
- **Next:** Implement upload using POST `/files`, bounded leader hints and the same UUID across timeout retry.

## Loop 4c1 — single-attempt upload request

- **Date / requirement:** 2027-01-01; A11/A13/P3.
- **Acceptance:** A temporary local file creates one typed `Upload` POST to `/files`; body contains basename, byte count, SHA-256 and padded base64, with request UUID and trace header. A matching created `ApplyResult` prints as JSON; API conflict and oversized input return errors, with oversized data never sent.
- **Files:** Modified `src/distributedfs/client/cli.py`; created `tests/client/test_upload_command.py`; updated this plan, progress and viva notes.
- **Student contribution:** Answered three viva questions and confirmed understanding. The agent authored the upload path and tests; no student implementation is claimed.
- **Dependency / interface:** Existing `Upload`, `ApplyResult`, `ErrorResponse`, `MAX_BYTES`, HTTPX and POST `/files`. Filename comes from the local basename. No shared contract or dependency change.
- **Design:** Read at most `MAX_BYTES + 1`, reject oversized bytes, create one request/trace ID pair, validate the server result and require matching request/file identity and digest. This increment sends one attempt only.
- **Failure encountered:** Initial focused tests showed the upload command was still unimplemented; implementation added the request path and explicit error handling.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/client/test_upload_command.py tests/client/test_status_command.py tests/client/test_cli_parser.py` — 13 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 46 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/client tests/client` — passed. `git diff --check` — passed.
- **Test limits:** HTTPX MockTransport only. This increment does not follow a leader hint or retry an ambiguous timeout, and does not verify a live M4 service or filesystem failures other than an oversized file.
- **Viva:** Student's answers and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: add single-attempt upload CLI`.
- **Next:** Add bounded handling of configured `not_leader` hints in loop 4c2.

- **Commit / push:** `23f8e0d feat: add single-attempt upload CLI`; pushed to `origin/member1` after explicit approval.

## Loop 4c2 — configured upload leader hints

- **Date / requirement:** 2027-01-01; A11/A13.
- **Acceptance:** Load the selected NodeConfig voter set; follow a configured `not_leader` hint, preserve the exact upload body and trace header, never contact an unconfigured hinted voter, and stop after each configured voter has been tried at most once within the 5-second attempt-cycle deadline.
- **Files:** Modified `src/distributedfs/client/cli.py` and `tests/client/test_upload_command.py`; updated this plan, progress and viva notes.
- **Student contribution:** Answered three viva questions and confirmed understanding. The agent authored routing and tests; no student implementation is claimed.
- **Dependency / interface:** Existing `NodeConfig`, `ErrorResponse`, `Upload`, HTTPX and POST `/files`; selected configuration comes from `DFS_CONFIG`, or `DFS_PROFILE` (`development`/`demonstration`) from the repository's config directory. Voter IDs map to documented loopback ports. No shared contract or dependency change.
- **Design:** Try metadata-1 first when configured. Follow only untried voter IDs from the loaded config; otherwise rediscover through remaining configured voters. The request UUID, trace UUID and serialized payload are created once. Timeouts still stop with outcome unknown; retry is loop 4c3.
- **Failure encountered:** Initial hint regressions failed because the client made one POST and returned the `not_leader` error. Added the configured-voter retry loop.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/client/test_upload_command.py` — 7 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 50 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/client tests/client` — passed. `git diff --check` — passed.
- **Test limits:** MockTransport only. No live M4 integration, voter availability behavior, or timeout retry was exercised. Tests verify profile voter selection, configured/unconfigured hints, stable body and trace header, and bounded visits.
- **Viva:** Student's answers and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: follow configured upload leader hints`.
- **Commit / push:** `380c2d3 feat: follow configured upload leader hints`; pushed to `origin/member1` after explicit approval.
- **Next:** Retry one ambiguous timeout with the same UUID, trace ID and bytes in loop 4c3.

## Loop 4c3 — bounded upload timeout retry

- **Date / requirement:** 2027-01-01; A11/A13/P3.
- **Acceptance:** A first mocked timeout retries the same voter once with byte-identical body and identical trace ID, then accepts a valid created result. A second timeout returns an explicit timeout/unknown outcome and makes no third attempt.
- **Files:** Modified `src/distributedfs/client/cli.py` and `tests/client/test_upload_command.py`; updated this plan, progress and viva notes.
- **Student contribution:** Answered three viva questions and confirmed understanding. The agent authored retry logic and tests; no student implementation is claimed.
- **Dependency / interface:** Existing HTTPX, `Upload`, `ApplyResult` and `ErrorResponse`; same POST `/files`. No shared contract or dependency change.
- **Design:** Allow one retry of a timeout on the same voter. Reuse the once-built request UUID, trace UUID, and serialized body. Divide the current cycle budget across untried voters and the one retry; stop with outcome unknown if the retry also times out or the deadline expires.
- **Failure encountered:** The initial timeout tests failed because the client immediately returned an unknown outcome after one timeout. Added one same-voter retry and a second-timeout stop condition.
- **Validation:** `docker compose build metadata-1` — passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/client/test_upload_command.py tests/client/test_status_command.py tests/client/test_cli_parser.py` — 19 passed. Required suite: `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 52 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check src/distributedfs/client tests/client` — passed. `git diff --check` — passed.
- **Test limits:** MockTransport raises timeouts immediately; no real elapsed-time measurement, live M4 service, or server-side idempotency ledger was exercised. Tests verify exact request repetition and one-retry termination.
- **Viva:** Student's answers and confirmation are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Intended commit subject:** `feat: retry upload once after timeout`.
- **Next:** Implement `list` using GET `/files` in loop 4d.

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/ordering/`. E0, E3 and E5. Correlate both endpoints by message ID, show a negative wall-time difference and a positive logical difference. Measure tracing cost separately from skew.
