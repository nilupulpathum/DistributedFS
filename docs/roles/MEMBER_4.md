# Member 4 · Storage replication and consistency

DistributedFS is a three-week SCS2314 project. Five Docker metadata voters coordinate three storage services. Development uses three voters and three stores. A 64 KiB immutable file needs two distinct durable storage receipts before a metadata proposal. Visibility follows quorum commitment and ordered application. Concurrent same-name creates have one winner.

**Your contribution** — Bind every visible file to verified durable copies, surface deterministic conflicts and recover from a missing or corrupted replica. See [requirements](../REQUIREMENTS.md) and [brief mapping](../TRACEABILITY_MATRIX.md) for A05, D4, D5, F1–F4. Personally implement and defend replica selection, acknowledgement verification, consistency and conflict handling, recovery and repair. Agents can help with test design, scaffolding, guidance and review.

## Start on member4

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch -c member4 origin/dev --no-track
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"
```

Use the creation command only for a new branch. If already published, use `git switch --track origin/member4`. For an existing local branch use `git switch member4`. Build installs dependencies. Rebuild after edits. For host tests use Python 3.12, `python -m venv .venv`, activate per [Docker setup](../DOCKER_SETUP.md), then `python -m pip install -r requirements-dev.txt -e .` and `python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"`. Initially only contract tests run.

Open the cloned root in your preferred coding agent. Paste the full [Member 4 prompt](../agent-prompts/MEMBER_4_PROMPT.md). Verify its role lock before development. START is read-only. Approve the plan, then use NEXT for one increment. Recover with RESUME, [progress](../development/member4/PROGRESS.md) and [viva notes](../development/member4/VIVA_NOTES.md). Use a host Python environment for the Git checks. Review the [optional hook](../GIT_WORKFLOW.md) before enabling it.

## Exact write boundary

`src/distributedfs/storage/`, `src/distributedfs/replication/`, `tests/storage/`, `tests/replication/`, `tests/integration/replication/`, `docs/development/member4/`.

Everything else is read-only, including common/, other tests, plans, instructions and dependency files. Follow [ownership](../OWNERSHIP.md) and [one-loop rules](../AGENT_DEVELOPMENT_PROTOCOL.md). Do not implement another person's work or silently change a contract.

## Your development sequence

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/storage/` | Specify valid, corrupt and repeated put fixtures | Temporary volume | Verify key, size and digest for expected result |
| 2 | `src/distributedfs/storage/` | Build safe durable local writes and verified fetch in separate loops | Blob and StorageAck | No positive ack for invalid content, identical retry safe |
| 3 | `src/distributedfs/replication/` | Student implements placement and distinct receipt checks | Scripted peers | Duplicate or wrong receipt rejected, two valid stores permit submission |
| 4 | `src/distributedfs/replication/` | Coordinate submission, retries and conflict mapping | Fake Consensus | Only applied creation yields success, orphan remains hidden |
| 5 | `src/distributedfs/replication/` | Add listing and verified download fallback | Frozen catalog | Corrupt first copy skipped, all bad fail visibly |
| 6 | `src/distributedfs/replication/` | Student implements repair of missing and damaged copies | Recovery callback and verified source | Third copy restored, no change to committed metadata |

These stages may span several commits. Start with one increment. Specify temporary-volume tests for a valid object, a wrong digest and a repeated put. Refine the [personal plan](../development/member4/PLAN.md) before editing production code.

## Interfaces, independent work and integration

Provide storage.build/count, Storage.put/fetch and replication.build returning Files.create/list_files/download/repair. Consume Transport.post for store calls and Consensus.submit/read for agreement. M2 applies the authoritative conflict and retry ledger. See [exact contracts](../INTERFACES.md) and [Python signatures](../../src/distributedfs/common/protocols.py).

Use temporary directories per store, a scripted transport with missing and duplicate receipts and a stub Consensus returning frozen Catalog and ApplyResult fixtures. Never simulate a real election. Keep all doubles under your test paths.

Agree on receipt, ledger and catalog examples with M2. Give M3 storage handlers, count and repair completion signals. Confirm retry and checksum errors with M1. If an interface is missing, document the gap and request approval before changing it.

## Verification and viva

- Test checklist — Empty and maximum bytes, oversize, unsafe name, invalid base64, bad digest, duplicate receipt, wrong sender, one store available, lost acknowledgement, concurrent name conflict, stale orphan, corruption and restart repair.
- Demonstrate E0, E5 and E6. Show hashes across distinct volumes, race outcomes, successful reads with a failed store, refusal with a single writable store and measured repair. Use [measurement procedures](../TESTING_AND_DEMO.md).
- Viva practice — Why do two storage receipts fail to prove metadata commitment? Why are receipt locations historical? How do retries avoid overwrites? Avoid counting two acknowledgements from one peer.

## Before a pull request

Target `dev` from `member4`. Maintain `tests/integration/replication/` and share fixtures through M3. Run `python scripts/check_ownership.py --member 4` on the staged change. Attach [sanitized evidence](../results/README.md) when available.

- [ ] Review personal authorship, lock, branch and changed paths.
- [ ] Meet the exit condition for this slice, including regression tests and real results.
- [ ] Update plan, progress and viva notes, list integration dependencies and disclose unfinished work.
- [ ] Commit one small change, request explicit push approval and wait.
- [ ] Follow [Git review](../GIT_WORKFLOW.md). Supply reproducible evidence and request adjacent-owner review. For final sign-off, complete all stages, own report section and viva rehearsal.
