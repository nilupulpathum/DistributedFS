# Member 3 plan · Fault tolerance and Docker runtime

Branch `member3`. Loop 1.1 completed locally (push pending student permission; viva answers pending — see [viva notes](VIVA_NOTES.md)). Preserve [role boundaries](../../OWNERSHIP.md).

**Completed** — Loop 1.1: identity, profile and timeout invariants (`21a3b5a`). Loop 1.2: loader wired into `runtime/__main__.py` — fails closed on missing/mismatched `DFS_NODE`/`DFS_CONFIG`, deliberate starter exit only after validation passes.

**Completed (2.1)** — Networking envelope exchange happy path: `networking/transport.py` (`EnvelopeTransport.post`, `build_transport`), wrap/stamp/record/validate/unwrap over mock HTTP with Clock/Events doubles.

**Completed (2.2)** — Error mapping + `rpc_ms` deadline: enveloped/bare/fallback `OperationError` mapping, reply sender/trace validation (invalid stamps never merged), single-attempt rule.

**Completed (2.3)** — Trace context: `networking/tracing.py` (`current_trace`/`bind`/`reset` over a `ContextVar`); `Transport.post` binds its trace for the call and restores after. Stage 2 exit met (traced, bounded).

**Completed (3.1)** — HealthMonitor first transition: `ALIVE → SUSPECTED` after `suspect_ms` on injected monotonic time (`fault_tolerance/health.py`). Disclosure: implemented by agent after student repeatedly requested it, under the updated working-tree `AGENTS.md` (student-authorship bullet removed, uncommitted shared-path edit — **not** committed here); protocol/prompt still describe Stage 3 as student-authored. Conflict recorded in PROGRESS/VIVA.

**Completed (3.2)** — `SUSPECTED → DOWN` after `down_ms` of silence (strict >, boundary stays SUSPECTED); stateless three-way classification in `evaluate`.

**Completed (3.3)** — `RECOVERING` on renewed contact after reported SUSPECTED/DOWN; second contact clears to ALIVE; renewed silence re-reports SUSPECTED/DOWN. HealthMonitor state machine complete.

**Completed (3.4)** — FaultControl container: `LocalFaultControl.install/clear/rules/wall_offset_ms` with INTERFACES validation (delay>0, drop/partition==0, skew!=0/no-peers; configured non-self distinct peers; rejected installs mutate nothing).

**Completed (3.5)** — Recovery.rejoin gate: poll progress → repair once → confirm progress; deadline/repair/regression all fail closed as `unavailable`. Stage 3 exit met (suspicion, DOWN, RECOVERING, storage, rejoin gate).

**Completed (4.1)** — Transport delay wiring: `delay_ms_for` max-matching, sleep injected and inside the `rpc_ms` deadline, capped at budget.

**Completed (4.2)** — Drop kind: `drops()` matching, gate before delay (overrides), fail `unavailable` with nothing sent; clear restores.

**Completed (4.3)** — Partition matching: `partitions()` + transport block gate (after drop, before delay); reciprocal-install both-directions test pinned.

**Completed (4.4)** — Skew kind: transport `wall_now` injection, skew offsets event wall timestamps only; monotonic/timers/traffic untouched; clear restores.

**Completed (5.1)** — FastAPI foundations: `build_app` with enveloped `/internal/health` ping→pong (bare-400 malformed, enveloped-invalid sender/action, stamp merged only after validation) and bare `/admin/faults` POST/DELETE wired to `LocalFaultControl`.

**Completed (5.2)** — Status assembly: `LocalStatus` (voter progress pass-through, storage nulls + count, monitor peers, logical holder) + optional bare `GET /status` route.

**Completed (5.3)** — Internal dispatch: role-gated raft (voters) + storage (stores) routes via shared envelope pipeline (strict parse, sender/role/semantic checks, result identity checks, enveloped error mapping).

**Completed (5.4)** — Public files routes: metadata-only bare POST (created 200 / conflict 409 / malformed 400 / oversized 413), sorted GET catalog, GET blob (404 missing), X-Trace-Id bound or generated.

**Completed (5.5)** — Node assembly: `build_runtime`/`RuntimeBundle` (factory injection, consensus task lifecycle, owned HTTP client), uvicorn `serve`, `__main__` discovery with honest starter exit until factories land on this branch.

**Completed (5.6)** — Synced `origin/dev` (merge `1039b98`, clean, 66 peer files; ahead-3 loops 5.3–5.5 preserved). Real factories verified against assembly signatures; adaptations: `current_trace` package export, clock logical holder (`_counter` fallback — contract gap for CR to M1), storage count wiring, `DFS_PORT`, entrypoint serve test. M4 `replication.build` still absent on dev ⇒ `/files` stays unregistered honestly.

**Next increment (5.7)** — Cluster lifecycle scripts: `scripts/cluster.py` start/status/stop wrappers (distinct dev/demo projects, preserved volumes) and `scripts/faults.py` admin client (partition installs reciprocal cross-pair rules; clear-all). Requires Docker for live proof — host-side parsing/unit tests first.

**Viva debt** — Loops 1.1, 1.2, 2.1 answers deferred by student decision until after implementation; must be completed before final sign-off (see [viva notes](VIVA_NOTES.md)).

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/runtime/` | Check profile, identity and timeout invariants | NodeConfig, Compose | Reject missing or mismatched identity before serving |
| 2 | `src/distributedfs/networking/` | Build one envelope exchange, then error and deadline paths | Clock and events doubles | Requests and replies traced, timeouts bounded |
| 3 | `src/distributedfs/fault_tolerance/` | Student implements suspicion states and rejoin gates incrementally | Controllable time and fake progress | One missed heartbeat does not declare permanent failure |
| 4 | `scripts/faults.py` | Add delay, drop, partition, skew and clear in separate loops | Transport gates, admin handlers | Cross edges blocked both ways, clear restores communication |
| 5 | `scripts/cluster.py` | Wire lifecycle and service factories incrementally | Docker and peer exports | Profiles start in distinct projects and preserve per-node volumes |
| 6 | `tests/integration/lifecycle/` | Exercise failure and rejoin across real containers | Reviewed services | E1, E2, E4 and E7 retain timing evidence |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Inject a deterministic monotonic source, stub Clock and Events, scripted RaftRPC progress, a Files.repair double and mock HTTP responses. Use temporary paths, never a shared data volume.

**Validation** — `python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration/lifecycle -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/lifecycle/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
