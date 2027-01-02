# Member 3 · Progress

Branch `member3`. Phase 1 (Foundations) in progress. Loop 1.1 done locally; push decision pending at commit time (see last entry). No integration result yet — Docker not installed on this laptop.

## Loop 1.1 — 2026-12-31 · Phase 1 · Runtime identity/timeout validation

- **Requirement:** A08–A10, A14–A15 (identity/profile groundwork); Stage 1 exit: reject missing/mismatched identity before serving.
- **Acceptance test:** `tests/runtime/test_config.py` — red first (`ModuleNotFoundError: distributedfs.runtime.config`), then green.
- **Files:** `src/distributedfs/runtime/config.py` (`NodeConfigError`, `validate_node_config`, `load_node_config`), `tests/runtime/test_config.py` (21 tests), this journal + `PLAN.md`/`VIVA_NOTES.md`.
- **Student contribution:** approved plan, sent NEXT, chose to close with viva answers postponed (recorded pending in viva notes — catch-up required before Stage 3 core work). Agent scaffolding/tests only, per `AGENTS.md`; no core suspicion/recovery algorithm involved.
- **Design decision:** ordering checks (`heartbeat < election_min < election_max`, `heartbeat < suspect < down`, `rpc < client`) live in `runtime/`, not shared `NodeConfig` (M1-owned frozen contract; would need a contract-change request). Fail closed with the offending values in the error.
- **Failures encountered:** expected red import error; pre-existing starter failure `test_opt_in_hook_blocks_cross_owner_commit` (30 passed/1 failed full suite — temp repo without `.venv`, hook falls back to the Windows `python` stub; shared tooling, not Member-3 paths, flagged not fixed). Docker absent: `docker compose ...` not run.
- **Commands/results (actual):** `.venv\Scripts\python.exe -m pytest -q tests/runtime/test_config.py` → 21 passed; `... tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration/lifecycle -m "not cluster"` → 37 passed; `ruff check src/distributedfs/runtime tests/runtime` → clean; `pip check` → no broken requirements.
- **Mocked dependencies:** none — real `config/*.json` profiles and real `compose.yaml` parsed in tests.
- **Integration owner:** Member 3 (runtime). Evidence: test output above; no container evidence.
- **Next task:** Loop 1.2 — wire loader into `runtime/__main__.py` (`DFS_NODE`/`DFS_CONFIG`, fail before serving).

## Loop 1.2 — 2026-12-31 · Phase 1 · Entry point fails closed on startup config

- **Requirement:** Stage 1 exit (reject before serving) made effective at the real entry point; A08–A10 groundwork.
- **Acceptance test:** `tests/runtime/test_entrypoint.py` — red first (`ImportError: cannot import name 'load_startup_config'`), then green; includes real subprocess runs of `python -m distributedfs.runtime`.
- **Files:** `src/distributedfs/runtime/config.py` (`load_startup_config`), `src/distributedfs/runtime/__main__.py` (validate → `configuration error` exit, else deliberate starter exit), `tests/runtime/test_entrypoint.py` (6 tests), records.
- **Student contribution:** sent NEXT; chose to defer viva (see below). Agent scaffolding/tests only.
- **Design decision:** no default for `DFS_CONFIG` when unset — Compose always sets it; a silent default could run a node under the wrong fixed membership. Validation at entry, not lazily per-request. Both exit paths non-zero, distinguished by message.
- **Failures encountered:** expected red import error. Push of Loop 1.1 commit `21a3b5a` still blocked: GitHub `403 Permission ... denied to Bimandi2004` (maintainer must grant write); commit retained locally.
- **Commands/results (actual):** `pytest -q tests/runtime/test_entrypoint.py tests/runtime/test_config.py` → 27 passed; member-3 suite + contracts → 43 passed; `ruff check` on runtime paths → clean; manual no-env run → `configuration error: DFS_CONFIG is not set` (exit 1); valid `metadata-1` run → starter message (exit 1, deliberate).
- **Mocked dependencies:** subprocess entry point is real; only the post-validation serving loop is absent (starter).
- **Integration owner:** Member 3 (runtime). No container evidence (Docker absent).
- **Viva:** deferred by student decision — **all viva questions deferred until after implementation**, then to be answered in batch. Recorded pending, not understood.
- **Next task:** Loop 2.1 — networking envelope exchange (mock HTTP, Clock/Events doubles).

