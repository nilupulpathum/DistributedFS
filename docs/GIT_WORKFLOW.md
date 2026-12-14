# Git and publication

## Initial maintainer

The first commit on `docs/planning` contains all documentation. Its child on `dev` adds the starter files. Use `dev` for the complete workspace. Verify the remote and visibility before publication. Use a private repository unless redistribution of the assignment is permitted. No credentials belong in source or URLs.

```bash
git remote -v
git status --short --branch
git ls-remote --heads origin
```

Expected origin is `https://github.com/nilupulpathum/DistributedFS.git`. If absent, add it with `git remote add origin https://github.com/nilupulpathum/DistributedFS.git`. If remote branches already exist, fetch and review before integrating. Never force an initial push. After review and explicit push approval, publish the two local branches to an empty remote:

```bash
git log --oneline --decorate dev
git push -u origin dev
git push -u origin docs/planning
```

Before members use the guides, establish `main` from the reviewed `dev` commit with separate authorization and select it as the default branch on GitHub. Invite the three collaborators via repository settings. Require reviewed pull requests on main where available. Keep individual commits visible. Share the [member start table](../README.md#member-start). Initial publication is a human action.

## Member branches

Clone once. Substitute the exact member number in the following example. Use your own Git identity.

```bash
git clone https://github.com/nilupulpathum/DistributedFS.git
cd DistributedFS
git fetch origin
git branch -a
git switch -c member1 origin/main --no-track
```

If origin/member1 already exists use `git switch --track origin/member1` instead. For an existing local branch use `git switch member1`. Never rename a teammate's branch. Check identity with `git config user.name` and `git config user.email`.

Example for one tested Member 1 increment, with only the files actually changed:

```bash
git status --short --branch
git diff --check
git add -- tests/ordering/test_events.py docs/development/MEMBER_1_PLAN.md
git diff --cached --check
git diff --cached
git commit -m "test(ordering): specify event trace boundaries"
git log -1 --oneline
```

Stop for push approval. Review pending commits against origin/member1 or origin/main on first publication. After explicit permission only, run `git push -u origin member1` using your own branch. Confirm result and wait. Never force-push, auto-merge, change authorship or push another branch.

## Integration

Open a pull request to main for a coherent tested slice. Include requirement IDs, affected contracts, evidence, remaining dependencies and how to reproduce. Request an adjacent owner's review. Run starter and relevant component tests, then Docker checks as services become available. Preserve commit history with a reviewed merge. Keep the four long-lived branches.

On a clean branch after review, fetch and merge origin/main into your branch with the member supervising. Resolve only owned paths. Bring any cross-owner conflict to its owner and agree the resolution before continuing. Recheck contracts, tests and pending commits. Never discard a teammate's work to resolve a conflict.
