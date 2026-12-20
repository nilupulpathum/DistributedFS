# Member 2 · Progress

Branch `member2`. Tasks 1 and 2 were pushed. Task 3 passed local checks.
The student confirmed understanding and requested the commit. Viva practice remains deferred.

## 2026-12-20 · Task 3 · Term transitions (A03, D2)

Task 2 commit `f6e9ff7` was approved and pushed to `origin/member2`.
The student requested Task 3 and deferred the viva. The agent wrote
`src/distributedfs/consensus/terms.py` and `tests/consensus/test_terms.py`.
The first test run failed collection because the new module did not exist yet.

All three roles adopt a higher term from any of the four peer message types.
The tests check a jump from term 3 to 7, reopening the same file, delayed
traffic, duplicate heartbeats and failure to save. Only the disk error was
injected. No live peers or elections ran. Docker was unavailable.

Host Python 3.12.14 with a fresh temporary directory for each command:

- `python -m pytest -q -p no:cacheprovider --basetemp <temp> --tb=line tests/consensus/test_terms.py` — 16 passed.
- `python -m pytest -q -p no:cacheprovider --basetemp <temp> --tb=line tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"` — 51 passed including the 16 above.
- `python -m ruff check .` — passed.

No shared interface changed. Future handlers must validate peer identity and
serialize tracker access on the SQLite worker. Discard stale replies and
responses belonging to a superseded round. A persistence failure requires
stopping voter service until recovery. Next task is candidate log freshness.

## 2026-12-20 · Task 2 · Local SQLite persistence (D2, A03)

Task 1 commit `371dfe0` was approved and pushed to `origin/member2`.

The student requested the core code and deferred the viva. The agent implemented
`src/distributedfs/consensus/persistence.py` and wrote
`tests/consensus/test_persistence.py`. No student code or viva answers claimed.
SQLite commits one term/vote pair before save returns. A write transaction
protects the check against the previous pair. A missing record raises an error.

The scaffold initially failed all 11 cases. Checking page count after starting
a transaction misidentified fresh databases. Checking schema history fixed
startup. Added missing-table and invalid-voter cases.

Host Python 3.12.14 commands used a unique temporary directory per run, shown as
`<temp>`. No peers or database doubles were needed.

- `python -m pytest -q -p no:cacheprovider --basetemp <temp> --tb=line tests/consensus/test_persistence.py` — 13 passed.
- `python -m pytest -q -p no:cacheprovider --basetemp <temp> --tb=line tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"` — 35 passed including the 13 above.
- `python -m ruff check .` and `git diff --check` passed.

The subprocess exited after saving without closing. Power loss, loss of the
database file and live voting remain untested. Docker was unavailable. M3
must preserve each voter's volume. Run synchronous database operations on
one dedicated worker thread when wiring the async voter. No contract changes.
Next implementation increment after review is higher-term handling.

## 2026-12-18 · Loop 1 · Restart fixtures (D2, A03)

The student approved the plan and authorized the first increment. The agent
updated `PLAN.md` and wrote `tests/consensus/test_vote_restart.py`. The test
fixture reopens a temporary SQLite file containing a term-1 vote for metadata-2.
Separately, scripted replies exercise the expectation that metadata-1 refuses
metadata-3 and accepts a retry by metadata-2 in that term.

Local results on Python 3.12.14, using the repository virtual environment:

- `python -m pytest -q -p no:cacheprovider tests/consensus/test_vote_restart.py` — 6 passed.
- `python -m pytest -q -p no:cacheprovider tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"` — 22 passed, including 16 starter checks.
- `python -m ruff check .` — passed.

The first run could not access pytest's temporary directory. The rerun had
temporary directory access and disabled the unwritable pytest cache. Docker
was unavailable. No voter code, process crash or network exchange was tested.
There are no shared contract changes. After student implementation, exercise the
same requests against a restarted voter, then integrate with M3's runtime.

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/consensus/`. E1 and E2. Show unique elected leader by term, matching prefixes after healing, old leader refusing reads, and acknowledged names surviving replacement.