## Loop 2.1 — 2026-12-31 · Phase 2 · Networking envelope exchange (happy path)

- **Requirement:** A10 (networked middleware groundwork), N1 bounded I/O (partial — deadlines in 2.2); Stage 2 first exit: requests/replies traced.
- **Acceptance test:** `tests/networking/test_transport.py` — red first (`ModuleNotFoundError: distributedfs.networking.transport`), then green. One intermediate failure was the agent's own malformed UUID fixture (fixed in test, not implementation).
- **Files:** `src/distributedfs/networking/transport.py` (`EnvelopeTransport`, `build_transport`), `tests/networking/doubles.py` (`FakeClock`/`FakeEvents`/`FakeFaults`), `tests/networking/test_transport.py` (3 tests), records.
- **Student contribution:** sent NEXT, then `close 2.1` with viva deferred. Agent scaffolding/tests only.
- **Design decision:** constructor reuses Loop 1.1 `validate_node_config`; unknown peer rejected before HTTP/events; injected `http_client` is caller-owned (test injection point), per-call client otherwise. Faults object held, not consulted until Stage 4. Interim `raise_for_status()` until Loop 2.2 error mapping.
- **Failures encountered:** red import error (expected); malformed UUID literal in test fixture (agent bug, fixed). Earlier GitHub 403 push block resolved by maintainer — Loops 1.1+1.2 pushed (`965dee9` on origin/member3).
- **Commands/results (actual):** `pytest -q tests/networking/test_transport.py` → 3 passed; member-3 suite + contracts → 46 passed; `ruff check src/distributedfs/networking tests/networking` → clean.
- **Mocked dependencies:** httpx `MockTransport`, FakeClock (send stamp 1, reply 5 → receive 6), FakeEvents, FakeFaults. No real peer HTTP yet (Docker absent, M1/M2/M4 factories pending).
- **Integration owner:** Member 3 (networking); consumers M1/M2/M4 once factories land.
- **Viva:** deferred in batch (pending, not understood) — see viva notes.
- **Next task:** Loop 2.2 — error mapping, reply sender/trace validation, `rpc_ms` deadline.

## Loop 2.2 — 2026-12-31 · Phase 2 · Transport error mapping + rpc deadline

