# Member 2 plan · Consensus and metadata

Branch `member2`. The student approved the three-week plan and authorized loop 1.
Keep each change inside the [Member 2 paths](../../OWNERSHIP.md).

## Loop 1 · Term and vote restart fixtures

- **Goal (D2, A03)** — After metadata-1 grants metadata-2 a vote in term 1 and
  reopens, it must refuse metadata-3 in term 1. A retry from metadata-2 with the
  same empty log can recover the original grant.
- **Scope** — `tests/consensus/test_vote_restart.py` and `docs/development/member2/`.
  Use a temporary SQLite file and scripted `RaftRPC.vote` replies. No live peers.
- **Checks** — Reopen the committed seed with and without an interrupted update.
  Verify the request order and detect double voting, a term change and blanket refusal.
- **Limit** — These checks specify the scenario. The student will supply the real
  voter in later loops. Repeat the scenario through that voter using its own database
  before claiming restart safety.
- **Intended commit** — `test(consensus): specify durable term and vote restart behaviour`

## Task 2 · Local election state

Implemented and tested locally on `member2`. The persistence layer stores the
term and vote together, rejects unsafe replacements and recovers after process
exit. See [test evidence and limits](PROGRESS.md). Understanding confirmed, viva deferred.

Intended commit — `feat(consensus): persist voter term and vote in SQLite`

## Task 3 · Observe Raft terms

Local tests passed on `member2`. [TermTracker](../../../src/distributedfs/consensus/terms.py)
checks validated requests and replies against the saved term. A newer term
requires a durable update and follower status. Delayed messages cannot roll
state back. [Tests](../../../tests/consensus/test_terms.py) use temporary SQLite
files, typed messages and one simulated disk failure. Pushed as `78ac683`. Viva deferred.

Intended commit — `feat(consensus): handle higher Raft terms and step down`

## Task 4 · Candidate log freshness

[Freshness check](../../../src/distributedfs/consensus/freshness.py) and
[tests](../../../tests/consensus/test_freshness.py) passed locally. A newer
last entry term wins even against a longer log. Equal terms require an equal
or higher last index. Use the last stored entry, including any uncommitted
suffix. Pushed as `ba26247`. Viva deferred.

Intended commit — `feat(consensus): check candidate log freshness`

## Task 5 · Receive RequestVote

[VoteHandler](../../../src/distributedfs/consensus/voting.py) combines configured
membership, term handling, previous votes and log freshness. The voter commits
its decision before replying. [Tests](../../../tests/consensus/test_voting.py)
exercise concurrent candidates, retries, restart and failures with real SQLite
and an injected log reader. Locally tested. Understanding confirmed, viva deferred.

Intended commit — `feat(consensus): persist and validate Raft votes`

## Task 6 · Election initiation and self-voting

[TermTracker.start_election](../../../src/distributedfs/consensus/terms.py)
prepares a vote request using the local log tail and persists the next term
and self-vote together. [Local checks](../../../tests/consensus/test_election_start.py)
cover restart, a second round, delayed replies and failures. Pushed as `09736e2`. Viva deferred.

Intended commit — `feat(consensus): start elections with a durable self-vote`

## Task 7 · Randomized election timeouts

[ElectionTimer](../../../src/distributedfs/consensus/election_timer.py) draws
a monotonic deadline. The serialized voter worker checks it in
`TermTracker.poll_election()` before starting a round. [Tests](../../../tests/consensus/test_election_timer.py)
use a controlled clock, scripted draws and temporary SQLite files. Local checks
passed. Pushed as `7d9f10a`. Runtime scheduling is pending.

Intended commit — `feat(consensus): randomize Raft election deadlines`

## Task 8 · Send RequestVote to peers

[VoteRequester](../../../src/distributedfs/consensus/vote_requests.py) sends
the local candidate's request once per remote voter per call. It reports
distinct grants for the active round. [Local tests](../../../tests/consensus/test_vote_requests.py)
use real SQLite and scripted transport responses. Pushed as `3c77db8`. Live HTTP integration awaits M3.

Intended commit — `feat(consensus): request votes from configured peers`

## Task 9 · Majority counting and leader promotion

[VoteRequester.run_election](../../../src/distributedfs/consensus/vote_requests.py)
collects the grants for one round. [TermTracker.try_promote](../../../src/distributedfs/consensus/terms.py)
checks the active campaign on the worker and counts the durable self-vote
once. The fixed thresholds are two of three and three of five. Local tests
passed. Runtime integration and viva review are pending.

