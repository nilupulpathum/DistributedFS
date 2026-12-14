# Member 3 · Fault tolerance and Docker runtime

DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner.

**Your contribution** — Run isolated containers, expose controlled faults and show measurable detection and verified catch-up without changing voter membership. See [requirements](../REQUIREMENTS.md) and [brief mapping](../TRACEABILITY_MATRIX.md) for A04, A08–A10, A12, A14–A15, A23, A27. Personally implement and defend failure suspicion, recovery transitions, failover coordination and rejoin checks. Agents can help with test design, scaffolding, guidance and review.

## Start on member3

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch -c member3 origin/dev --no-track
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration/lifecycle -m "not cluster"
```

Use the creation command only for a new branch. If already published, use `git switch --track origin/member3`. For an existing local branch use `git switch member3`. Build installs dependencies. Rebuild after edits. For host tests use Python 3.12, `python -m venv .venv`, activate per [Docker setup](../DOCKER_SETUP.md), then `python -m pip install -r requirements-dev.txt -e .` and `python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration/lifecycle -m "not cluster"`. Initially only contract tests run.

Open the cloned root in your preferred coding agent. Paste the full [Member 3 prompt](../agent-prompts/MEMBER_3_PROMPT.md). Verify its role lock before development. START is read-only. Approve the plan, then use NEXT for one increment. Recover with RESUME, [progress](../development/member3/PROGRESS.md) and [viva notes](../development/member3/VIVA_NOTES.md). Use a host Python environment for the Git checks. Review the [optional hook](../GIT_WORKFLOW.md) before enabling it.

## Exact write boundary

`src/distributedfs/fault_tolerance/`, `src/distributedfs/networking/`, `src/distributedfs/runtime/`, `tests/fault_tolerance/`, `tests/networking/`, `tests/runtime/`, `tests/integration/lifecycle/`, `Dockerfile`, `compose.yaml`, `.dockerignore`, `scripts/cluster.py`, `scripts/faults.py`, `config/development.json`, `config/demonstration.json`, `tests/integration/conftest.py`, `docs/development/member3/`.

Everything else is read-only, including common/, other tests, plans, instructions and dependency files. Follow [ownership](../OWNERSHIP.md) and [one-loop rules](../AGENT_DEVELOPMENT_PROTOCOL.md). Do not implement another person's work or silently change a contract.

## Your development sequence

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/runtime/` | Check profile, identity and timeout invariants | NodeConfig, Compose | Reject missing or mismatched identity before serving |
| 2 | `src/distributedfs/networking/` | Build one envelope exchange, then error and deadline paths | Clock and events doubles | Requests and replies traced, timeouts bounded |
| 3 | `src/distributedfs/fault_tolerance/` | Student implements suspicion states and rejoin gates incrementally | Controllable time and fake progress | One missed heartbeat does not declare permanent failure |
| 4 | `scripts/faults.py` | Add delay, drop, partition, skew and clear in separate loops | Transport gates, admin handlers | Cross edges blocked both ways, clear restores communication |
| 5 | `scripts/cluster.py` | Wire lifecycle and service factories incrementally | Docker and peer exports | Profiles start in distinct projects and preserve per-node volumes |
| 6 | `tests/integration/lifecycle/` | Exercise failure and rejoin across real containers | Reviewed services | E1, E2, E4 and E7 retain timing evidence |

These stages may span several commits. Start with one increment. Test identity, profile and timeout configuration against the actual Compose service names. Refine the [personal plan](../development/member3/PLAN.md) before editing production code.

## Interfaces, independent work and integration

Provide Transport.post, Status.current, HealthMonitor.observe/evaluate, Recovery.rejoin and FaultControl.install/clear. Assemble M1, M2 and M4 factories, register the REST table, expose progress and apply time bounds. See [exact contracts](../INTERFACES.md) and [Python signatures](../../src/distributedfs/common/protocols.py).

Inject a deterministic monotonic source, stub Clock and Events, scripted RaftRPC progress, a Files.repair double and mock HTTP responses. Use temporary paths, never a shared data volume. Keep all doubles under your test paths.

Give M1 trace context and host ports, M2 sender validation and deadlines, M4 storage routing and repair scheduling. Coordinate reviewed integration tests with all owners. If an interface is missing, document the gap and request approval before changing it.

## Verification and viva

- Test checklist — Unknown IDs, malformed envelopes, deadline boundary, false suspicion, slow replies, recovery while lagging, admin reachability during partition, successful clear, failed dependency startup and isolated volumes.
- Demonstrate E1, E2, E4 and E7. Time from stop to suspicion, election and successful service separately. Show peer progress and repaired data before declaring recovery. Use [measurement procedures](../TESTING_AND_DEMO.md).
- Viva practice — Why can timeouts only suggest failure? Why must membership stay fixed? How do partitions differ from crashes? Avoid treating a health probe as a Raft vote.

## Before a pull request

Target `dev` from `member3`. Maintain `tests/integration/lifecycle/` and share fixtures through M3. Run `python scripts/check_ownership.py --member 3` on the staged change. Attach [sanitized evidence](../results/README.md) when available.

- [ ] Review personal authorship, lock, branch and changed paths.
- [ ] Meet the exit condition for this slice, including regression tests and real results.
- [ ] Update plan, progress and viva notes, list integration dependencies and disclose unfinished work.
- [ ] Commit one small change, request explicit push approval and wait.
- [ ] Follow [Git review](../GIT_WORKFLOW.md). Supply reproducible evidence and request adjacent-owner review. For final sign-off, complete all stages, own report section and viva rehearsal.
