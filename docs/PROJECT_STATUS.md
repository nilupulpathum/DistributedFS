# Milestone 0 · Starter prepared

Baseline on 14 December 2026. The team reported three weeks remaining. Confirm the actual Week 12 cutoff. The approved Docker design, assignment mapping, shared contracts, branch and ownership rules, four guides, four prompts and four personal backlogs are present. See [validation and inventory](HANDOFF.md).

| Member | Implementation progress | Next dependency |
|---|---|---|
| 1 | No clock or client implementation | Message pairs and scripted HTTP client responses |
| 2 | No election, log or catalog implementation | Durable vote fixture and controlled peer responses |
| 3 | Compose scaffold only, no live runtime | Validate both profiles on Docker, then provide transport doubles |
| 4 | No stores or replica decisions implemented | Isolated volumes and receipt fixtures |

No integration, benchmark, fault experiment, video or final report has run. No claim of availability, durability or strong consistency has been verified. The initial Docker build and service checks remain pending on a Docker host. Python contract work can proceed. No additional design decision blocks the first component increments.

The maintainer publishes the reviewed baseline, invites members and confirms cutoff and examiner access. Members use [their own plans](../README.md#member-start) for progress. Members now target dev for integration and reserve main for stable promotions. Each has a separate plan, progress journal, viva record and mechanism-specific integration suite. CI and branch review rules must be verified on GitHub after publication. M3 refreshes this shared snapshot through reviewed updates at integration gates. Record commit, actual tests, blockers and next owner at each gate.
