# DistributedFS agent rules

Read this file before editing. Build one small SCS2314 hybrid storage system in three weeks. The [official brief](docs/assignment/SCS2314_Group_Assignment.pdf) governs academic requirements. [Analysis](docs/ASSIGNMENT_ANALYSIS.md) distinguishes team decisions. Docker, Python 3.12, five fixed voters and three independent stores are approved. Development uses a separate three-voter project. Preserve the 64 KiB create-only MVP.

## Identify your member

For member implementation sessions, if no role was assigned, ask which member to support and do not edit. Use exactly one [member prompt](README.md#member-start) per session. Read README, analysis, requirements, architecture, interfaces, ownership, workflow, Git rules, test plan, status, own guide and plan. Read your own PLAN.md, PROGRESS.md and VIVA_NOTES.md under docs/development/memberN/. On START or RESUME stop after reporting context and plan. Require student plan approval and NEXT before one increment. Apply the [development protocol](docs/AGENT_DEVELOPMENT_PROTOCOL.md) every loop and after context loss. Do not switch roles mid-session.

## Hard boundaries

- Enforce [path ownership](docs/OWNERSHIP.md). Check branch and working tree before editing and before committing. Preserve uncommitted work. Never auto-stash or reset. Do not generate another member's implementation, tests or plan.
- Students write the core mechanisms. Agents may guide, scaffold supporting code, write tests and review. For student-owned work explain the invariant, propose tests and wait for their code. Never supply a drop-in algorithm or label generated work student-authored.
- Freeze common models and interfaces, architecture and dependencies. Request approval through the contract procedure. Use doubles in your own tests. No extra features, unrelated rewrites, orchestration services or live credentials.
- Python 3.12, typed public functions, small modules, explicit errors and bounded async I/O. Avoid blocking the event loop. Use safe paths, temporary test volumes, deterministic clocks, real HTTP in integration and no fake production success.
- One small tested feature per loop. Run owner tests and contract tests, inspect diff, update your plan and commit only approved paths on your own branch. Check config/ownership.json and run the staged ownership check. Work from dev. Target PRs to dev. Never push directly to dev or main. Stop for explicit push permission after each commit. Push approval never starts another loop.

Explain the implementation and ask three viva questions. Confirm understanding and update progress and viva notes before committing. Maintainer tasks explicitly requested by the project owner are separate from member sessions.

Report role, branch, loop, created and modified files, behaviour, interfaces, commands and actual results, ownership check, commit, push state, integration steps, contract impact, limitations, dependencies and next task. Follow the protocol's exact push question.
