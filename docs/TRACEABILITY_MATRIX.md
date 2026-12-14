# Requirement traceability

[Brief](assignment/SCS2314_Group_Assignment.pdf). M1–M4 are people. E identifiers link to the [experiment procedures](TESTING_AND_DEMO.md). A rows classify the brief. P rows identify project obligations derived from it or chosen by the team. “All” requires each student to produce evidence.

| ID | Brief requirement | Page | Priority | Proposed implementation | Owner | Verification | Demonstration |
|---|---|---|---|---|---|---|---|
| A01 | Four owners in one functioning system | 1 | Mandatory | One end-to-end upload across four modules | All | Trace ID across services | E0 |
| A02 | Order distributed events under skew, show baseline and overhead | 1 | Mandatory | Lamport stamps on requests and replies | M1 | Known send/receive pairs, paired timings | E3 |
| A03 | Election and agreement, replacement, no contradictory or lost commits | 1 | Mandatory | Fixed Raft voters and durable log | M2 | Term history, prefix and retry tests | E1,E2 |
| A04 | Detection, failover, redundancy and restart | 1 | Mandatory | Probes, timeouts and rejoin | M3 | Controlled timers, outage and catch-up times | E1,E4 |
| A05 | Replicate with justified consistency, conflicts and partition behaviour | 1 | Mandatory | Verified immutable copies and ordered create decisions | M4 | Compare digests, conflicts and minority failures | E2,E5,E6 |
| A06 | Justify architecture and document interfaces | 1,3 | Mandatory | Hybrid design and typed contracts | M2 | Peer design review | Explain upload diagram |
| A07 | Choose domain and architecture | 1–2 | Optional | Suggested storage scenario | M2 | Map every role to real work | E0 |
| A08 | At least three separate processes or containers | 2 | Mandatory | Independent service volumes and ports | M3 | Compose ps and IDs | E0 |
| A09 | Five majority participants | 2 | Recommended | Five metadata voters | M3 | Check membership and threshold | E2 |
| A10 | Networked middleware | 2 | Mandatory | HTTP REST peer routes | M3 | Multi-container round trip | E0 |
| A11 | Concurrent timestamped client successes, errors and values | 2 | Mandatory | Two CLI writers, JSONL | M1 | Compare both histories | E5 |
| A12 | Stop, delay or drop, partition, skew on demand | 2 | Mandatory | Docker stop and controlled faults | M3 | Verify rules and clearing | E1–E4,E7 |
| A13 | Show each node's state | 2 | Mandatory | Status plus logs | M1 | Inspect all endpoints | E0–E4 |
| A14 | Reproducible setup | 2–3 | Mandatory | Fresh clone instructions and scripts | M3 | Clean build rehearsal | E0 |
| A15 | Compose | 2 | Recommended | Required by team | M3 | Validate Compose | E0 |
| A16 | Git source, scripts, setup, individual history | 3–4 | Mandatory | Reviewed member branches | All | Review commits per author | Show history |
| A17 | PDF with group design, role integration, fault results and four personal sections | 3 | Mandatory | Assemble measured sections | M2 + all | Check against rubric | Report walkthrough |
| A18 | YouTube video ≤15 min with each presenter and faults | 3 | Mandatory | Rehearsed recording | M1 + all | Verify duration and link | E0–E5 |
| A19 | Live failures and individual viva | 3 | Mandatory | Rehearse all scenarios and alternatives | All | Mock viva | E1–E5 |
| A20 | Week 12 ZIP of exactly README and PDF, complete or zero | 3 | Mandatory | Include names, indices, emails, roles and both links | M3 | Open ZIP and test access | Submission review |
| A21 | Measured fault results in video and report | 3 | Mandatory for G3 | Raw evidence and repeated trials | All | Recalculate results | E1–E5 |
| A22 | Implement core yourselves, explain any framework contribution | 4 | Mandatory | Student code and individual evaluation | All | Authorship review | Explain source |
| A23 | No Kubernetes or similar orchestration | 4 | Mandatory | Compose only | M3 | Inspect dependencies | Clean launch |
| A24 | Review and test peers | 1 | Recommended | Cross-member PR reviews | All | Review log | Viva |
| A25 | Language, algorithms, GUI, AI policy and exact date | 1–4 | Unspecified as mandates | See decision log and course notices | All | Confirm cutoff | Explain choices |
| A26 | Exactly one leader per term including split votes | 1 | Ambiguous | At most one, measure eventual election | M2 | Split vote test | E1 |
| A27 | Runs from instructions on a standard machine | 4 | Mandatory | Laptop Compose build | M3 | Second laptop rehearsal | E0 |

| Project ID | Origin | Priority | Design and owner | Verification and demonstration |
|---|---|---|---|---|
| P1 | Team choice for A01,A05 | Mandatory in MVP | M4 create, list, download, verify | E0,E5,E6 |
| P2 | Derived from A03,A05 | Mandatory in MVP | M2 quorum reads and retry ledger | E1,E2,E5 |
| P3 | Derived from A02,A04,A11 | Mandatory in MVP | M1 traces, M3 bounded I/O | E3,E7 |
| P4 | Team choice for A16,A22 | Mandatory in workflow | All follow role-locked loops | PR and viva audit |
