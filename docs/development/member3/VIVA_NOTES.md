# Member 3 · Viva practice

**Starting questions** — Why can timeouts only suggest failure? Why must membership stay fixed? How do partitions differ from crashes? Avoid treating a health probe as a Raft vote.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal. No completed answers or measurements yet.

## Loop 1.1 — runtime identity/timeout validation (2026-12-31)

**Status: ANSWERS PENDING.** Student chose to close the loop with viva postponed; catch-up required before Stage 3 core work. Do not treat as understood yet.

1. Why validate identity against the selected profile before serving? What breaks if `metadata-4` starts under the 3-voter development config unchecked?
2. Why `heartbeat < suspect` and `rpc < client`? Give a failure trace for each if equality/reversal were allowed.
3. Why fail closed in the loader instead of warning-and-continuing — and why keep checks in `runtime/config.py` rather than shared `NodeConfig`?

## Loop 1.2 — entry point fails closed (2026-12-31)

**Status: ANSWERS PENDING (deferred).** Student decision: skip all viva questions for now, answer them in batch after implementation. Backlog: Loops 1.1 + 1.2 (6 questions). Not yet understood — must clear before final sign-off.

1. Why no default for `DFS_CONFIG` if unset? What silent failure does that prevent?
2. Why validate in `__main__` before serving, rather than lazily on first request / FastAPI startup?
3. Why subprocess entry-point tests in addition to unit tests of `load_startup_config`? Name one bug only they catch.

## Loop 2.1 — networking envelope exchange (2026-12-31)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1 + 1.2 + 2.1 (9 questions). Not yet understood — must clear before final sign-off.

1. Why does the reply get its own `message_id`, and how are send/receive paired if IDs differ?
2. Why stamp with `clock.tick()` at send and `clock.receive(remote)` at reply — what ordering guarantee does that buy, and what does it *not* prove?
3. Why reject unknown peers before recording any event or sending bytes?

## Loop 2.2 — transport errors + deadline (2026-12-31)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1 + 1.2 + 2.1 + 2.2 (12 questions). Not yet understood — must clear before final sign-off.

1. A timeout is raised after exactly one attempt — why must the transport never retry a state-changing call itself, and what must the *caller* do instead?
2. Why is a reply with the wrong sender/trace rejected *without* merging its logical stamp or recording a receive event?
3. Why bound with both `httpx.Timeout` and `asyncio.timeout`? What did the MockTransport test reveal that a real-transport test might have hidden?

## Loop 2.3 — trace context (2026-12-31)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1 + 1.2 + 2.1 + 2.2 + 2.3 (15 questions). Not yet understood — must clear before final sign-off.

1. Why a `ContextVar` rather than a plain module/global variable or threading a parameter through every call? What does asyncio copy, and when?
2. Why does `Transport.post` bind-and-restore instead of setting the trace permanently?
3. Two unbound sibling tasks got distinct traces — why is that the *correct* behaviour, and when would it be a bug?

## Loop 3.1 — HealthMonitor suspicion (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1 + 1.2 + 2.1 + 2.2 + 2.3 + 3.1 (18 questions). Not yet understood — must clear before final sign-off.

1. Why must suspicion use injected *monotonic* time only — what breaks if wall-clock timestamps were compared across a clock skew (E3)?
2. Defend the boundary: silence `== suspect_ms` is ALIVE, `+1ns` is SUSPECTED. What happens at exactly one missed heartbeat, and why is that SAFE rather than just slow?
3. **Authorship conflict:** the working-tree `AGENTS.md` removed the student-authored-core rule while the protocol/prompt kept it, and the agent ultimately wrote this mechanism at your repeated request. How will you defend this code as your own contribution in the viva — what can you explain, and what must you still be able to reproduce/justify?

## Loop 3.2 — DOWN transition (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–3.2 (21 questions). Must clear before final sign-off.

1. Why two thresholds (`suspect`, `down`) instead of one binary alive/dead cutoff? What different decisions do SUSPECTED vs DOWN license?
2. At exactly `down_ms` of silence the peer is SUSPECTED, not DOWN — defend strict `>` again at this boundary, in terms of a false-DOWN cost.
3. `evaluate` is stateless, so renewed contact snaps DOWN → ALIVE today. Why is that wrong for rejoin safety, and what state must 3.3 add?

## Loop 3.3 — RECOVERING (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–3.3 (24 questions). Must clear before final sign-off.

1. Why is RECOVERING driven by *reported* state (last evaluate) rather than raw elapsed silence at observe time? What race does that choice create/avoid with a polling loop?
2. A second contact clears RECOVERING → ALIVE. Why is contact-count not proof of catch-up, and what must Loop 3.5's rejoin check instead?
3. A RECOVERING peer goes silent past `suspect` again — trace the exact state sequence and defend clearing the recovering flag there.

## Loop 3.4 — FaultControl storage (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–3.4 (27 questions). Must clear before final sign-off.

1. Why must a rejected `install` mutate nothing (validate-before-append)? What experiment corruption does partial mutation cause?
2. Skew "replaces" rather than accumulates and drop/partition require `ms==0` while delay requires `ms>0` — where do these rules come from and what breaks if relaxed?
3. `clear()` is idempotent and empties *all* rules — why is that the right trial-boundary semantics for E1–E7 evidence?

## Loop 3.5 — Recovery.rejoin gate (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–3.5 (30 questions). Must clear before final sign-off.

