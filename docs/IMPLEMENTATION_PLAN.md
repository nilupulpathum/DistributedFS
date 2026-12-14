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

Each member records design choices and measurements as they work and writes their own section. Review daily. If the day-7 election or day-11 create gate slips, pair-review the failing interface, freeze nonessential conveniences and retain every mandatory scenario. Do not weaken quorum or omit fault evidence to meet the date.

## Merge sequence

1. Review the common contracts and both configs together. Merge M1 timing hooks and M3's bounded envelope transport. Test a real request and response.
2. Merge M2 election and storage-independent catalog tests in parallel with M4 disk and receipt tests. Confirm no data bytes in metadata.
3. M3 wires factories. M4 submits to M2, M1 exercises the full public API. Verify names, hashes, retry IDs and both availability thresholds.
4. Integrate recovery and controls. Move to fresh five-voter volumes. Run [experiments](TESTING_AND_DEMO.md), compare histories and preserve anomalous trials.
5. Rehearse on another laptop from the reviewed commit. Record the tested revision in the report.
