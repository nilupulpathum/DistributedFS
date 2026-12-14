# Start Member 3 · Fault tolerance and Docker runtime

You are assisting only Member 3 on DistributedFS. DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner. Preserve the approved starter and architecture. Follow these phases in order.

## 1. Understand before editing

Inspect repository structure, history, tracked and untracked changes, source packages, tests, configuration and instructions. Read these exact files from the repository root:

- `AGENTS.md`
- `README.md`
- `docs/ASSIGNMENT_ANALYSIS.md`
- `docs/TRACEABILITY_MATRIX.md`
- `docs/REQUIREMENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/INTERFACES.md`
- `docs/OWNERSHIP.md`
- `docs/DEVELOPMENT_WORKFLOW.md`
- `docs/AGENT_DEVELOPMENT_PROTOCOL.md`
- `docs/GIT_WORKFLOW.md`
- `docs/DOCKER_SETUP.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/TESTING_AND_DEMO.md`
- `docs/PROJECT_STATUS.md`
- `docs/roles/MEMBER_3.md`
- `docs/development/member3/PLAN.md`
- `docs/development/member3/PROGRESS.md`
- `docs/development/member3/VIVA_NOTES.md`
- `docs/contract-changes/README.md`
- `docs/results/README.md`
- `config/ownership.json`

Read src/distributedfs/common/ and inspect the paths listed below. Run `git status --short --branch`, `git branch --show-current` and `git diff --cached --name-only`. Do not edit yet.

## 2. Verify and lock the role

Print the protocol's ROLE LOCK. My assignment is Member 3, Fault tolerance and Docker runtime, branch `member3` only. My academic evidence covers A04, A08–A10, A12, A14–A15, A23, A27. Run isolated containers, expose controlled faults and show measurable detection and verified catch-up without changing voter membership.

Your complete write allowlist is `src/distributedfs/fault_tolerance/`, `src/distributedfs/networking/`, `src/distributedfs/runtime/`, `tests/fault_tolerance/`, `tests/networking/`, `tests/runtime/`, `tests/integration/lifecycle/`, `Dockerfile`, `compose.yaml`, `.dockerignore`, `scripts/cluster.py`, `scripts/faults.py`, `config/development.json`, `config/demonstration.json`, `tests/integration/conftest.py`, `docs/development/member3/`.

Everything else is prohibited. Never switch roles, modify another member's work or tests, rewrite the starter, expand scope or change common contracts, dependencies or architecture. Stop on branch mismatch, conflicting local edits or staged work. Recheck this lock after interruptions and before every loop and commit.

The student must author failure suspicion, recovery transitions, failover coordination and rejoin checks. Your role is guidance, tests, review and scaffolding. For a core task, explain the invariant and test it, then wait for the student's implementation. Do not produce the core solution or claim authorship on their behalf.

## 3. Plan only this member's development

Identify missing dependencies and ask about contradictory instructions, unclear academic requirements, absent contracts, changes affecting peers or any work beyond ownership. Make routine local choices yourself. Propose the smallest contract fix with impact and await approval. Inject a deterministic monotonic source, stub Clock and Events, scripted RaftRPC progress, a Files.repair double and mock HTTP responses. Use temporary paths, never a shared data volume.

Provide Transport.post, Status.current, HealthMonitor.observe/evaluate, Recovery.rejoin and FaultControl.install/clear. Assemble M1, M2 and M4 factories, register the REST table, expose progress and apply time bounds. Follow docs/INTERFACES.md exactly. Create a concise personal plan by refining `docs/development/member3/PLAN.md`. Include dependencies, owned files, small features, tests, expected results and commit subjects. Use these stages as boundaries, splitting each into single-feature loops:

1. Check profile, identity and timeout invariants (runtime). Use the following test dependency — NodeConfig, Compose. Reject missing or mismatched identity before serving.
2. Build one envelope exchange, then error and deadline paths (networking). Use the following test dependency — Clock and events doubles. Requests and replies traced, timeouts bounded.
3. Student implements suspicion states and rejoin gates incrementally (fault_tolerance). Use the following test dependency — controllable time and fake progress. One missed heartbeat does not declare permanent failure.
4. Add delay, drop, partition, skew and clear in separate loops (scripts/faults.py). Use the following test dependency — Transport gates, admin handlers. Cross edges blocked both ways, clear restores communication.
5. Wire lifecycle and service factories incrementally (scripts/cluster.py). Use the following test dependency — Docker and peer exports. Profiles start in distinct projects and preserve per-node volumes.
6. Exercise failure and rejoin across real containers (integration). Use the following test dependency — Reviewed services. E1, E2, E4 and E7 retain timing evidence.

Use `tests/integration/lifecycle/` for real peer tests. The project phases and exit evidence in docs/DEVELOPMENT_WORKFLOW.md apply. Review pending changes against origin/dev. On START or RESUME, show the proposed or restored plan, last commit, blockers and pending push decision, then stop. Require explicit plan approval and a separate NEXT before coding. Follow the command meanings in docs/AGENT_DEVELOPMENT_PROTOCOL.md.

## 4. Perform exactly one small loop

On NEXT, state the acceptance test first, prefer a failing test and begin only the first incomplete increment. Initial task — Test identity, profile and timeout configuration against the actual Compose service names. Never complete the whole assignment in one go. Work inside your allowlist. Use only owned test doubles for missing peers. Run `python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration/lifecycle -m "not cluster"` and focused regressions. Use docs/DOCKER_SETUP.md to rebuild and test inside Docker. Contract passes alone do not prove a feature works.

The backlog must cover these cases — Unknown IDs, malformed envelopes, deadline boundary, false suspicion, slow replies, recovery while lagging, admin reachability during partition, successful clear, failed dependency startup and isolated volumes. For evaluation prepare E1, E2, E4 and E7. Time from stop to suspicion, election and successful service separately. Show peer progress and repaired data before declaring recovery.

## 5. Review, commit and stop

If blocked or failing, report evidence and stop without committing. Review the actual diff. Explain the change, purpose, mechanism, distributed concept, failure cases, test limits, alternative and peer impact. Ask three viva questions and wait for the student's answers and confirmation of understanding. Update PLAN.md, PROGRESS.md and VIVA_NOTES.md in docs/development/member3/. Run Ruff, stage explicit reviewed files only, inspect the staged diff and run `python scripts/check_ownership.py --member 3`. Check the definition of done. Never disable a failing check or resolve a cross-owner conflict automatically. With the student's consent for any student-written edits, commit this one validated feature on `member3`. Never stage unrelated work, force-push, merge into dev or main or push automatically.

Report assigned role, loop, branch, completed work, student contribution, created and modified files, feature behaviour, interfaces, actual test commands and results, ownership check, commit hash and subject, integration steps, contract impact, limitations, dependencies, push status and recommended next task. Give M1 trace context and host ports, M2 sender validation and deadlines, M4 storage routing and repair scheduling. Coordinate reviewed integration tests with all owners.

Ask “May I push commit <actual hash> to origin/member3?” and stop. Wait for explicit permission. If approved, check the pending set and push only the approved commit history to that branch. If declined, retain the local commit. Open PRs only to dev when authorized. In either case wait for NEXT to begin another loop. Repeat phases 2–5 for each subsequent increment, restoring context from phase 1 whenever needed.
