# Branches and publication

| Branch | Purpose | Normal change path |
|---|---|---|
| docs/planning | Frozen original planning commit | No ongoing edits |
| member1, member2, member3, member4 | Individual work based on dev | Only the assigned student with explicit push approval |
| dev | Integrated development baseline | Reviewed member or approved shared-change PR |
| main | Stable demonstration and submission revisions | Reviewed promotion from dev only |

## Maintainer setup

The two original commits are local history. Later preparation commits extend dev. Inspect `git remote -v`, `git ls-remote --heads origin` and `git log --oneline --decorate --all` before publication. Expected remote is https://github.com/nilupulpathum/DistributedFS.git. Keep the assignment private unless redistribution is permitted. Fetch and inspect any existing remote history. Never overwrite it.

For an empty remote, only after explicit permission for initial publication:

```bash
git push -u origin dev
git push -u origin docs/planning
```

Use dev as the working default. When a stable milestone is reviewed, create main once from that approved revision with separate authorization. After initial creation, prohibit direct pushes to dev and main. Require a reviewed PR and passing CI checks where available. Freeze docs/planning. Restrict each member branch to its student where repository settings permit. Invite the three collaborators and verify that each student's Git author identity is their own.

CODEOWNERS initially requests review from @nilupulpathum. Add the four verified GitHub handles after assignment. Have another student review the owner's own PRs. The path checker verifies branch and files. Human identity, agreement to push and academic authorship require separate review.

## Member setup

Example for Member 1. Use your own number. Run the creation command only if the branch does not exist.

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch --no-track -c member1 origin/dev
git status --short --branch
```

If origin/member1 exists use `git switch --track origin/member1`. If the branch already exists locally use `git switch member1`. On the host, install Python 3.12 and the [development environment](DOCKER_SETUP.md). Inspect any existing hooks and `git config --get core.hooksPath` first. To opt in on a clone with no custom hooks, run `git config --local core.hooksPath .githooks`. The pre-commit hook checks the staged paths using Python and Git. It does not commit, push or install anything. Run the checker manually even if hooks are unavailable.

## One feature

Example after implementing and testing one increment. Stage only files actually reviewed.

```bash
git status --short --branch
git diff --check
git add -- tests/ordering/test_events.py docs/development/member1/PLAN.md docs/development/member1/PROGRESS.md docs/development/member1/VIVA_NOTES.md
git diff --cached --check
git diff --cached
python scripts/check_ownership.py --member 1
git commit -m "test(ordering): specify event trace boundaries"
git log -1 --oneline
```

Fetch before reviewing pending history. Compare `git log --oneline origin/member1..HEAD` or `origin/dev..HEAD` before first publication. Stop for explicit push permission. Verify that the remote, branch and pending commits still match. Only after approval use `git push -u origin member1` on the correct branch. Wait for NEXT. No force pushes, automatic merges or shared identities.

## Integration and review

Open a PR from your numbered branch to dev using the PR template. Get an adjacent owner's review. Preserve individual history with a merge commit. After reviewed changes land, fetch and merge origin/dev into your clean branch with student supervision. Prefer clean syncs. Stop on cross-owner conflicts and involve the affected owners. Rerun checks before requesting push permission.

For approved shared work the maintainer creates a separate `shared/<topic>` branch from dev and submits a reviewed PR limited to shared paths. Member agents never switch roles or use this branch to bypass their limits. See [the approval procedure](contract-changes/README.md). CI compares the PR diff with the target merge base using the target's ownership policy. It rejects unknown branches and member changes to protected files. A promotion to main must come from this repository's dev branch.

## Checks before review

From the activated host environment run:

```bash
python -m pip check
python -m compileall -q src scripts tests
ruff check .
python scripts/validate_repository.py
python scripts/validate_contracts.py
python -m pytest -q -m "not cluster"
docker compose config --quiet
docker compose build metadata-1
```

CI checks the proposed merge on pull requests. The ownership job checks the submitted branch diff separately. Live distributed scenarios require implemented services and their own evidence. Use the [Docker instructions](DOCKER_SETUP.md) for that rehearsal.
