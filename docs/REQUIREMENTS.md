# DistributedFS acceptance specification

[Assignment IDs](TRACEABILITY_MATRIX.md) define the academic scope. The following are team-selected, testable targets for the completed application. They are unverified until implemented.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| F1 · P1 | Upload 0–65,536 bytes using a unique case-sensitive flat name and UUID. | Empty and full-size succeed, oversized and invalid names fail. Response follows durable storage and metadata application. |
| F2 · P1 | Download committed bytes and list committed names with size, hash and original locations. | Compare bytes and SHA-256. A staged or losing object never appears. |
| F3 · A11,A13 | CLI status and concurrent client histories. | Show role, term, commit, applied, health or unreachable for each peer. Log timestamps, IDs, operation, result/error and returned value or digest. |
| F4 · P2 | First committed create for a name wins. | Two distinct IDs race. One success, one conflict, one catalog entry. Identical retry reproduces result. Reused ID with different input fails. |
| D1 · A02 | Causal trace ordering under skew. | Every matched send precedes receive logically across nodes. Show wall-clock inversions and cost. |
| D2 · A03 | Fixed voter consensus. | Three of five in demonstration, two of three in development. One leader at most per term. No committed prefix rollback. |
| D3 · A04 | Failure suspicion, failover and safe catch-up. | Log transitions using monotonic durations. Restart same ID and volume, converge without editing membership. |
| D4 · A05 | Target all three stores, require at least two distinct valid durable acknowledgements before proposing. | One store offline permits new data. Two offline prevent fresh creates. Read from any verified available copy after metadata barrier. |
| D5 · P2 | Target linearizable file namespace. | Successful create visible to subsequent successful reads, even after election. Isolated former leader cannot serve new reads. |
| N1 · P3 | Bound all waits and serialize shared state. | Inject delay beyond RPC deadline. No indefinite requests or concurrent file corruption. |
| N2 · A08–A15 | Docker, REST, independent volumes, repeatable setup, full fault controls. | Rehearse E0–E7, including clearing faults. |
| N3 · P4 | Student authorship and independent history. | Review each small change, test record and member commit. |
| N4 · A16–A21 | Deliver evidence, repository, report, video and submission package. | Follow [submission checklist](SUBMISSION_CHECKLIST.md). |

## Failure contract

| Condition | Client-visible behaviour | Recovery invariant |
|---|---|---|
| Candidate, no leader or stale leader | Hint or unavailable, bounded discovery | No speculative success |
| Minority or no quorum | Reject new reads and writes or time out | No stale reads or contradictory commits |
| Fewer than two valid durable acknowledgements | Fresh write unavailable | Keep unreferenced bytes hidden |
| Partial upload or lost response | Outcome may be unknown | Retry identical request ID and payload. Never assume rollback |
| Crash and restart | Temporary errors during election or repair | Replay durable state in order and catch up before service |
| Corruption | Skip bad source, fail if no verified copy | Replace only from matching verified bytes |
| Duplicate or reordered RPCs | Idempotent handling or stale rejection | Never count duplicate voters or stores |
| Concurrent conflict | One committed winner for distinct IDs | Never overwrite winning data |

Fault tests assume crash/restart with original volumes, trusted messages and eventual connectivity. Losing every valid copy or a permanent voter majority is outside the recovery guarantee. Availability depends separately on voter quorum and storage reachability.
