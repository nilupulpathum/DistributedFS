# Ownership and integration

Each student owns a single branch. Default deny all paths outside the personal allowlist. Package = `src/distributedfs/<name>/` plus `tests/<name>/` including future files. Each member owns `docs/development/memberN/` and the integration suite below. The exact machine-readable rules live in `config/ownership.json`. A trailing slash includes descendants. Other paths match exactly. Personal guides and prompts are frozen instructions. Supporting work means review and coordination. It grants no editing rights.

| Branch | Allowed packages | Other routine files | Student writes |
|---|---|---|---|
| member1 | ordering, observability, client | scripts/workload.py, scripts/demo.py | Logical clock transitions, event ordering and evaluation |
| member2 | consensus, metadata | none | Election, log safety, agreement and deterministic application |
| member3 | networking, runtime, fault_tolerance | scripts/cluster.py, scripts/faults.py, tests/integration/conftest.py, config/development.json, config/demonstration.json, Dockerfile, compose.yaml, .dockerignore | Detection, failover decisions, recovery coordination |
| member4 | replication, storage | none | Replica selection, receipt validation, conflict handling, consistency and repair |

## Component matrix

Each row inherits paths above. Test responsibility includes the same-named test package. The primary integrates the stated deliverable and requests the supporter's review.

| Component and paths | Primary | Support | Dependency → interface | Tests and integration deliverable |
|---|---|---|---|---|
| ordering, observability | M1 | M3 | Transport → Clock, Events | Skewed traces, overhead, restart counter |
| client, workload.py, demo.py | M1 | M4,M3 | Public routes → CLI | Leader discovery, timestamped races and demonstration evidence |
| consensus | M2 | M3 | Transport → RaftRPC, Consensus | Election, term, prefix and minority tests, leader service |
| metadata | M2 | M4 | LogEntry → StateMachine | Replay, retry ledger, catalog and conflict fixtures |
| networking | M3 | M1,M2,M4 | Clock, Events → Transport | Envelope, deadlines and drops across containers |
| runtime, config/, Docker files, cluster.py | M3 | All | Factories → FastAPI, Status | Register routes, assemble nodes, isolate volumes, verify clean setup |
| fault_tolerance, faults.py | M3 | M2,M4 | Progress, repair → HealthMonitor, FaultControl, Recovery | Detection timings and catch-up evidence |
| tests/integration/ordering/ | M1 | M3 | Traced peer traffic | Causal edges and clock skew |
| tests/integration/consensus/ | M2 | M3 | Quorum and metadata | Replacement, minority rejection and committed prefix |
| tests/integration/lifecycle/ and conftest.py at the integration root | M3 | All | Shared Docker fixtures | Start, stop, partition controls and rejoin |
| tests/integration/replication/ | M4 | M2 | Stores and committed catalog | Receipts, conflicts and repair |
| storage | M4 | M3 | FileKey, Blob → Storage | Atomic disk operations, durable receipts and corruption tests |
| replication | M4 | M2 | Consensus, Transport → Files | Stage, select sources, reject bad receipts, enforce API outcomes and repair |

M2 owns the authoritative ordered name and retry decisions. M4 owns client-facing consistency behaviour and tests them through the Consensus boundary. M3 registers routes without reimplementing handlers. M1 drives workloads. M3 implements the controls those workloads invoke.

## Stewardship outside routine agent scope

These files stay read-only to all member agents unless a specific change receives explicit approval. Steward coordinates a separately reviewed change. Shared contract changes always require [the contract gate](INTERFACES.md#contract-change-gate).

| Steward | Files and deliverables | Review |
|---|---|---|
| M1 | src/distributedfs/common/, tests/contracts/, README.md, AGENTS.md, docs/AGENT_DEVELOPMENT_PROTOCOL.md, docs/INTERFACES.md, docs/OWNERSHIP.md, docs/roles/, docs/agent-prompts/, video assembly | All owners, contract examples and prompt checks |
| M2 | docs/ARCHITECTURE.md, docs/ASSIGNMENT_ANALYSIS.md, docs/TRACEABILITY_MATRIX.md, docs/DECISIONS.md, docs/REQUIREMENTS.md, docs/PROJECT_CHARTER.md, group report assembly | M4 and all report authors |
| M3 | src/distributedfs/__init__.py, .gitignore, pyproject.toml, requirements*.txt, docs/DOCKER_SETUP.md, docs/GIT_WORKFLOW.md, docs/DEVELOPMENT_WORKFLOW.md, docs/IMPLEMENTATION_PLAN.md, docs/PROJECT_STATUS.md, docs/SUBMISSION_CHECKLIST.md, docs/HANDOFF.md, final packaging | All, second laptop rehearsal |
| M4 | docs/TESTING_AND_DEMO.md, docs/RISKS.md, experiment result collation | M1,M3 |

M1 coordinates contract-change records and the ownership policy. M3 maintains CI, hooks, tooling tests, repository validators and GitHub templates with all-member review. M4 collates docs/results/. Shared paths require the [shared PR procedure](GIT_WORKFLOW.md). The PDF in docs/assignment/ is immutable. M2 verifies its hash. Each student writes and defends their own section and evidence. New paths require an agreed owner first.
