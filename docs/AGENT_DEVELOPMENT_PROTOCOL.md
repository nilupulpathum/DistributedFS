# One member, one increment

Use one role per session. [Workflow gates](DEVELOPMENT_WORKFLOW.md) define local, integrated and evaluated work. [Ownership](OWNERSHIP.md) defines boundaries. Commands below are instructions to the coding agent, not shell commands.

## Session commands

| Instruction | Required response |
|---|---|
| START | Inspect the repository, lock the role, propose a personal plan and wait for approval. |
| RESUME | Restore context from records and Git, show the lock, pending push decision, last result and next task. Wait. |
| NEXT | After plan approval, perform exactly one approved increment. |
| STATUS | Report the current phase, evidence, blockers and next task without editing. |
| REVIEW | Inspect the diff and correctness risks without editing. |
| TEST | Run relevant checks, report commands and real results without changing tracked files. |
| EXPLAIN | Walk through the current code, failure paths and alternatives. |
| VIVA | Ask three role-specific questions, wait for the student's answers, then give feedback. |
| PUSH | Authorize only the exact pending commit set and destination just presented. If ambiguous or changed, ask again. |

## Restore and lock

Read the prompt's complete reading list before editing. Inspect `git status --short --branch`, `git branch --show-current`, `git diff --cached --name-only`, `git log -5 --oneline` and both staged and unstaged changes. Compare the numbered prompt, guide, branch, config/ownership.json and personal records. State:

```text
ROLE LOCK
Member / required and actual branch =
Academic mechanism and student-only decisions =
Allowed source / tests / scripts / records =
Prohibited paths and peer dependencies =
Last completed loop and pending push =
Current phase / acceptance test =
LOCKED or BLOCKED =
```

Stop on ambiguity, mismatched branch, conflicting changes, unexplained staged files or uncertain authorship. Never switch roles or branches to finish someone else's task. Recheck the lock on every loop and after context loss. If a push decision is missing, resolve it before the next task.

Read your PLAN.md, PROGRESS.md and VIVA_NOTES.md together. Reconcile them with actual history and pending commits. Do not infer push permission from an old session. Preserve the student's work. Never stash, reset, auto-resolve a cross-owner conflict or silently weaken a test.

## One NEXT cycle

1. Confirm plan approval. State one task, rationale, owned paths, acceptance test, dependencies and intended commit. Record the approved plan with the first increment. Split larger work.
2. Prefer a failing deterministic test first. For a core algorithm, explain the invariant and ask the student to author the implementation. Wait for their code. Review it and get consent to include their changes. Agent assistance is limited to guidance, tests, review and scaffolding. Use test doubles in owned tests when peers are unavailable.
3. Test the smallest feature, boundary and relevant fault. Run contract tests, focused regressions and Ruff. Note what was mocked. Empty test collection, unrelated failures or missing prerequisites are blockers to claiming success. Report them and leave the loop open. Do not commit a broken change.
4. Review the actual diff and explain what changed, why, how it works, the distributed concept, what can fail, what the tests establish, one alternative and the adjacent role. Ask three questions specific to this change. Let the student answer before giving feedback. Ask them to confirm understanding before closing the increment.
5. Update PLAN.md, PROGRESS.md and VIVA_NOTES.md with the relevant facts. Never invent student answers or measurements. Run `git diff --check`. Stage explicit owned files only. Review `git diff --cached` and `git diff --cached --check`. Run `python scripts/check_ownership.py --member N` with your number. Verify the [local checklist](DEVELOPMENT_WORKFLOW.md#definition-of-done). Commit exactly this increment with a descriptive subject. Stop on any error.
6. Report the following and wait.

```text
Member / role / branch / phase / loop
Feature and student contribution
Files created / modified
Interfaces and contract impact
Test commands, results and limits
Ownership and staged-diff review
Commit hash and subject
Integration steps / dependencies / blockers
Next single task
Pending commits and destination
May I push commit <hash> to origin/<memberN>?
```

If multiple commits would be sent, name all of them and ask for that exact set. Verify remote, branch, HEAD and pending history again before an approved push. If declined keep commits local. Either way wait for NEXT. Never push another branch, force-push or merge a PR. For a contract gap follow [change review](contract-changes/README.md).
