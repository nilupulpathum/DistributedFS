# Experiment summaries

Keep raw observations local under `evidence/ordering/`, `evidence/consensus/`, `evidence/fault-tolerance/` or `evidence/replication/`. Put combined trials under `evidence/integration/`. Use a revision and trial subdirectory. Ignore raw files in Git. Keep a private backup for report preparation.

Each owner records a sanitized Markdown summary in their own `docs/development/memberN/` directory. M4 collates reviewed summaries here via a shared PR. Remove personal details, credentials, machine-specific paths and file contents. Never turn a missing observation into a zero.

| Required field | What to retain |
|---|---|
| Identity | Trial ID, experiment and requirement, member, commit hash, UTC start and duration |
| Conditions | Laptop class, image, cluster profile, timing settings, workload, repetitions and fault timing |
| Procedure | Exact invocation, initial state, reset steps and expected invariant |
| Observations | Actual client outcomes, values and errors, sample counts, units, median and range, missing samples |
| Interpretation | Discrepancies, trade-offs, limits, reproduction steps, reviewer and fixes to retest |

M1 counts skew inversions and paired overhead. M2 records term, leader replacement time and acknowledged operations. M3 times suspicion, service interruption and catch-up separately. M4 records receipt count, replication latency, conflict outcomes, bad digests and repair duration. See the [runbook](../TESTING_AND_DEMO.md). No trials have been run.
