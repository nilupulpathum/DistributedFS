# Member 1 · Time, ordering and clients

DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner.

**Your contribution** — Make a file creation trace understandable when wall clocks disagree. Deliver the CLI and client evidence that expose the other mechanisms. See [requirements](../REQUIREMENTS.md) and [brief mapping](../TRACEABILITY_MATRIX.md) for A02, A11, A13, P3. Personally implement and defend Lamport updates, distributed ordering and clock comparisons. Agents can help with test design, scaffolding, guidance and review.

## Start on member1

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch -c member1 origin/main --no-track
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client
```

Use the creation command only for a new branch. If already published, use `git switch --track origin/member1`. For an existing local branch use `git switch member1`. Build installs dependencies. Rebuild after edits. For host tests use Python 3.12, `python -m venv .venv`, activate per [Docker setup](../DOCKER_SETUP.md), then `python -m pip install -r requirements-dev.txt -e .` and `python -m pytest -q tests/contracts tests/ordering tests/observability tests/client`. Initially only contract tests run.

Open the cloned root in your preferred coding agent. Paste the full [Member 1 prompt](../agent-prompts/MEMBER_1_PROMPT.md). Verify its role lock before development.

## Exact write boundary

`src/distributedfs/ordering/`, `src/distributedfs/observability/`, `src/distributedfs/client/`, `tests/ordering/`, `tests/observability/`, `tests/client/`, `scripts/workload.py`, `scripts/demo.py`, `docs/development/MEMBER_1_PLAN.md`.

Everything else is read-only, including common/, other tests, plans, instructions and dependency files. Follow [ownership](../OWNERSHIP.md) and [one-loop rules](../AGENT_DEVELOPMENT_PROTOCOL.md). Do not implement another person's work or silently change a contract.

## Your development sequence

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/ordering/` | Define skewed send/receive fixtures | Fixed UUID pairs | Known causal edges and a reversed physical pair are independently checkable |
| 2 | `src/distributedfs/ordering/` | Student implements local and send ticks, then receive and restart persistence in separate loops | Clock, temporary volume | Receive from a larger counter advances past it, restart never reuses a stamp |
| 3 | `src/distributedfs/observability/` | Record JSONL and reconstruct ordered traces | EventRecord, synthetic pairs | Tie by node ID, flag missing pairs, compare skewed baseline |
| 4 | `src/distributedfs/client/` | Build CLI parsing, then each command separately | Mock API and ErrorResponse | Leader hints bounded, same UUID on retry, verified output and errors |
| 5 | `scripts/workload.py` | Drive two writers with a common start barrier | CLI fixture | Both timestamped outcomes retained including read values |
| 6 | `scripts/demo.py` | Collect trace comparison and timing evidence | M3 controls | Repeat E3 with equal workloads and report overhead |

These stages may span several commits. Start with one increment. Define message-pair fixtures with physical inversions and an injectable clock. Refine the [personal plan](../development/MEMBER_1_PLAN.md) before editing production code.

## Interfaces, independent work and integration

Provide Clock.tick/receive and Events.record via ordering.build_clock and observability.build_events. Consume POST /files, GET /files, GET /files/{filename} and GET /status. M3 owns the transport hooks. See [exact contracts](../INTERFACES.md) and [Python signatures](../../src/distributedfs/common/protocols.py).

Use a fake wall and monotonic source, fixed UUIDs, a temporary event sink and HTTPX MockTransport returning a leader hint, timeout and committed result. Keep all doubles under your test paths.

Give M3 sample EventRecord lines and counter persistence expectations. Confirm the upload and error shapes with M4. Give all members the trace and client-history format. If an interface is missing, document the gap and request approval before changing it.

## Verification and viva

- Test checklist — Local, equal and higher incoming times, concurrent ticks, duplicate IDs in a trace, wall skew, missing receives, restart counter durability, timeout and leader redirect, damaged download and unwritable output.
- Demonstrate E0, E3 and E5. Correlate both endpoints by message ID, show a negative wall-time difference and a positive logical difference. Measure tracing cost separately from skew. Use [measurement procedures](../TESTING_AND_DEMO.md).
- Viva practice — Why does a smaller Lamport value fail to prove causation? How do you break ties? Why use a monotonic timer for durations? Avoid subtracting timers from different nodes.

## Before a pull request

- [ ] Review personal authorship, lock, branch and changed paths.
- [ ] Meet the exit condition for this slice, including regression tests and real results.
- [ ] Update plan, list integration dependencies and disclose unfinished work.
- [ ] Commit one small change, request explicit push approval and wait.
- [ ] Follow [Git review](../GIT_WORKFLOW.md). Supply reproducible evidence and request adjacent-owner review. For final sign-off, complete all stages, own report section and viva rehearsal.
