# Member 1 · Progress

Branch `member1`. Loop 1 is locally validated and awaiting commit. No implementation integration or push decision is recorded. Latest prior commit: `7b6dfda chore: add automated ownership validation and continuous integration`.

## Loop 1 — deterministic skewed message pair

- **Date / requirement:** 2026-12-28; A02 and P3 test scaffolding.
- **Acceptance:** Fixed IDs identify one send/receive pair; the receive wall time is earlier while its fixture logical value is higher; wall and monotonic sources are injectable.
- **Files:** Created `tests/ordering/conftest.py` and `tests/ordering/test_fixtures.py`.
- **Student contribution:** Supplied and confirmed the viva explanations recorded in [VIVA_NOTES.md](VIVA_NOTES.md). No student implementation code was included.
- **Design / failure case:** The pair is constructed using deterministic independent node readings. A wall-time inversion must not erase the known message pairing or the later logical value.
- **Commands / results:** `docker compose build metadata-1` passed. `docker compose run --rm --no-deps metadata-1 python -m pytest -q tests/contracts tests/ordering tests/observability tests/client tests/integration/ordering -m "not cluster"` — 19 passed. `docker compose run --rm --no-deps metadata-1 python -m ruff check tests/ordering` — passed. `git diff --check` passed before staging. Host pytest/Ruff were unavailable; Docker was used.
- **Doubles / integration:** Fixed UUIDs and `FakeClockSources`; no live peers or production Clock implementation. No contract change. M1 ordering implementation can consume the pair in a later loop.
- **Evidence / limits:** Tests validate fixture semantics only, not Lamport production behavior, distributed timing or integration. No experiment evidence collected.
- **Viva:** Student answered all three questions; answers and feedback are recorded in [VIVA_NOTES.md](VIVA_NOTES.md).
- **Next:** Student-authored local/send ticks as one separately approved loop. Current changes remain uncommitted; push is not authorized or pending.

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/ordering/`. E0, E3 and E5. Correlate both endpoints by message ID, show a negative wall-time difference and a positive logical difference. Measure tracing cost separately from skew.