1. Why must rejoin poll progress *and* run repair *and* re-confirm progress — what failure does each step catch that the others miss?
2. The deadline fires while still lagging: why fail closed with `unavailable` instead of returning and letting the node serve while catching up in background?
3. Repair raises: trace exactly what the caller sees and what state the node remains in. Why is "serve anyway, repair eventually" unsafe for E4 evidence?

## Loop 4.1 — delay fault wiring (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–4.1 (33 questions). Must clear before final sign-off.

1. Why is the delay sleep *inside* `asyncio.timeout(rpc_ms)` and capped at `rpc_ms` — what would E7 observe if it were outside/uncapped?
2. Multiple matching delay rules take the maximum, applied once. Defend max vs sum vs first-match against the INTERFACES wording.
3. Delay is outbound-only from this node. How does a *reply* ever get delayed in a two-node experiment, and who installs what?

## Loop 4.2 — drop fault (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–4.2 (36 questions). Must clear before final sign-off.

1. Drop overrides delay and fails immediately as `unavailable` — why not simulate a real lost packet by hanging until the RPC deadline? What does each choice do to E7 timing evidence?
2. The send event is recorded although nothing reached the wire. Is that honest evidence or a lie in the trace? Defend with the message_id pairing rule.
3. A drop raises `unavailable`, not `timeout`: what must the *caller* conclude differently about outcome-unknown vs definitely-not-sent?

## Loop 4.3 — partition fault (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–4.3 (39 questions). Must clear before final sign-off.

1. A partition rule on *one* node only cuts its outbound traffic. Trace what a full E2 minority/majority split requires across all eight nodes, and why one-directional installs would corrupt the evidence.
2. Partition and drop both fail `unavailable` with nothing sent — why keep them as distinct kinds at all? What different experiment does each represent?
3. Admin routes must stay reachable during a partition (to clear it). Why does outbound-only matching guarantee that, and where must the Stage-5 route layer be careful not to break it?

## Loop 4.4 — skew fault (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–4.4 (42 questions). Must clear before final sign-off.

1. Skew shifts wall timestamps but traffic/timers are unaffected — trace exactly which E3 observations this enables (inversions) and why monotonic durations stay honest.
2. Why must skew never touch `monotonic_ns` or deadlines? What false evidence would a shifted monotonic clock create in E1/E4 timing?
3. The offset lives in transport `_record`. When M1's real Events lands, where else must the same offset apply, and what breaks if only one place applies it?

## Loop 5.1 — health + admin routes (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.1 (45 questions). Must clear before final sign-off.

1. Malformed envelope ⇒ bare 400, parsed-but-invalid ⇒ enveloped ErrorResponse. Why does that distinction matter to a peer's parser, and where is it implemented?
2. The health sender's logical stamp is merged only after sender/action validation. What attack/fault does pre-validation merging enable?
3. Why must DELETE /admin/faults stay reachable while a partition blocks all outbound peer calls — trace the exact call path that guarantees it?

## Loop 5.2 — status assembly (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.2 (48 questions). Must clear before final sign-off.

1. Status is a *local* view (followers answer too, stores null Raft fields). Why must it never be routed through the leader or consensus?
2. No progress source ⇒ default `follower/0/None`. Why is inventing a plausible leader hint here dangerous for E1 evidence?
3. `logical` is read via an injected holder because the Clock protocol has no getter. Is widening the shared protocol the right fix, or is composition correct? Who owns that decision?

## Loop 5.3 — internal dispatch (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.3 (51 questions). Must clear before final sign-off.

1. Vote requires sender==candidate and append sender==leader — what spoofing/confusion does each check prevent, and why must they run before `clock.receive`?
2. A storage ack naming the wrong node (or a blob not matching the key) becomes enveloped `corrupt` 502 at the M3 boundary. Why check results you didn't produce?
3. Raft routes exist only on voters, storage routes only on stores (404 otherwise). Why is route *absence* safer than a handler that always errors?

## Loop 5.4 — public files routes (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.4 (54 questions). Must clear before final sign-off.

1. Only `created` is a 200 from POST /files; conflicts are bare 409. Why must a replayed identical create return the *original* result shape, and who guarantees that (runtime or M4)?
2. Oversized is rejected from the declared `size` field before M4 verifies bytes/digest. What could a lying client still force, and where is the real byte bound enforced?
3. Catalog sorting at the M3 boundary vs trusting M4's order: which owner should guarantee the contract, and what breaks if tests only use a well-ordered double?

## Loop 5.5 — node assembly (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.5 (57 questions). Must clear before final sign-off.

1. `aclose()` cancels the consensus task and suppresses only `CancelledError`. Why must shutdown await cancellation completion rather than fire-and-forget, and what leaks otherwise?
2. Absent peer factories mean routes are *unregistered* (404), not stubbed successes. Why is honest absence safer for integration evidence?
3. `__main__` discovers factories dynamically instead of importing peer packages at module top. What breaks at import time on an unsynced branch if you do the naive import?

## Loop 5.6 — dev sync + factory adaptation (2027-01-01)

**Status: ANSWERS PENDING (deferred in batch).** Backlog: Loops 1.1–5.6 (60 questions). Must clear before final sign-off.

1. The merge was clean textually — what *semantic* conflicts can a clean merge still hide, and which tests exposed/didn't expose them here?
2. M1's Clock has no logical getter, so assembly reads `_counter`. Why is private-attribute coupling a contract smell, and what is the correct contract-change path?
3. M4's `replication.build` is absent, so `/files` 404s on a healthy node. Why is honest absence better evidence than a stub Files double in production assembly?
