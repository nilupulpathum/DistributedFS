# Three-week roadmap

Day 1 is team kickoff, not an inferred calendar date. Confirm the Week 12 cutoff. Preserve the final two days for rehearsal and submission. Work in small reviewed increments on the four continuing branches. Parallel tasks use contract doubles until peers land.

| Milestone | Window | M1 | M2 | M3 | M4 | Exit evidence |
|---|---|---|---|---|---|---|
| 0 Foundation | Before kickoff | Check trace types | Review log types | Validate Docker | Verify receipt shapes | Starter tests and reviewed contracts |
| 1 Independent modules | Days 1–4 | Clock fixtures and tracing | Vote persistence and elections | Transport, identities and runtime | Durable put and fetch | Unit failures and successes reproducible per role |
| 2 Shared services | Days 5–7 | Envelope hooks and CLI | Log matching and application | Startup and probes | Receipt validation and file API | Three voters exchange traced RPCs, elect and reach stores |
| 3 Integration | Days 8–11 | Retry, concurrent clients | Quorum, ledger and reads | Route assembly and deadlines | Propose, read, reconcile | One create survives restart, race and checksum verified |
| 4 Distributed execution | Days 12–13 | Client evidence | Five-voter checks | Demo topology and controls | Missing replica repair | Eight independent services, one healthy end-to-end trace |
| 5 Failure testing | Days 14–17 | E3,E5 | E1,E2 | E4,E7 and timing | E0,E6 | All five challenges attempted by day 14, measured repeats and fixes by day 17 |
| 6 Submission | Days 18–21 | Assemble video | Assemble PDF | Package and verify | Recalculate evidence | Day 18 report, 19 recording, 20 clean rehearsal, 21 submission buffer |

Each member records design choices and measurements as they work and writes their own section. Review daily. If the day-5 election or day-11 create gate slips, pair-review the failing interface, freeze nonessential conveniences and retain every mandatory scenario. Do not weaken quorum or omit fault evidence to meet the date.

## Daily checks during integration

| Day | Owner and observable outcome |
|---|---|
| 1 | All clone from dev, check identity and build the Docker image. Run the starter tests and record available laptop resources. |
| 2 | All approve personal plans and test their path boundaries. M2 demonstrates the restart fixture. |
| 3 | M3 records a real HTTP exchange between containers. Record runtime resource usage as services come online. |
| 4 | M1 and M3 match stamped requests and replies by message ID. |
| 5 | M2 shows one leader elected among three voters and a durable vote across restart. |
| 6 | M4 stores and fetches bytes from an independent store and verifies the digest. |
| 7 | M2 and M4 trace a metadata-to-store request and receipt over the real network. |
| 8–9 | Connect receipt verification to quorum submission. By day 9 show a replicated create in the committed catalog. |
| 10–11 | All integrate CLI retry and download. By day 11 race two namesake uploads, list one winner and verify bytes. |
| 12 | M2 and M3 recover service after killing the current leader during writes. |
| 13 | M3 splits and heals the eight-container topology. M1 demonstrates skew. |
| 14 | All run E1–E5 and record gaps, failures and next owners. |

Use [phase gates](DEVELOPMENT_WORKFLOW.md) to distinguish prerequisites, integrated results and measurements. M3 coordinates the environment. Each role owns its distributed checks. Keep days 15–21 for repeat trials, fixes and submission as scheduled above.

## Merge sequence

1. Review the common contracts and both configs together. Merge M1 timing hooks and M3's bounded envelope transport. Test a real request and response.
2. Merge M2 election and storage-independent catalog tests in parallel with M4 disk and receipt tests. Confirm no data bytes in metadata.
3. M3 wires factories. M4 submits to M2, M1 exercises the full public API. Verify names, hashes, retry IDs and both availability thresholds.
4. Integrate recovery and controls. Move to fresh five-voter volumes. Run [experiments](TESTING_AND_DEMO.md), compare histories and preserve anomalous trials.
5. Rehearse on another laptop from the reviewed commit. Record the tested revision in the report.