- **Requirement:** N1/P3 (bounded waits); Stage 2 exit continued — timeouts bounded, errors typed. Backlog cases: malformed envelopes, deadline boundary, slow replies.
- **Acceptance test:** `tests/networking/test_transport.py` (+7) — red first (7 failed), then green. Deadline test initially failed against httpx-only timeout because `MockTransport` ignores client timeouts; fixed by also bounding the await with `asyncio.timeout`.
- **Files:** `src/distributedfs/networking/transport.py` (deadline + `_peer_error` mapping + sender/trace validation), `tests/networking/test_transport.py`, records.
- **Student contribution:** sent NEXT, then `close 2.2` with viva deferred. Agent scaffolding/tests only.
- **Design decision:** exactly one attempt on every path (timeout = unknown outcome; manual same-ID retry is the caller's); untrusted reply stamps are not merged (`clock.receive` only after sender/trace/shape validation); enveloped errors trusted only when sender+trace match.
- **Failures encountered:** httpx `Timeout` alone did not bound the mock-transport await (test caught it; real transports would mask it).
- **Commands/results (actual):** `pytest -q tests/networking/test_transport.py` → 10 passed; member-3 suite + contracts → 53 passed; `ruff check` networking paths → clean.
- **Mocked dependencies:** httpx `MockTransport` incl. scripted slow handler (300 ms vs 10 ms `rpc_ms`), connect-failure handler, malformed/wrong-sender/wrong-trace replies, enveloped+bare errors.
- **Integration owner:** Member 3 (networking); real-socket proof deferred to Stage 6 (E7).
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 2.3 — `current_trace()` trace-context helper + propagation.

## Loop 2.3 — 2026-12-31 · Phase 2 · Trace-context propagation

- **Requirement:** A02/A13 groundwork (one trace per client operation across nested calls); Stage 2 exit completed.
- **Acceptance test:** `tests/networking/test_tracing.py` — red first (`ModuleNotFoundError: distributedfs.networking.tracing`), then green. Agent test-authoring bug fixed pre-run (child tasks must call `current_trace()` inside the child, not in the parent).
- **Files:** `src/distributedfs/networking/tracing.py` (`current_trace`, `bind_current_trace`, `reset_current_trace`), `src/distributedfs/networking/transport.py` (`post` binds trace, delegates to `_post_inner`), `tests/networking/test_tracing.py` (5 tests), records.
- **Student contribution:** chose Loop 2.3 over skipping to Stage 3, then `close 2.3` with viva deferred. Agent scaffolding/tests only.
- **Design decision:** ContextVar (asyncio tasks copy context at creation → inheritance for spawned children, distinct traces for unbound siblings); transport binds its explicit protocol `trace_id` token-scoped and restores afterwards (no leakage). Inbound header → context binding is Stage 5 runtime work.
- **Failures encountered:** red import (expected); pre-fixed test bug above.
- **Commands/results (actual):** `pytest -q tests/networking/test_tracing.py tests/networking/test_transport.py` → 15 passed; member-3 suite + contracts → 58 passed; `ruff check` networking paths → clean.
- **Mocked dependencies:** mock HTTP handlers incl. an async handler performing a nested post with only `current_trace()`.
- **Integration owner:** Member 3 (networking); M1 consumes trace context for event records.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 3.1 (student-authored) — HealthMonitor `ALIVE → SUSPECTED` only.

## Loop 3.1 — 2027-01-01 · Phase 3 · HealthMonitor ALIVE → SUSPECTED

- **Requirement:** A04/D3 (failure suspicion); Stage 3 first exit: one missed/overdue heartbeat window ⇒ SUSPECTED (not DOWN yet).
- **Acceptance test:** `tests/fault_tolerance/test_health_monitor.py` — written first, red (`ModuleNotFoundError: fault_tolerance.health`), then green after implementation. Boundary pinned: silence `== suspect_ms` ⇒ ALIVE, `suspect_ms + 1ns` ⇒ SUSPECTED.
- **Files:** `src/distributedfs/fault_tolerance/health.py` (`HealthMonitor`, `build_health_monitor`), `tests/fault_tolerance/test_health_monitor.py` (4 tests), records. **`AGENTS.md` NOT included** (see disclosure).
- **Student contribution / authorship disclosure:** student sent NEXT, initially said "done" with no code in repo, then explicitly instructed the agent twice to write the code. Agent implemented under the updated working-tree `AGENTS.md`, which removed the student-authorship bullet present at START (commit `ea7edfd`). That edit is **uncommitted on a shared path (M1 steward), outside Member-3 ownership**; `AGENT_DEVELOPMENT_PROTOCOL.md` and `MEMBER_3_PROMPT.md` still describe Stage 3 as student-authored. Agent flagged the conflict before proceeding, proceeded only on repeated student instruction under the updated AGENTS, left `AGENTS.md` untouched/unstaged, and records the conflict here rather than claiming student authorship.
- **Design decision:** pure `evaluate(now_ns)` over per-peer last-contact stamps; never-observed peers have no timer (ALIVE) this increment; conversion `suspect_ms × 1_000_000`; constructor reuses Loop 1.1 validation.
- **Failures encountered:** student "done" with no implementation present (verified by search); initial class-name collision with imported Protocol (fixed by naming implementation `HealthMonitor` per test contract).
- **Commands/results (actual):** `pytest -q tests/fault_tolerance/test_health_monitor.py` → 4 passed; member-3 suite + contracts → 62 passed; `ruff check` fault_tolerance paths → clean.
- **Mocked dependencies:** none — fully deterministic injected monotonic times, no sleeps/threads/network.
- **Integration owner:** Member 3 (fault_tolerance); runtime probing loop wires it in Stage 5.
- **Viva:** deferred in batch (pending), now including the authorship-conflict question — see viva notes.
- **Next task:** Loop 3.2 — `SUSPECTED → DOWN` after `down_ms`.

## Loop 3.2 — 2027-01-01 · Phase 3 · HealthMonitor SUSPECTED → DOWN

- **Requirement:** A04/D3; Stage 3 second exit — DOWN only after `down_ms` silence, boundaries pinned.
- **Acceptance test:** `tests/fault_tolerance/test_health_monitor.py` (+1) — red first (`SUSPECTED != DOWN` past down_ms), then green. Boundary: `== down_ms` ⇒ SUSPECTED, `+1ns` ⇒ DOWN.
- **Files:** `src/distributedfs/fault_tolerance/health.py` (`_down_ns`, three-way evaluate), test, records. `AGENTS.md` (unstaged shared edit) excluded as in 3.1.
- **Student contribution:** sent NEXT, then `close 3.2` (viva deferred). Agent implementation per updated AGENTS, as recorded in 3.1.
- **Design decision:** stateless classification kept for this loop; known consequence — renewed contact snaps straight to ALIVE — explicitly deferred to 3.3 RECOVERING, which needs last-reported-state tracking.
- **Commands/results (actual):** health tests → 5 passed; member-3 suite + contracts → 63 passed; Ruff clean.
- **Mocked dependencies:** none (injected monotonic times).
- **Integration owner:** Member 3; probing loop Stage 5.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 3.3 — RECOVERING on renewed contact after SUSPECTED/DOWN.

## Loop 3.3 — 2027-01-01 · Phase 3 · RECOVERING on renewed contact

- **Requirement:** A04/D3; Stage 3 third exit — no snap-back DOWN→ALIVE on one contact.
- **Acceptance test:** `tests/fault_tolerance/test_health_monitor.py` (+4) — red first (3 failed, snap-back ALIVE), then green.
- **Files:** `src/distributedfs/fault_tolerance/health.py` (per-peer `_reported` + `_recovering`; observe/evaluate layering), test, records. `AGENTS.md` excluded as before.
- **Student contribution:** NEXT + `close 3.3` (viva deferred); agent implementation per updated AGENTS as recorded in 3.1.
- **Design decision:** RECOVERING set by observe-after-unhealthy-report, cleared by a second contact or by renewed silence past thresholds; evaluate records reported state every call. Contact-count exit is weaker than 3.5 rejoin's verified catch-up — deliberate layering (monitor reports, recovery gates service).
- **Commands/results (actual):** health → 9 passed; member-3 suite + contracts → 67 passed; Ruff clean.
- **Mocked dependencies:** none (injected monotonic times).
- **Integration owner:** Member 3; probing loop Stage 5.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 3.4 — FaultControl install/clear container semantics.

## Loop 3.4 — 2027-01-01 · Phase 3 · FaultControl validated storage

- **Requirement:** A12/N2 groundwork; FaultControl protocol (`install`/`clear`) with INTERFACES.md validation rules.
- **Acceptance test:** `tests/fault_tolerance/test_fault_control.py` — red first (module missing; then agent's `metadata-99` case impossible under shared FaultRule pattern — corrected to profile-unknown `metadata-4`), then green.
- **Files:** `src/distributedfs/fault_tolerance/faults.py` (`LocalFaultControl`), test (14), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 3.4` (viva deferred); agent implementation per updated AGENTS as recorded in 3.1.
- **Design decision:** validate-before-append (rejection mutates nothing); skew latest-wins via `wall_offset_ms()` scan (0 if none); clear idempotent. Rule *matching* against traffic deferred to Stage 4 transport wiring.
- **Commands/results (actual):** fault-control → 14 passed; member-3 suite + contracts → 81 passed; Ruff clean.
- **Mocked dependencies:** none.
- **Integration owner:** Member 3; transport/admin consumption Stage 4–5.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 3.5 — Recovery.rejoin verified catch-up gate.

## Loop 3.5 — 2027-01-01 · Phase 3 · Recovery.rejoin verified gate

- **Requirement:** A04/D3; Stage 3 exit (verified catch-up before service).
- **Acceptance test:** `tests/fault_tolerance/test_recovery.py` — red first (module missing), then green. Pins call order progress→repair→progress, deadline-bounded lagging, repair-failure mapping.
- **Files:** `src/distributedfs/fault_tolerance/recovery.py` (`LocalRecovery`), test (4), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 3.5` (viva deferred); agent implementation per updated AGENTS as recorded in 3.1.
- **Design decision:** three-step sequence with final confirmation poll (commit may advance during repair); all failures fail closed `unavailable` and caller retries while gated; monotonic injected deadline, membership/volume untouched.
- **Commands/results (actual):** recovery → 4 passed; member-3 suite + contracts → 85 passed; Ruff clean.
- **Mocked dependencies:** scripted progress snapshots, fake monotonic clock, recording Files double.
- **Integration owner:** Member 3; real progress/repair at Stage 5–6 integration.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 4.1 — transport delay-fault wiring.

## Loop 4.1 — 2027-01-01 · Phase 4 · Transport delay fault

- **Requirement:** A12/N1, E7 groundwork; Stage 4 first kind (delay).
- **Acceptance test:** `tests/networking/test_delay_fault.py` — red first (`unexpected keyword 'sleep'`), then green with recording FakeSleep (no real waiting).
- **Files:** `fault_tolerance/faults.py` (`delay_ms_for` max matching), `networking/transport.py` (sleep injection, `_apply_delay` inside `asyncio.timeout`, cap `min(delay, rpc_ms)`), test (4), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 4.1` (viva deferred).
- **Design decision:** delay counts *inside* the RPC deadline so over-budget delay honestly times out (E7); duck-typed `delay_ms_for` keeps base-protocol doubles working; outbound-only (peer's own rules delay its replies).
- **Commands/results (actual):** delay+transport+tracing → 19 passed; member-3 suite + contracts → 89 passed; Ruff clean.
- **Mocked dependencies:** FakeSleep recording durations, mock HTTP handler.
- **Integration owner:** Member 3; real-socket timing proof at Stage 6/E7.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 4.2 — drop kind (overrides delay).

## Loop 4.3 — 2027-01-01 · Phase 4 · Transport partition fault

- **Requirement:** A12, E2 groundwork; Stage 4 third kind (partition, transport level).
- **Acceptance test:** `tests/networking/test_partition_fault.py` — red first (partition ignored, handlers invoked), then green. Pins both-directions reciprocal installs, nothing-sent, delay override, clear-restores.
- **Files:** `fault_tolerance/faults.py` (`partitions`), `networking/transport.py` (gate order drop→partition→delay), test (4), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 4.3` (viva deferred).
- **Design decision:** per-node outbound matching only; a real E2 partition additionally requires script-side reciprocal installation on every cross pair/node (Stage 5). Admin unaffected by construction (inbound/local), to be pinned with real routes in Stage 5.
- **Commands/results (actual):** partition+drop+delay+transport+tracing → 26 passed; member-3 suite + contracts → 96 passed; Ruff clean.
- **Mocked dependencies:** FakeSleep, mock handlers counting invocation via captured dicts; two independent transports for both-directions.
- **Integration owner:** Member 3; E2 real-cluster proof Stage 6.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 4.4 — skew wall-offset wiring.

## Loop 5.1 — 2027-01-01 · Phase 5 · FastAPI health + fault-admin routes

- **Requirement:** A10/A12/A13 groundwork; Stage 5 first slice (assembly foundations with doubles).
- **Acceptance test:** `tests/runtime/test_app.py` — red first (module missing), then green via httpx ASGITransport (real FastAPI stack, no server socket).
- **Files:** `src/distributedfs/runtime/app.py` (`build_app`: `/internal/health`, `/admin/faults` POST/DELETE), test (7), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 5.1` (viva deferred).
- **Design decision:** raw-body strict contract parsing (no framework coercion); bare 400 for malformed envelopes vs enveloped ErrorResponse after successful parse (INTERFACES rule); sender validated before clock merge; admin bare because non-internal. Split from original 5.1: status/dispatch/role-gating follow in 5.2+.
- **Commands/results (actual):** app tests → 7 passed; member-3 suite + contracts → 106 passed; Ruff clean. Docker checks not run (Docker absent on this laptop).
- **Mocked dependencies:** FakeClock, LocalFaultControl (real), ASGI transport.
- **Integration owner:** Member 3 (runtime); M2/M4 handler registration 5.3+.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.2 — `/status` + `Status.current()` assembly.

## Loop 5.2 — 2027-01-01 · Phase 5 · Status assembly + GET /status

- **Requirement:** A13 (show each node's state); Stage 5 second slice.
- **Acceptance test:** `tests/runtime/test_status.py` — red first (module missing; then agent fixture on suspect boundary correctly ALIVE, moved to 2s), then green.
- **Files:** `src/distributedfs/runtime/status.py` (`LocalStatus`), `runtime/app.py` (optional status param + route), test (4), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close` (viva deferred).
- **Design decision:** composition only — progress/monitor/logical/count injected; voter-without-progress defaults follower/0/None (never invent leadership); route registered only when provider supplied (5.1 compat).
- **Sync note:** peer implementations exist on `origin/dev` (branch 47 behind) — merging dev is a separate supervised step before real factory assembly (5.4+); doubles used here.
- **Commands/results (actual):** status+app → 11 passed; member-3 suite + contracts → 110 passed; Ruff clean.
- **Mocked dependencies:** progress lambda, logical holder over FakeClock, count lambda; real HealthMonitor.
- **Integration owner:** Member 3; M1/M2/M4 providers at assembly/sync.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.3 — internal Raft/storage dispatch to handler doubles.

## Loop 5.3 — 2027-01-01 · Phase 5 · Internal raft/storage dispatch

- **Requirement:** A10 (REST peer routes); Stage 5 third slice.
- **Acceptance test:** `tests/runtime/test_dispatch.py` — red first (`unexpected keyword 'raft'`), then green (ASGI + handler doubles).
- **Files:** `src/distributedfs/runtime/app.py` (generic `register` pipeline, `_CODE_STATUS` mapping, role-gated raft/storage registration), test (7), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close` (viva deferred).
- **Design decision:** one pipeline for all internal routes (parse→sender/role→semantic→receive→dispatch→result-check→reply); stamps merged only after validation; result identity checks (ack node/request, blob key) at the registration boundary; M3 implements no voting/storage logic.
- **Commands/results (actual):** dispatch+app+status → 18 passed; member-3 suite + contracts → 117 passed; Ruff clean.
- **Mocked dependencies:** FakeRaftRPC/FakeStorage doubles recording calls, returning canned/mismatched results, raising OperationError.
- **Integration owner:** Member 3 (registration); M2/M4 handler owners supply factories.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.4 — public `/files` routes to Files double.

## Loop 5.5 — 2027-01-01 · Phase 5 · Node assembly + serve

- **Requirement:** A08/A10/A14; Stage 5 assembly slice (factories injected until dev sync).
- **Acceptance test:** `tests/runtime/test_assembly.py` — red first (module missing), then green incl. real TCP uvicorn serve on ephemeral port and clean shutdown.
- **Files:** `src/distributedfs/runtime/assembly.py` (`build_runtime`, `RuntimeBundle.start/aclose`, `serve`, `discover_factories`), `runtime/__main__.py` (discover→serve or honest starter exit), test (4), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close` (viva deferred).
- **Design decision:** composition over hard imports (optional factories degrade to unregistered routes, never fake success); bundle owns consensus task + HTTP client with idempotent close; __main__ starter exit preserved pre-sync so Loop 1.2 tests still pin fail-closed config behaviour.
- **Commands/results (actual):** assembly+entrypoint → 10 passed; member-3 suite + contracts → 129 passed; Ruff clean. Docker not run (absent).
- **Mocked dependencies:** fake consensus/files/storage factories, FakeClock/Events; real uvicorn TCP serve.
- **Integration owner:** Member 3; real factories pending dev sync (next increment).
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.6 — supervised sync of origin/dev (peer factories).

## Loop 5.6 — 2027-01-01 · Phase 5 · Supervised sync of origin/dev

- **Requirement:** Stage 5 integration — real peer factories instead of doubles where landed.
- **Merge:** `1039b98` (ort, clean; previewed via `merge-tree`). Base `2833cc2` (Loop 5.2 merged earlier), 53 dev-side commits / 66 files (+9,323/−31), zero conflicts, no M3-owned paths changed by dev side. Dirty shared `AGENTS.md` (unstaged, not ours) untouched — dev never modified it since base.
- **Factory verification:** M1 `build_clock/build_events` ✔; M2 `consensus.build(...)→(service,service,run,progress)` with `Progress=tuple[Role,...]` string roles ✔; M4 `storage.build/count` ✔; M4 `replication.build` **absent** (placement only) ⇒ Files routes remain unregistered until M4 lands it.
- **Adaptations (this loop's commit):** `networking/__init__.py` exports `current_trace` (M2 imports it from package); `assembly._clock_value` reads `value|_counter|counter` without mutating (Clock protocol has no getter — CR candidate to M1 steward, not changed unilaterally); `discover_factories` returns `storage_count`; `__main__` wires count + `DFS_PORT`; entrypoint test now launches real node on ephemeral port and polls `/status`.
- **Files:** merge (66 peer files, history only — no M3 edits to peer code) + `networking/__init__.py`, `runtime/assembly.py`, `runtime/__main__.py`, `tests/runtime/test_entrypoint.py`, records.
- **Student contribution:** NEXT + `close` (viva deferred).
- **Commands/results (actual):** full merged suite baseline 408 passed / 2 failed (entrypoint expectation pre-adaptation + pre-existing Windows tooling hook failure unchanged since START); after adaptations entrypoint+assembly+status → 14 passed; member-3 suite + contracts → 129 passed; Ruff clean.
- **Integration owner:** Member 3 (sync); M4 replication factory is the remaining peer dependency for /files.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.7 — cluster/faults operator scripts (host-side first; Docker absent locally).

## Loop 5.4 — 2027-01-01 · Phase 5 · Public /files routes

- **Requirement:** A01/A10 client surface; Stage 5 fourth slice.
- **Acceptance test:** `tests/runtime/test_files_routes.py` — red first (8 failed; fixture initially missing FileMetadata.index), then green.
- **Files:** `src/distributedfs/runtime/app.py` (files registration, `_request_trace`, bare error helpers), test (8), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 5.4` (viva deferred).
- **Design decision:** metadata-only registration (stores 404); created-only 200 with terminal outcomes as bare 409; declared-size oversized ⇒ 413 before handler; catalog sorted at boundary; trace from valid client header else generated, bound for handler duration.
- **Commands/results (actual):** files+dispatch+app+status → 26 passed; member-3 suite + contracts → 125 passed; Ruff clean.
- **Mocked dependencies:** FakeFiles recording calls + ambient trace, scripted outcomes/errors.
- **Integration owner:** Member 3 (registration); M4 Files implementation at dev sync.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.5 — node assembly entry point (factories + uvicorn serve + shutdown).

## Loop 4.2 — 2027-01-01 · Phase 4 · Transport drop fault

- **Requirement:** A12, E7 second arm; Stage 4 second kind (drop).
- **Acceptance test:** `tests/networking/test_drop_fault.py` — red first (drop ignored), then green. Pins: handler never invoked, no delay sleep when both rules match, clear restores.
- **Files:** `fault_tolerance/faults.py` (`drops`), `networking/transport.py` (drop gate before delay in `_apply_delay`), test (3), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 4.2` (viva deferred).
- **Design decision:** drop checked before delay (drop overrides delay per INTERFACES); immediate typed `unavailable` rather than hanging to deadline — deterministic owned-link simulation; send event still recorded (attempt happened, wire saw nothing).
- **Commands/results (actual):** drop+delay+transport+tracing → 22 passed; member-3 suite + contracts → 92 passed; Ruff clean.
- **Mocked dependencies:** FakeSleep, mock HTTP handler invocation counting via captured dict.
- **Integration owner:** Member 3; real-link proof E7 Stage 6.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 4.3 — partition matching (transport level).

## Loop 4.4 — 2027-01-01 · Phase 4 · Transport skew fault

- **Requirement:** A12/A02 groundwork, E3 setup; Stage 4 fourth kind (skew) + clear.
- **Acceptance test:** `tests/networking/test_skew_fault.py` — red first (`unexpected keyword 'wall_now'`), then green with fixed injected wall clock (exact ± offsets asserted, no real-time flakiness).
- **Files:** `networking/transport.py` (`wall_now` injection, `_wall_offset_ms`, offset only in `_record` wall field), test (3), records. `AGENTS.md` excluded.
- **Student contribution:** NEXT + `close 4.4` (viva deferred); also answered push-size query: Loop 4.3 commit = 115 insertions/3 deletions (code+tests 91/2, docs 24/1).
- **Design decision:** skew offsets emitted wall timestamps only — monotonic_ns, deadlines, timers, and traffic success untouched; M1's real Clock/Events must apply the same offset at integration (noted).
- **Commands/results (actual):** skew+networking → 29 passed; member-3 suite + contracts → 99 passed; Ruff clean.
- **Mocked dependencies:** fixed wall_now lambda, FakeSleep, mock HTTP.
- **Integration owner:** Member 3 (transport); M1 events integration pending.
- **Viva:** deferred in batch (pending) — see viva notes.
- **Next task:** Loop 5.1 — FastAPI runtime assembly foundations (doubles first).

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/lifecycle/`. E1, E2, E4 and E7. Time from stop to suspicion, election and successful service separately. Show peer progress and repaired data before declaring recovery.
