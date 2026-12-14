# Member 2 · Progress

Branch `member2`. Phase 0 pending. No member implementation, integration result or push decision is recorded. Initial proposal — Specify durable term and vote fixtures, including a restart in the same term.

## Resume

Read [plan](PLAN.md) and [viva notes](VIVA_NOTES.md), then compare `git status --short --branch`, `git log -5 --oneline` and the remote tracking branch. Restore the last completed task, outstanding approvals and next increment. Never assume a pending push was approved.

## Journal format

Append one entry per loop. Record date, phase, loop number, requirement, acceptance test, files, student's contribution, design decision, failure encountered, exact commands and results, mocked dependencies, integration owner, evidence location and next task. Distinguish locally tested, integrated and evaluated.

Record the previous loop's commit and push decision with the next entry. Recover the newest hash from Git. Do not amend a commit to insert its own hash.

**Integration target** — `tests/integration/consensus/`. E1 and E2. Show unique elected leader by term, matching prefixes after healing, old leader refusing reads, and acknowledged names surviving replacement.