Intended commit — `feat(consensus): promote candidates with a verified majority`

## Task 10 · Leader heartbeats and split-vote recovery

[HeartbeatSender](../../../src/distributedfs/consensus/heartbeats.py) sends one
empty AppendEntries round from the current leader to every configured peer. It
returns only same-term successful acknowledgements and discards them if a
heartbeat or higher term supersedes the round. [TermTracker.retry_campaign](../../../src/distributedfs/consensus/terms.py)
arms one fresh randomized deadline after a failed election round, and
[VoteRequester.run_election](../../../src/distributedfs/consensus/vote_requests.py)
calls it only while that round is still current. [Heartbeat tests](../../../tests/consensus/test_heartbeats.py)
use scripted transport replies and real SQLite; [split-vote tests](../../../tests/consensus/test_split_vote.py)
use a controlled clock and scripted draws. Local checks passed. Viva deferred.

Intended commit — `feat(consensus): send leader heartbeats and retry split votes`

## Task 11a · Durable Raft log

[RaftLog](../../../src/distributedfs/consensus/log.py) stores contiguous entries
in SQLite with non-decreasing terms and a monotonic commit index. It rejects
gaps, duplicate indexes, term regressions and truncation at or below the commit
index. [Tests](../../../tests/consensus/test_log.py) cover restart recovery,
conflict repair, empty state and corrupt rows. Local checks passed. Viva deferred.

Intended commit — `feat(consensus): persist Raft log entries and commit index`

## Task 11b · AppendEntries receiver

[AppendEntriesHandler](../../../src/distributedfs/consensus/append_entries.py)
checks the leader term and the `(prev_index, prev_term)` prefix before editing.
It replaces only a conflicting uncommitted suffix, appends idempotently and
commits no further than the verified prefix. [Tests](../../../tests/consensus/test_append_entries.py)
use real SQLite and cover stale terms, higher terms, duplicate delivery, conflict
repair, committed conflicts and malformed batches. Local checks passed.

Intended commit — `feat(consensus): accept and repair AppendEntries on followers`

## Task 12a · Leader replication state

[LeaderReplicator](../../../src/distributedfs/consensus/replication.py) keeps
next and match indexes per peer for one leadership. `become_leader` starts after
the local tail; a refused prefix backs up one entry per round, bounded by the
known match. Replies are checked against their round term. [Tests](../../../tests/consensus/test_replication.py)
use scripted AppendEntries replies and real SQLite. Local checks passed.

Intended commit — `feat(consensus): track per-peer replication and backtrack on refusal`

## Task 12b · Majority-based commitment

[LeaderReplicator](../../../src/distributedfs/consensus/replication.py) appends
one current-term no-op on election and commits the highest entry matched by a
majority, including the leader itself, only when that entry belongs to the
current term. [Tests](../../../tests/consensus/test_replication.py) cover the
current-term gate, self-counting, the three-voter threshold, higher terms and
commit advertisement. Local checks passed.

Intended commit — `feat(consensus): commit a current-term entry by majority match`

## Task 13a · Metadata state machine

[MetadataStateMachine](../../../src/distributedfs/metadata/state_machine.py)
applies exactly the next committed entry and commits the file effect, result
ledger and applied index in one SQLite transaction. First committed name wins;
retries compare filename, size and digest while ignoring replicas; a reused ID
with different input returns `id_reused`. [Tests](../../../tests/metadata/test_state_machine.py)
cover no-ops, conflicts, retries, restart and ordering. Local checks passed.

Intended commit — `feat(metadata): apply ordered entries with a durable result ledger`

## Task 13b · Restart replay

[replay_committed](../../../src/distributedfs/consensus/replay.py) applies log
entries in order until the applied index meets the durable commit index,
resuming after restart without reapplying. It never applies the uncommitted
tail and fails closed on inconsistency. [Tests](../../../tests/consensus/test_replay.py)
cover ordering, restart resume, ledger survival and missing entries. Local
checks passed.

Intended commit — `feat(consensus): replay committed log entries on restart`

## Task 14 · Fresh leader reads

