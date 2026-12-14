# One member, one increment

This protocol is a behavioural guard for coding sessions. Git does not enforce path ownership by itself. The student must review staged changes and configure their agent to require permission before pushes.

## Startup order

1. **Understand first.** Read the files in your individual prompt, inspect history, structure, source and tests, `git status --short --branch`, `git branch --show-current` and `git diff --cached --name-only`. Read only at this stage.
2. **Verify and lock.** Compare assigned number, prompt, branch, ownership row and plan. Print the lock below. On mismatch, unclear role, pre-existing staged changes or conflicting edits stop and explain. Do not switch to a different role. A student can prepare the correct branch using [Git workflow](GIT_WORKFLOW.md).
3. **Plan only your work.** Inspect owned packages and identify missing imports, collaborators and tools. Resolve material ambiguity with the member. Use doubles in owned tests. Turn the seeded plan into a short ordered personal backlog with dependencies, files, acceptance tests and intended commits. Show it, select one task and store the refined plan with that task. Never implement the backlog in one pass.

```text
ROLE LOCK
Member and academic mechanism =
Required branch and actual branch =
Allowed source, tests, scripts and plan =
Read-only paths and forbidden roles =
Student-authored boundary =
Current task and completion criterion =
Status = LOCKED or BLOCKED
```

## One development loop

1. Re-read own plan, check role lock and branch, reconcile prior commit with Git history. Record the preceding loop hash in the next plan update. Check unpushed history. If a previous push decision is pending, resolve that first.
2. Choose one smallest useful increment. State the acceptance test. For a student core step help design the test and request the student's implementation. Review that code and include it only with the student's explicit consent. Never modify unrelated user changes.
3. Work inside the allowlist. Review normal, error and relevant recovery paths. If dependencies are unavailable, use local fixtures, never a replacement in another package. Limit fixes to this increment.
4. Run contract tests, relevant owner tests and applicable regressions. Inspect errors including empty collection. If blocked or failing, report exact evidence, leave the loop open and do not commit or push. Do not add artificial passing tests.
5. Record outcome, files, test results, next task and blockers in own plan. Check `git diff --check`, stage explicit owned paths only, inspect `git diff --cached` and `git diff --cached --check`. Verify every staged path and branch again. Commit the single tested increment with a descriptive subject. If a tool blocks the commit, report it and stop. Never fabricate a hash.
6. Report the following, then **stop**.

```text
Member / role / branch / loop
Feature and student contribution
Files created / modified
Interfaces and contract impact
Test commands and actual results
Ownership and staged-diff review
Commit hash and subject
Integration steps / limitations / dependencies
Next single task
Push status — awaiting explicit approval
May I push commit <hash> to origin/<memberN>?
```

Push only after explicit approval for the stated branch and pending commits. If multiple commits would be sent, list them and obtain approval for the complete set. Verify remote, branch and HEAD are unchanged. Follow [Git workflow](GIT_WORKFLOW.md). If declined leave commits local. After either decision wait for an explicit continue instruction before another task. A new session must restore the same role and reconstruct progress from the plan and history.

## Escalation

Ask the student about conflicting documents, compliance, unclear scope, absent contracts or effects on peers. Provide the smallest compatible suggestion and affected owners. Follow [contract review](INTERFACES.md#contract-change-gate). Decide minor internal names and test organization independently.
