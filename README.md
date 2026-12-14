# DistributedFS

University of Colombo School of Computing · SCS2314 Middleware Architecture · Four-person group assignment

DistributedFS is a teaching project for storing small immutable files across independent networked services. Two clients can race to publish the same name. The assessed system must explain which write won, why it survived a leader crash and how the losing client observed the result.

**Starter only.** Typed contracts, configurations, tests, documentation and member workspaces exist. The node entry point and operator scripts exit deliberately. No working CLI, election, replication, fault controls or distributed measurements exist yet.

## Start here

Install Git and Docker with Compose v2 for Linux containers. Clone the repository after [initial publication](docs/GIT_WORKFLOW.md). From its root, validate configuration, build the shared Python 3.12 image and run the starter checks:

```bash
docker compose config --quiet
docker compose build metadata-1
docker compose run --rm --no-deps metadata-1 python -m pytest -q
```

See [Docker setup and host test alternative](docs/DOCKER_SETUP.md). The quick start uses a test command in place of the unfinished runtime. Use `docker compose up --build` for the complete cluster only after implementation.

## Member start

Read [AGENTS.md](AGENTS.md), then your guide. Create your personal branch from `origin/dev` as described in the guide. Open the cloned root in a coding agent and paste that row's entire prompt. Use START to check the role lock and approve the plan. Use NEXT for one increment or RESUME to restore progress. Member PRs target dev. A reviewed milestone moves from dev to main. Students write their own mechanisms. Each tested increment ends in a local commit and an explicit push question. Starting another increment requires a separate instruction.

| Branch | Responsibility | Guide | Prompt | Records |
|---|---|---|---|---|
| member1 | Time, ordering and clients | [Guide 1](docs/roles/MEMBER_1.md) | [Prompt 1](docs/agent-prompts/MEMBER_1_PROMPT.md) | [Plan](docs/development/member1/PLAN.md) · [Progress](docs/development/member1/PROGRESS.md) · [Viva](docs/development/member1/VIVA_NOTES.md) |
| member2 | Consensus and metadata | [Guide 2](docs/roles/MEMBER_2.md) | [Prompt 2](docs/agent-prompts/MEMBER_2_PROMPT.md) | [Plan](docs/development/member2/PLAN.md) · [Progress](docs/development/member2/PROGRESS.md) · [Viva](docs/development/member2/VIVA_NOTES.md) |
| member3 | Fault tolerance and Docker runtime | [Guide 3](docs/roles/MEMBER_3.md) | [Prompt 3](docs/agent-prompts/MEMBER_3_PROMPT.md) | [Plan](docs/development/member3/PLAN.md) · [Progress](docs/development/member3/PROGRESS.md) · [Viva](docs/development/member3/VIVA_NOTES.md) |
| member4 | Storage replication and consistency | [Guide 4](docs/roles/MEMBER_4.md) | [Prompt 4](docs/agent-prompts/MEMBER_4_PROMPT.md) | [Plan](docs/development/member4/PLAN.md) · [Progress](docs/development/member4/PROGRESS.md) · [Viva](docs/development/member4/VIVA_NOTES.md) |

## Review and testing

The [Git workflow](docs/GIT_WORKFLOW.md) covers the opt-in pre-commit hook, staged path check, PR targets and CI commands. Use the host Python environment for Git checks. [Contract changes](docs/contract-changes/README.md) require affected owners to agree. Keep [experimental evidence](docs/results/README.md) separate from starter tests.

## Planned system

Five metadata voters agree on a create-only catalog. Three storage nodes hold verified whole files up to 64 KiB. At least two distinct durable receipts precede a metadata proposal. A majority commit and application precede success. Development uses a separate three-voter cluster. Future commands cover upload, download, list and status. Fault demonstrations include concurrent clients, delayed messages, partitions, clock skew, crashes and recovery.

Python 3.12, asyncio, FastAPI, Uvicorn, HTTPX and Pydantic provide the network boundary. SQLite holds local voter state. Storage uses per-container volumes. pytest, pytest-asyncio and PyYAML support testing.

## Repository map

- `src/distributedfs/common/` holds [typed interfaces](src/distributedfs/common/protocols.py). Other packages are reserved for the four roles.
- `tests/` separates contract tests and owner suites. `scripts/` reserves lifecycle and experiment commands. `config/` holds fixed profiles.
- [Handoff and file inventory](docs/HANDOFF.md) · [Current status](docs/PROJECT_STATUS.md) · [Three-week plan](docs/IMPLEMENTATION_PLAN.md)
- [Assignment analysis](docs/ASSIGNMENT_ANALYSIS.md) · [Traceability](docs/TRACEABILITY_MATRIX.md) · [Charter](docs/PROJECT_CHARTER.md) · [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md) · [Interfaces](docs/INTERFACES.md) · [Decisions](docs/DECISIONS.md) · [Risks](docs/RISKS.md)
- [Ownership](docs/OWNERSHIP.md) · [Development workflow](docs/DEVELOPMENT_WORKFLOW.md) · [Agent protocol](docs/AGENT_DEVELOPMENT_PROTOCOL.md)
- [Testing and demonstration](docs/TESTING_AND_DEMO.md) · [Submission checklist](docs/SUBMISSION_CHECKLIST.md)

Keep the repository private unless assignment redistribution is permitted. The final submission README is a separate file containing private student details.
