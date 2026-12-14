# Member 2 · Consensus and metadata

DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner.

**Your contribution** — Prevent two leaders in a term and preserve acknowledged file decisions through elections, retries and network splits. See [requirements](../REQUIREMENTS.md) and [brief mapping](../TRACEABILITY_MATRIX.md) for A03, A06, A26, D2, P2. Personally implement and defend term transitions, voting, log matching, commitment, replay and deterministic metadata decisions. Agents can help with test design, scaffolding, guidance and review.

## Start on member2

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch -c member2 origin/dev --no-track
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"
```

Use the creation command only for a new branch. If already published, use `git switch --track origin/member2`. For an existing local branch use `git switch member2`. Build installs dependencies. Rebuild after edits. For host tests use Python 3.12, `python -m venv .venv`, activate per [Docker setup](../DOCKER_SETUP.md), then `python -m pip install -r requirements-dev.txt -e .` and `python -m pytest -q tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"`. Initially only contract tests run.

Open the cloned root in your preferred coding agent. Paste the full [Member 2 prompt](../agent-prompts/MEMBER_2_PROMPT.md). Verify its role lock before development. START is read-only. Approve the plan, then use NEXT for one increment. Recover with RESUME, [progress](../development/member2/PROGRESS.md) and [viva notes](../development/member2/VIVA_NOTES.md). Use a host Python environment for the Git checks. Review the [optional hook](../GIT_WORKFLOW.md) before enabling it.

## Exact write boundary

`src/distributedfs/consensus/`, `src/distributedfs/metadata/`, `tests/consensus/`, `tests/metadata/`, `tests/integration/consensus/`, `docs/development/member2/`.

Everything else is read-only, including common/, other tests, plans, instructions and dependency files. Follow [ownership](../OWNERSHIP.md) and [one-loop rules](../AGENT_DEVELOPMENT_PROTOCOL.md). Do not implement another person's work or silently change a contract.

## Your development sequence

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/consensus/` | Specify persisted term and vote restart behaviour | Temporary SQLite | No different second vote survives restart |
| 2 | `src/distributedfs/consensus/` | Student implements term, freshness, voting and election as separate increments | Fake transport and deadlines | Stale candidate denied, split vote retried, higher term steps down |
| 3 | `src/distributedfs/consensus/` | Student implements durable prefix matching, repair and commitment in separate loops | AppendEntries fixtures | Stale responses ignored, repeated peers never create quorum, committed prefix preserved |
| 4 | `src/distributedfs/metadata/` | Apply one ordered entry, then ledger and restart replay | CreateFileCommand fixtures | First name wins, retry outcome stable, no-op advances index |
| 5 | `src/distributedfs/consensus/` | Add current-term gate and fresh read round | Fake isolated leader | Unconfirmed leader cannot serve reads |
| 6 | `src/distributedfs/consensus/` | Expose factory and progress, integrate crash recovery | M3 transport or double | E1 and E2 reconcile all committed results |

These stages may span several commits. Start with one increment. Specify durable term and vote fixtures, including a restart in the same term. Refine the [personal plan](../development/member2/PLAN.md) before editing production code.

## Interfaces, independent work and integration

Provide consensus.build, RaftRPC.vote/append, Consensus.submit/read and StateMachine.apply/snapshot. Consume Transport.post. Return ApplyResult for each committed CreateFileCommand and Catalog only through a fresh barrier. See [exact contracts](../INTERFACES.md) and [Python signatures](../../src/distributedfs/common/protocols.py).

Use an injected monotonic scheduler, deterministic election draws, scripted per-peer HTTP responses and an isolated SQLite path. Make duplicated and delayed replies explicit. Keep all doubles under your test paths.

Give M3 the service factory, run lifecycle and progress snapshot. Exchange duplicate, conflict and replay fixtures with M4. Confirm term and prefix evidence with M1. If an interface is missing, document the gap and request approval before changing it.

## Verification and viva

- Test checklist — Empty prefix, stale and higher terms, duplicate vote, stale candidate, lost replies, equal indexes with different terms, prior-term commitment restriction, conflicting suffix, crash before response, stale read barrier and ID reuse.
- Demonstrate E1 and E2. Show unique elected leader by term, matching prefixes after healing, old leader refusing reads, and acknowledged names surviving replacement. Use [measurement procedures](../TESTING_AND_DEMO.md).
- Viva practice — Why must votes be durable? Why is a majority of an old-term entry alone insufficient? How does a stale leader fail a read? Avoid counting replies instead of distinct voters.

## Before a pull request

Target `dev` from `member2`. Maintain `tests/integration/consensus/` and share fixtures through M3. Run `python scripts/check_ownership.py --member 2` on the staged change. Attach [sanitized evidence](../results/README.md) when available.

- [ ] Review personal authorship, lock, branch and changed paths.
- [ ] Meet the exit condition for this slice, including regression tests and real results.
- [ ] Update plan, progress and viva notes, list integration dependencies and disclose unfinished work.
- [ ] Commit one small change, request explicit push approval and wait.
- [ ] Follow [Git review](../GIT_WORKFLOW.md). Supply reproducible evidence and request adjacent-owner review. For final sign-off, complete all stages, own report section and viva rehearsal.
