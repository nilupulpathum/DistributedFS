# Member 4 · Progress

Branch `member4`. Phase 3 (Core): Loops 1–3 pushed to `origin/member4`; Loop 4 completed locally. Next increment — Loop 5: Coordinate `Files.create`, validation, retries, and conflict mapping in `src/distributedfs/replication/`.

## Loop 4 · 2026-12-26 · Phase 3 (Core — Student-authored placement & receipt checks)

- **Previous loop commit & push**: `a44deb7 test(storage): verify fetch missing and corrupt fault paths` — pushed to `origin/member4` (`b6960f7..a44deb7`).
- **Requirement**: D4, A05 (fan out to all 3 stores, verify distinct receipts, require >= 2 before metadata proposal).
- **Acceptance test**: `tests/replication/test_placement.py` (7 tests: 3/3 valid, 2/3 valid, 1/3 -> `insufficient_replicas`, wrong/duplicate `ack.node`, mismatched `request_id`/`sha256`/`size`; 37 total tests pass).
- **Files**: `src/distributedfs/replication/placement.py` (student-authored core), `tests/replication/test_placement.py` (created), `docs/development/member4/{PLAN,PROGRESS,VIVA_NOTES}.md` (updated).
- **Student contribution**: Authored `stage_blob` in `src/distributedfs/replication/placement.py` (parallel `transport.post` fan-out, per-store `OperationError` isolation, `ack.node == peer` + key/size/digest verification, deduplicated `>= 2` threshold) and answered all 3 viva questions.
- **Design decision**: Target all 3 stores concurrently via `asyncio.gather` and return `tuple(sorted(valid_nodes))` for deterministic `CreateFileCommand.replicas`.
- **Commands & results** (Docker `metadata-1`):
  - `docker compose run --rm --no-deps metadata-1 ruff check src/distributedfs/replication tests/replication` → `All checks passed!`
  - `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"` → `37 passed in 0.33s`.
- **Mocked / local dependencies**: `ScriptedTransport` double; no real `Transport` (M3) or `Consensus` (M2) yet.
- **Integration owner / status**: Locally tested only; M3 provides `Transport.post`, M2 consumes `CreateFileCommand` via `Consensus.submit`.
- **Next task**: Loop 5 — Coordinate `Files.create`, validation, retries, and conflict mapping against fake `Consensus`.

## Loop 3 · 2026-12-24 · Phase 2 (Foundations — Verified `Storage.fetch` fault paths)

- **Previous loop commit & push**: `71279f2 feat(storage): implement atomic durable put and count` + `b6960f7 Merge remote-tracking branch 'origin/member4' into member4` — pushed to `origin/member4` (`3074bbe..b6960f7`).
- **Requirement**: F2, D4, E6 (verified fetch, explicit `missing` vs. `corrupt` errors, no silent corruption on retry).
- **Acceptance test**: `tests/storage/test_storage.py` (5 new fault tests: missing key, corrupt disk bytes, truncated disk bytes, `FileKey.size` mismatch, corrupt existing object on `put` retry; 30 total tests pass).
- **Files**: `tests/storage/test_storage.py` (updated), `docs/development/member4/{PLAN,PROGRESS,VIVA_NOTES}.md` (updated).
- **Student contribution**: Answered all 3 viva questions explaining re-verification on `fetch`, fail-closed `corrupt` detection on `put` retry, and how `missing` vs. `corrupt` informs `Files.download` and `Files.repair`.
- **Design decision**: Kept `missing` (404) and `corrupt` (502) distinct at the storage boundary so `replication` can fall back cleanly and record bad hashes in E6.
- **Commands & results** (Docker `metadata-1`):
  - `docker compose run --rm --no-deps metadata-1 ruff check src/distributedfs/storage tests/storage` → `All checks passed!`
  - `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"` → `30 passed in 0.45s`.
- **Mocked / local dependencies**: `tmp_path` volumes; no HTTP transport or metadata nodes yet.
- **Integration owner / status**: Locally tested only; Stage 2 (`storage`) complete, ready for Stage 3 (`replication`).
- **Next task**: Loop 4 (Student-authored core) — Explain placement & distinct receipt invariants, provide scripted-peer tests, and wait for student implementation.

## Loop 2 · 2026-12-24 · Phase 2 (Foundations — Durable local storage)

- **Previous loop commit & push**: `5292eff test(storage): specify put and fetch validation fixtures` — pushed to `origin/member4` (`7b6dfda..5292eff`).
- **Requirement**: F1, D4, N1 (atomic durable local writes, fail-closed validation, non-blocking disk I/O, idempotent retry).
- **Acceptance test**: `tests/storage/test_storage.py` (all 9 storage tests + 16 contract tests pass).
- **Files**: `src/distributedfs/storage/store.py` (created), `src/distributedfs/storage/__init__.py` (updated), `docs/development/member4/{PLAN,PROGRESS,VIVA_NOTES}.md` (updated).
- **Student contribution**: Answered all 3 viva questions explaining `.tmp` + `os.fsync` + `os.replace`, `asyncio.Lock` + `asyncio.to_thread`, and `.tmp` crash-recovery behavior with `storage.count`.
- **Design decision**: Used `objects/{request_id}-{sha256}.bin` with per-object `asyncio.Lock`, `asyncio.to_thread` offloading, temp-file `fsync` + `os.replace`, and POSIX directory `fsync`.
- **Commands & results** (Docker `metadata-1`):
  - `docker compose run --rm --no-deps metadata-1 ruff check src/distributedfs/storage tests/storage` → `All checks passed!`
  - `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/storage tests/replication tests/integration/replication -m "not cluster"` → `25 passed in 0.43s`.
- **Mocked / local dependencies**: `tmp_path` volumes; no HTTP transport or metadata nodes yet.
- **Integration owner / status**: Locally tested only; M3 will consume `storage.build` and `storage.count`.
- **Next task**: Loop 3 — Add explicit `Storage.fetch` fault tests (missing key → `missing`, disk corruption/size mismatch → `corrupt`) and verify error paths.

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
