# Member 4 · Progress

Branch `member4`. Phase 1 approved; Loop 1 completed locally (pending commit/push). Next increment — Loop 2: Implement `storage.build`, `storage.count`, and atomic durable `Storage.put`.

## Loop 1 · 2026-12-22 · Phase 2 (Foundations — Test-first spec)

- **Requirement**: F1, D4 (valid, corrupt, boundary, and idempotent storage fixtures).
- **Acceptance test**: `tests/storage/test_storage.py` (9 tests covering valid put/fetch, 0 B and 65,536 B bounds, wrong digest, wrong size, invalid/whitespace base64, and idempotent repeated put).
- **Files**: `tests/storage/test_storage.py` (created), `docs/development/member4/{PLAN,PROGRESS,VIVA_NOTES}.md` (updated).
- **Student contribution**: Approved 8-loop plan and answered all 3 viva questions (object identity vs filename, fail-closed zero-persistence invariant, and retry idempotency).
- **Design decision**: Keyed storage tests by `FileKey(request_id, sha256, size)` on isolated `tmp_path` volumes; kept filename out of storage layer.
- **Commands & results** (Docker `metadata-1`):
  - `docker compose run --rm --no-deps metadata-1 ruff check tests/storage/test_storage.py` → `All checks passed!`
  - `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"` → `9 failed, 16 passed in 0.22s` (16 contract tests pass; 9 new storage tests fail deterministically with `AttributeError: module 'distributedfs.storage' has no attribute 'build'`).
- **Mocked / local dependencies**: `tmp_path` temporary directory; no `distributedfs.storage` implementation yet (Stage 2).
- **Integration owner / status**: Locally tested only; M3 will consume `storage.build` and `storage.count`.
- **Next task**: Loop 2 — Implement `storage.build`, `storage.count`, and atomic durable `Storage.put` in `src/distributedfs/storage/`.

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/replication/`. E0, E5 and E6. Show hashes across distinct volumes, race outcomes, successful reads with a failed store, refusal with a single writable store and measured repair.
