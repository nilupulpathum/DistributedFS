# DistributedFS initialization handoff

The repository is ready for the four students to begin. The application remains unimplemented. Read [current status](PROJECT_STATUS.md) and [ownership](OWNERSHIP.md) before assigning work.

## What the team will build

The CLI publishes, lists and retrieves immutable whole files up to 64 KiB and reports node status. A leader coordinates two verified storage receipts out of three before proposing metadata. Visibility requires a committed, applied creation in a five-voter metadata cluster. Development uses three voters with separate volumes. Python 3.12, FastAPI, HTTPX, asyncio, Uvicorn and Pydantic provide the middleware. Voters use SQLite and storage nodes use the filesystem. Docker Compose is the deployment target.

The [decision log](DECISIONS.md) records assumptions and alternatives. Both clusters run on one trusted laptop. The model excludes host loss and malicious peers. No consistency, failover or throughput result has been measured. Confirm the exact Week 12 cutoff, team identities and video and repository access before submission.

## Publish and distribute

The local repository started with no commits and an existing origin. The documentation baseline is on `docs/planning`. The complete starter is on `dev`. Verify remote state and private visibility, then follow [publication commands](GIT_WORKFLOW.md). Share this message once reviewed dev is available:

> Clone https://github.com/nilupulpathum/DistributedFS.git and open the root. Read AGENTS.md and your numbered guide from the README. Create only your assigned branch from dev. Build the shared Docker image and run your guide's starter checks. Paste your entire matching prompt into a fresh coding-agent session. Use START, approve the plan, then use NEXT. Use RESUME to restore your records. Implement the core mechanism yourself. Complete one tested increment at a time and inspect each local commit before approving a push. Give a separate instruction to continue. Open reviewed pull requests to dev.

| Branch and ownership | Personal material | First increment |
|---|---|---|
| member1 · Time, ordering and clients | [Guide](roles/MEMBER_1.md) · [Prompt](agent-prompts/MEMBER_1_PROMPT.md) · [Plan](development/member1/PLAN.md) | Define message-pair fixtures with physical inversions and an injectable clock. |
| member2 · Consensus and metadata | [Guide](roles/MEMBER_2.md) · [Prompt](agent-prompts/MEMBER_2_PROMPT.md) · [Plan](development/member2/PLAN.md) | Specify durable term and vote fixtures, including a restart in the same term. |
| member3 · Fault tolerance and Docker runtime | [Guide](roles/MEMBER_3.md) · [Prompt](agent-prompts/MEMBER_3_PROMPT.md) · [Plan](development/member3/PLAN.md) | Test identity, profile and timeout configuration against the actual Compose service names. |
| member4 · Storage replication and consistency | [Guide](roles/MEMBER_4.md) · [Prompt](agent-prompts/MEMBER_4_PROMPT.md) · [Plan](development/member4/PLAN.md) | Specify temporary-volume tests for a valid object, a wrong digest and a repeated put. |

M1 maintains shared contracts with review. M2 owns the authoritative metadata ledger. M3 wires services and runs integration. M4 coordinates file requests and repair. Merge tracing and transport first, voter and store components next, then the file workflow and CLI, followed by recovery, faults and measured rehearsal. See [day-by-day gates](IMPLEMENTATION_PLAN.md).

## Original starter validation at 972483b

On the Windows preparation host with CPython 3.12.14, the following commands ran using the project virtual environment. Commands are shown relative to the repository with the environment selected.

```bash
uv pip install -r requirements-dev.txt -e .
uv pip check
python -m compileall -q src scripts tests
python -m pytest -q
python -m pytest -q tests/contracts tests/ordering tests/observability tests/client
python -m pytest -q tests/contracts tests/consensus tests/metadata
python -m pytest -q tests/contracts tests/fault_tolerance tests/networking tests/runtime tests/integration
python -m pytest -q tests/contracts tests/storage tests/replication
python -m distributedfs.runtime
git status --short --branch
git ls-files --others --exclude-standard
```

- Dependency installation succeeded after the source directory existed. All 26 installed packages passed the compatibility check. Compilation and imports passed.
- The complete host suite and each role command passed the same 16 contract tests. These include static YAML service, port, mounted volume and profile checks. No member algorithm tests exist yet.
- The runtime and four script entry points exited with code 1 and an explicit pending message as intended.
- A separate workspace audit checked the inventory, relative links, prompt targets, disjoint allowlists, plan and guide stages, protocol method references, JSON examples, package pins and placeholder boundaries. A text scan checked common credential and absolute path patterns. The original and copy share SHA-256 `d191480f5ed377a9e0e929c96568d0963802b14df1abde5af463c4008fe21ab2`.
- Docker CLI was absent. Compose CLI validation, image build and container test execution are pending. M3 starts with [Docker setup](DOCKER_SETUP.md). The local Git sandbox warned that the user's global ignore file could not be read. The project inventory was cross-checked using repository ignore rules.

## Current inventory

Run `git ls-files` for the current list and `git ls-tree -r --name-only 972483b` for the original 76-file inventory. The initial validation above describes that revision only.

The four student directories now contain PLAN.md, PROGRESS.md and VIVA_NOTES.md. Read [workflow gates](DEVELOPMENT_WORKFLOW.md), [Git and CI instructions](GIT_WORKFLOW.md), [the daily calendar](IMPLEMENTATION_PLAN.md), [the contract proposal process](contract-changes/README.md) and [evidence guidance](results/README.md). Live CI, Docker, repository settings and member identity mapping require verification after publication.
