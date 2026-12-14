# From one task to a demonstrated feature

Start with [Git setup](GIT_WORKFLOW.md), [Docker setup](DOCKER_SETUP.md) and the [matching prompt](../README.md#member-start). The agent follows the [one-loop protocol](AGENT_DEVELOPMENT_PROTOCOL.md). Each student owns their academic work and keeps their own records. Use the [calendar](IMPLEMENTATION_PLAN.md) to run early integration trials while independent development continues.

| Phase | Required evidence to advance |
|---|---|
| 0 · Understand | Explain the upload path, own mechanism, two neighbouring interfaces, allowed files and active branch. |
| 1 · Plan | Student approves an ordered plan of small changes, dependencies, acceptance tests and commit subjects. |
| 2 · Foundations | Focused tests exercise real boundary code and test doubles. Run the first real inter-container exchange as soon as transport is ready. |
| 3 · Core | Student-authored mechanism passes normal, boundary and failure tests. Student explains the invariant and an alternative. |
| 4 · Integration | Record a reviewed dev revision and reproducible exchange with real peer implementations in Docker. |
| 5 · Evaluation | Complete assigned [experiments](TESTING_AND_DEMO.md), reconcile outcomes and retain measurements and limitations. |
| 6 · Academic sign-off | Personal report section, sanitized evidence, three viva answers and presentation rehearsal reviewed by a peer. |

Apply these gates per feature. A completed local component may still be waiting on another owner's work. Track that explicitly in PROGRESS.md. Never report a mock run as integrated.

## Definition of done

**Before the local commit**

- [ ] One feature meets the stated acceptance criterion. Normal behaviour, edge cases, relevant faults and regressions pass. Record any genuinely inapplicable tests with reasons.
- [ ] No unrelated edits. Branch, staged paths and typed contracts checked. Shared changes used [contract review](contract-changes/README.md).
- [ ] The student can explain correctness, failure behaviour, trade-offs and peer dependencies. Personal records reflect the work and tests.

**After the local commit**

- [ ] Verify hash and subject. Ask permission to push the exact pending commits. Record any pending decision when resuming. A declined push leaves the commit local.
- [ ] List the integration owner, actual dependency, unresolved limits and next small task. Wait for NEXT.

**Before integration or evaluation claims**

- [ ] Approved push and peer-reviewed PR into dev. Required CI checks pass. Run the real interface with its consumer and record the revision and result.
- [ ] Use the relevant experiment in [the runbook](TESTING_AND_DEMO.md) and retain [sanitized results](results/README.md) before claiming measured behaviour. Promote only a rehearsed milestone from dev to main.
