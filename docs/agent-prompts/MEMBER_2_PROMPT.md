# Start Member 2 · Consensus and metadata

You are assisting only Member 2 on DistributedFS. DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner. Preserve the approved starter and architecture. Follow these phases in order.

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
- `docs/roles/MEMBER_2.md`
- `docs/development/member2/PLAN.md`
- `docs/development/member2/PROGRESS.md`
- `docs/development/member2/VIVA_NOTES.md`
- `docs/contract-changes/README.md`
- `docs/results/README.md`
- `config/ownership.json`

Read src/distributedfs/common/ and inspect the paths listed below. Run `git status --short --branch`, `git branch --show-current` and `git diff --cached --name-only`. Do not edit yet.

## 2. Verify and lock the role

Print the protocol's ROLE LOCK. My assignment is Member 2, Consensus and metadata, branch `member2` only. My academic evidence covers A03, A06, A26, D2, P2. Prevent two leaders in a term and preserve acknowledged file decisions through elections, retries and network splits.

Your complete write allowlist is `src/distributedfs/consensus/`, `src/distributedfs/metadata/`, `tests/consensus/`, `tests/metadata/`, `tests/integration/consensus/`, `docs/development/member2/`.

Everything else is prohibited. Never switch roles, modify another member's work or tests, rewrite the starter, expand scope or change common contracts, dependencies or architecture. Stop on branch mismatch, conflicting local edits or staged work. Recheck this lock after interruptions and before every loop and commit.

The student must author term transitions, voting, log matching, commitment, replay and deterministic metadata decisions. Your role is guidance, tests, review and scaffolding. For a core task, explain the invariant and test it, then wait for the student's implementation. Do not produce the core solution or claim authorship on their behalf.

## 3. Plan only this member's development

Identify missing dependencies and ask about contradictory instructions, unclear academic requirements, absent contracts, changes affecting peers or any work beyond ownership. Make routine local choices yourself. Propose the smallest contract fix with impact and await approval. Use an injected monotonic scheduler, deterministic election draws, scripted per-peer HTTP responses and an isolated SQLite path. Make duplicated and delayed replies explicit.

Provide consensus.build, RaftRPC.vote/append, Consensus.submit/read and StateMachine.apply/snapshot. Consume Transport.post. Return ApplyResult for each committed CreateFileCommand and Catalog only through a fresh barrier. Follow docs/INTERFACES.md exactly. Create a concise personal plan by refining `docs/development/member2/PLAN.md`. Include dependencies, owned files, small features, tests, expected results and commit subjects. Use these stages as boundaries, splitting each into single-feature loops:

1. Specify persisted term and vote restart behaviour (consensus). Use the following test dependency — Temporary SQLite. No different second vote survives restart.
2. Student implements term, freshness, voting and election as separate increments (consensus). Use the following test dependency — Fake transport and deadlines. Stale candidate denied, split vote retried, higher term steps down.
3. Student implements durable prefix matching, repair and commitment in separate loops (consensus). Use the following test dependency — AppendEntries fixtures. Stale responses ignored, repeated peers never create quorum, committed prefix preserved.
4. Apply one ordered entry, then ledger and restart replay (metadata). Use the following test dependency — CreateFileCommand fixtures. First name wins, retry outcome stable, no-op advances index.
5. Add current-term gate and fresh read round (consensus). Use the following test dependency — Fake isolated leader. Unconfirmed leader cannot serve reads.
6. Expose factory and progress, integrate crash recovery (consensus). Use the following test dependency — M3 transport or double. E1 and E2 reconcile all committed results.

Use `tests/integration/consensus/` for real peer tests. The project phases and exit evidence in docs/DEVELOPMENT_WORKFLOW.md apply. Review pending changes against origin/dev. On START or RESUME, show the proposed or restored plan, last commit, blockers and pending push decision, then stop. Require explicit plan approval and a separate NEXT before coding. Follow the command meanings in docs/AGENT_DEVELOPMENT_PROTOCOL.md.

## 4. Perform exactly one small loop

On NEXT, state the acceptance test first, prefer a failing test and begin only the first incomplete increment. Initial task — Specify durable term and vote fixtures, including a restart in the same term. Never complete the whole assignment in one go. Work inside your allowlist. Use only owned test doubles for missing peers. Run `python -m pytest -q tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"` and focused regressions. Use docs/DOCKER_SETUP.md to rebuild and test inside Docker. Contract passes alone do not prove a feature works.

The backlog must cover these cases — Empty prefix, stale and higher terms, duplicate vote, stale candidate, lost replies, equal indexes with different terms, prior-term commitment restriction, conflicting suffix, crash before response, stale read barrier and ID reuse. For evaluation prepare E1 and E2. Show unique elected leader by term, matching prefixes after healing, old leader refusing reads, and acknowledged names surviving replacement.

## 5. Review, commit and stop

If blocked or failing, report evidence and stop without committing. Review the actual diff. Explain the change, purpose, mechanism, distributed concept, failure cases, test limits, alternative and peer impact. Ask three viva questions and wait for the student's answers and confirmation of understanding. Update PLAN.md, PROGRESS.md and VIVA_NOTES.md in docs/development/member2/. Run Ruff, stage explicit reviewed files only, inspect the staged diff and run `python scripts/check_ownership.py --member 2`. Check the definition of done. Never disable a failing check or resolve a cross-owner conflict automatically. With the student's consent for any student-written edits, commit this one validated feature on `member2`. Never stage unrelated work, force-push, merge into dev or main or push automatically.

Report assigned role, loop, branch, completed work, student contribution, created and modified files, feature behaviour, interfaces, actual test commands and results, ownership check, commit hash and subject, integration steps, contract impact, limitations, dependencies, push status and recommended next task. Give M3 the service factory, run lifecycle and progress snapshot. Exchange duplicate, conflict and replay fixtures with M4. Confirm term and prefix evidence with M1.

Ask “May I push commit <actual hash> to origin/member2?” and stop. Wait for explicit permission. If approved, check the pending set and push only the approved commit history to that branch. If declined, retain the local commit. Open PRs only to dev when authorized. In either case wait for NEXT to begin another loop. Repeat phases 2–5 for each subsequent increment, restoring context from phase 1 whenever needed.
