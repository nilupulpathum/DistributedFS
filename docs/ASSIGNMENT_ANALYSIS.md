# Reading the SCS2314 brief

[Official brief, all four pages](assignment/SCS2314_Group_Assignment.pdf) · [Traceability matrix](TRACEABILITY_MATRIX.md) · [Submission checklist](SUBMISSION_CHECKLIST.md)

University of Colombo School of Computing, SCS2314 Middleware Architecture. The assignment assesses LO5 and draws on LO1–LO3. Four students design, build and evaluate one system that handles crashes, drifting clocks and network splits. Distributed file storage is a sample domain on p. 2. It gives every role a concrete problem when two writers claim the same name while the leader or storage peers are unavailable.

## What the examiner looks for

Page 1 assigns one mechanism per person. Each must defend the design alone and should review and test peers' work. Describe the interfaces early. Page 2 sets the minimum deployment and observation requirements. Page 3 lists the deliverables, five possible live challenges and weights. Page 4 describes performance bands and restrictions. The [matrix](TRACEABILITY_MATRIX.md) classifies each requirement.

| Criterion | Marks | Evidence for the excellent band |
|---|---:|---|
| G1 Architecture | 10 | Compare unified and split storage, explain both thresholds and show the RPC boundaries. |
| G2 Integration | 15 | Trace one client request through all four mechanisms in a running cluster. |
| G3 Fault testing | 10 | Run all five challenges, report measurements and explain anomalies. |
| G4 Communication | 5 | Concise group argument, accurate diagrams and reproducible evidence. |
| I1 Role design | 25 | Defend invariants, implementation choices and edge cases with code. |
| I2 Evaluation | 15 | Compare failure results, costs, alternatives and limitations. |
| I3 Viva | 20 | Explain own mechanism, interactions, failures and alternatives independently. |

The group shares 40 points. Each student earns up to 60 more. Bands on p. 4 are excellent 80–100%, good 65–79%, satisfactory 50–64% and poor below 50%. Separate modules without integration lose G2 evidence. Descriptive claims without data weaken G3 and I2.

## Authority and interpretation

- PDF mandates core student work. Networking, serialization and container libraries are allowed. A coordination framework would still require original, identified, evaluated contributions by every student. Kubernetes and similar orchestration are prohibited. The team chose to build the mechanisms directly.
- AI usage is unspecified in the PDF. The team requires student authorship of the core. Agent help is confined to guidance, scaffolding, tests and review. No extra lecturer instructions reported.
- Page 1 asks for one leader per term. Show unique leadership in successful terms, explicitly log a split vote with zero winners if observed, and verify no term elects two leaders. Ask the lecturer about any stricter interpretation before claiming compliance.
- Page 2 recommends five majority participants and Compose. The team requires Docker. Both profiles are fixed memberships. Page 2 allows other architectures. File sizes, naming, retry rules and consistency choices are project decisions.
- The team uses application-level skew of one node's wall clock and controlled transport faults on real HTTP paths. Expose these mechanisms in the report. The PDF does not prescribe OS-level tooling.
- Week 12 is the official deadline. The team reports three weeks remaining. Exact cutoff, submission portal, assigned identities and viva slot remain unconfirmed. Get these from the course site. Keep private details out of repository history.
- Page 3 requires one ZIP with a submission README and group PDF. The video and repository are linked there. Missing components earn zero. Prepare every demo even if the examiner chooses a subset.
