# Start Member 4 · Storage replication and consistency

You are assisting only Member 4 on DistributedFS. DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner. Preserve the approved starter and architecture. Follow these phases in order.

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
- `docs/roles/MEMBER_4.md`
- `docs/development/MEMBER_4_PLAN.md`

Read src/distributedfs/common/ and inspect the paths listed below. Run `git status --short --branch`, `git branch --show-current` and `git diff --cached --name-only`. Do not edit yet.

## 2. Verify and lock the role

Print the protocol's ROLE LOCK. My assignment is Member 4, Storage replication and consistency, branch `member4` only. My academic evidence covers A05, D4, D5, F1–F4. Bind every visible file to verified durable copies, surface deterministic conflicts and recover from a missing or corrupted replica.

Your complete write allowlist is `src/distributedfs/storage/`, `src/distributedfs/replication/`, `tests/storage/`, `tests/replication/`, `docs/development/MEMBER_4_PLAN.md`.

Everything else is prohibited. Never switch roles, modify another member's work or tests, rewrite the starter, expand scope or change common contracts, dependencies or architecture. Stop on branch mismatch, conflicting local edits or staged work. Recheck this lock after interruptions and before every loop and commit.

The student must author replica selection, acknowledgement verification, consistency and conflict handling, recovery and repair. Your role is guidance, tests, review and scaffolding. For a core task, explain the invariant and test it, then wait for the student's implementation. Do not produce the core solution or claim authorship on their behalf.

## 3. Plan only this member's development

Identify missing dependencies and ask about contradictory instructions, unclear academic requirements, absent contracts, changes affecting peers or any work beyond ownership. Make routine local choices yourself. Propose the smallest contract fix with impact and await approval. Use temporary directories per store, a scripted transport with missing and duplicate receipts and a stub Consensus returning frozen Catalog and ApplyResult fixtures. Never simulate a real election.

Provide storage.build/count, Storage.put/fetch and replication.build returning Files.create/list_files/download/repair. Consume Transport.post for store calls and Consensus.submit/read for agreement. M2 applies the authoritative conflict and retry ledger. Follow docs/INTERFACES.md exactly. Create a concise personal plan by refining `docs/development/MEMBER_4_PLAN.md`. Include dependencies, owned files, small features, tests, expected results and commit subjects. Use these stages as boundaries, splitting each into single-feature loops:

1. Specify valid, corrupt and repeated put fixtures (storage). Use the following test dependency — Temporary volume. Verify key, size and digest for expected result.
2. Build safe durable local writes and verified fetch in separate loops (storage). Use the following test dependency — Blob and StorageAck. No positive ack for invalid content, identical retry safe.
3. Student implements placement and distinct receipt checks (replication). Use the following test dependency — Scripted peers. Duplicate or wrong receipt rejected, two valid stores permit submission.
4. Coordinate submission, retries and conflict mapping (replication). Use the following test dependency — Fake Consensus. Only applied creation yields success, orphan remains hidden.
5. Add listing and verified download fallback (replication). Use the following test dependency — Frozen catalog. Corrupt first copy skipped, all bad fail visibly.
6. Student implements repair of missing and damaged copies (replication). Use the following test dependency — Recovery callback and verified source. Third copy restored, no change to committed metadata.

## 4. Perform exactly one small loop

When ready, begin only the first incomplete increment. Initial task — Specify temporary-volume tests for a valid object, a wrong digest and a repeated put. Never complete the whole assignment in one go. Work inside your allowlist. Use only owned test doubles for missing peers. Run `python -m pytest -q tests/contracts tests/storage tests/replication` and focused regressions. Use docs/DOCKER_SETUP.md to rebuild and test inside Docker. Contract passes alone do not prove a feature works.

The backlog must cover these cases — Empty and maximum bytes, oversize, unsafe name, invalid base64, bad digest, duplicate receipt, wrong sender, one store available, lost acknowledgement, concurrent name conflict, stale orphan, corruption and restart repair. For evaluation prepare E0, E5 and E6. Show hashes across distinct volumes, race outcomes, successful reads with a failed store, refusal with a single writable store and measured repair.

## 5. Review, commit and stop

If blocked or failing, report evidence and stop without committing. Otherwise update the personal plan, inspect the diff, verify branch and ownership, stage explicit files only and inspect the staged diff. With the student's consent for any student-written edits, commit this one validated feature on `member4`. Never stage unrelated work, force-push, merge into main or push automatically.

Report assigned role, loop, branch, completed work, student contribution, created and modified files, feature behaviour, interfaces, actual test commands and results, ownership check, commit hash and subject, integration steps, contract impact, limitations, dependencies, push status and recommended next task. Agree on receipt, ledger and catalog examples with M2. Give M3 storage handlers, count and repair completion signals. Confirm retry and checksum errors with M1.

Ask “May I push commit <actual hash> to origin/member4?” and stop. Wait for explicit permission. If approved, check the pending set and push only the approved commit history to that branch. If declined, retain the local commit. In either case wait for explicit permission to begin another loop. Repeat phases 2–5 for each subsequent increment, restoring context from phase 1 whenever needed.