[LeaderReader](../../../src/distributedfs/consensus/reads.py) serves a read only
when this leader has committed a current-term entry, confirms a fresh majority
for this request, and applies through commit before returning the catalog.
[Tests](../../../tests/consensus/test_reads.py) cover the gate, quorum thresholds
for three and five voters, step-down mid-round and fresh second reads. Local
checks passed.

Intended commit — `feat(consensus): serve reads only after a fresh majority round`

## Task 15 · Leader submit path

[LeaderSubmitter](../../../src/distributedfs/consensus/submissions.py) appends
one command entry, replicates it through [LeaderReplicator](../../../src/distributedfs/consensus/replication.py),
commits by majority, applies through the state machine and returns the ledger
result. `become_leader` is idempotent within a term and the state machine gained
`result_for`. [Tests](../../../tests/consensus/test_submission.py) cover creation,
quorum loss and retry, conflicts, reused IDs, step-down and concurrency. Local
checks passed.

Intended commit — `feat(consensus): submit commands through replication and application`

## Task 16 · Service factory, run loop and progress

[build](../../../src/distributedfs/consensus/service.py) returns
`(RaftRPC, Consensus, run, progress)`. `ConsensusService` owns every component on
one SQLite worker, replays at construction, and `run()` drives election polling,
leader replication and replay until cancelled. [Tests](../../../tests/consensus/test_service.py)
cover the factory, election to a committed leader, submit/read through the built
service, startup replay and cancellation. Local checks passed.

Intended commit — `feat(consensus): expose the service factory, run loop and progress`

## Task 17 · Integrated three-voter E1/E2

[Cluster tests](../../../tests/integration/consensus/test_cluster.py) run three
built services delivering vote/append RPCs to each other in process. They show
one settled leader, a committed write surviving leader crash and replacement, a
restarted node catching up after healing, and an isolated old leader refusing
reads. Local checks passed.

Intended commit — `test(consensus): demonstrate leader uniqueness and recovery across three voters`

## Task 18 · Five-voter demonstration check

The [cluster harness](../../../tests/integration/consensus/test_cluster.py) now
accepts a profile. At five voters it settles a leader, commits on all five,
isolates the leader and crashes a follower, then elects and commits through
the remaining three before healing and restarting the crashed voter. Local
checks passed repeatedly.

Intended commit — `test(consensus): demonstrate five-voter majority and recovery`

## Approved sequence

Week 1 covers persistence, elections, log matching and initial application.
Week 2 covers commitment, retries, reads, five voters and the first E1/E2 trials.
Week 3 covers repeated measurements, fixes, the group PDF and viva rehearsal.

| Stage | Area | Objective | Dependency | Test and exit condition |
|---|---|---|---|---|
| 1 | `src/distributedfs/consensus/` | Specify persisted term and vote restart behaviour | Temporary SQLite | No different second vote survives restart |
| 2 | `src/distributedfs/consensus/` | Student implements term, freshness, voting and election as separate increments | Fake transport and deadlines | Stale candidate denied, split vote retried, higher term steps down |
| 3 | `src/distributedfs/consensus/` | Student implements durable prefix matching, repair and commitment in separate loops | AppendEntries fixtures | Stale responses ignored, repeated peers never create quorum, committed prefix preserved |
| 4 | `src/distributedfs/metadata/` | Apply one ordered entry, then ledger and restart replay | CreateFileCommand fixtures | First name wins, retry outcome stable, no-op advances index |
| 5 | `src/distributedfs/consensus/` | Add current-term gate and fresh read round | Fake isolated leader | Unconfirmed leader cannot serve reads |
| 6 | `src/distributedfs/consensus/` | Expose factory and progress, integrate crash recovery | M3 transport or double | E1 and E2 reconcile all committed results |

Use one observable change per loop. Split multi-part stages before starting them. Record intended commit subject, owned paths, prerequisites and a failing or boundary case for the selected increment. Use doubles until peers integrate.

**Initial dependency strategy** — Use an injected monotonic scheduler, deterministic election draws, scripted per-peer HTTP responses and an isolated SQLite path. Make duplicated and delayed replies explicit.

**Validation** — `python -m pytest -q tests/contracts tests/consensus tests/metadata tests/integration/consensus -m "not cluster"`. Add focused tests before claiming implementation.

## Checkpoints

Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Wait for a separate NEXT for each subsequent loop. All six stages are implemented; next cover the final verification pass and then viva preparation.

Integration suite — `tests/integration/consensus/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md).
