# Member 2 · Viva practice

**Starting questions** — Why must votes be durable? Why is a majority of an old-term entry alone insufficient? How does a stale leader fail a read? Avoid counting replies instead of distinct voters.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal. No completed answers or measurements yet.

## Agent-prepared study notes

Understanding confirmed for Tasks 1 through 8. Viva review for later tasks
remains deferred. Try answering each question aloud before reading the notes.
The examples describe required behaviour. No live election has been demonstrated.

### Task 1 · One vote per term

**1. Why save a vote before replying?**

A term is an election round. A voter can support at most one candidate in that
term, even across restarts. Once a candidate receives a grant, it can count it
immediately. If the voter crashes before saving the grant, the candidate still
counts it but the voter may forget it.

**2. How could two candidates each get a majority?**

Draw three voters A, B and C. Assume B and C both stand for election in term 1
and each votes for itself.

| Event | Votes for B | Votes for C |
|---|---|---|
| Both candidates vote for themselves | B | C |
| A grants B a vote | A, B | C |
| A restarts, forgets its vote and incorrectly grants C a vote | A, B | A, C |

Both groups have two voters. A belongs to both. Any two majorities overlap,
so preventing each voter from backing two candidates protects election safety.
A split vote can also leave a term with no winner.

**3. What if the first reply gets lost?**

With the term and logs unchanged, B can repeat its request. A can confirm the
same decision. B counts A once, however many replies arrive. C is a different
candidate and must be refused in that term.

**Evidence to show** — [Restart fixtures](../../../tests/consensus/test_vote_restart.py)
check a temporary SQLite record and separately check scripted responses to
`RaftRPC.vote`. The scripted responses do not exercise a running voter.

### Task 2 · Recovering election state

**1. Why keep the term and candidate together?**

The candidate belongs to a particular term. After a crash the voter must see a
complete saved pair. For example, mixing term 8 with the vote from term 7 could
make it refuse an eligible candidate in term 8. An atomic update keeps the two
fields consistent.

**2. Why is an unreadable database different from a new one?**

A new voter starts at term 0 with no vote. An unreadable file might contain a
vote that another node already counted. Starting over could allow a second
grant. The voter must report the failure and avoid granting a vote.

**3. Why use a file instead of an in-memory database?**

An in-memory database disappears when its last connection closes. A committed
record in a file can survive reopening on the same volume. Each voter needs
its own file. Member 3's runtime must preserve the node identity and volume
when restarting the service.

**Evidence to show** — [Persistence tests](../../../tests/consensus/test_persistence.py)
cover startup, reopening with and without a vote, replacing a saved pair,
separate files, unsafe overwrites and invalid data. All 13 passed locally.
One child process exited immediately after saving, without closing SQLite.
The parent recovered the same term and vote. This covers a process exit after
commit. It leaves power failure and a crash during commit untested.

**Code walkthrough** — In [persistence.py](../../../src/distributedfs/consensus/persistence.py),
`initialize()` creates the table and first row together. `load_state()` validates
the saved fields. `save_state()` reserves the SQLite writer before reading the
old pair. This prevents another writer from changing the vote between the
check and the update. A repeated identical vote is safe. Clearing or replacing
that vote in the same term raises an error. The transaction rolls back on error.

**Follow-up practice** — Why reserve the writer before reading? What happens
if the saved row is missing? Which crash scenario did the subprocess test cover?

### Task 3 · Higher terms and stepping down

**1. Why must a leader step down even when a follower rejects its request?**

Suppose A leads in term 3. B rejects A's append request and reports term 7.
The rejection says B did not accept that append. The term tells A that its
leadership is outdated. A becomes a follower, discards its leader hint and
saves term 7 with no vote. B's reply gives no evidence that B is the leader.
When A restarts it remembers term 7 and starts as a follower.

**2. When can the role change while the vote stays the same?**

A candidate in term 3 can receive a valid term-3 heartbeat from the elected
leader. It follows that leader and keeps its original vote. Erasing the vote
would let it vote twice in one term. A delayed term-2 heartbeat changes nothing.
An equal-term vote reply alone does not establish leadership.

**3. What happens if the disk fills while saving a higher term?**

The old leader relinquishes authority first. The write error reaches the
caller. The tracker keeps its last confirmed state for inspection and blocks
further messages. Continuing with the older term could cause unsafe decisions.
The runtime must stop serving requests until the voter can recover safely.

**Code walkthrough** — Open [observe](../../../src/distributedfs/consensus/terms.py)
and trace a rejected append reply through the term comparison, SQLite save
and role change. Compare it with an append request that identifies a leader.
[The 16 local tests](../../../tests/consensus/test_terms.py) cover typed messages
and real database reopening. They do not demonstrate a network election,
timer cancellation or agreement among multiple voters.

### Task 4 · Candidate log freshness

**1. Can a shorter log be more up to date?**

Yes. Compare the terms of the final entries first. Only when those terms
match does the index decide. Suppose the voter ends at term 4, index 8.

| Candidate last term | Last index | Passes freshness? | Reason |
|---|---|---|---|
| 3 | 20 | No | The longer log ends in an older term. |
| 5 | 7 | Yes | The shorter log ends in a newer term. |
| 4 | 7 | No | Same term, lower index. |
| 4 | 8 | Yes | Equal is sufficient. |

Choosing by length alone would favour the first candidate over the second.
Raft uses this voting restriction together with majority overlap and log
replication rules to protect committed entries.

**2. Why can a voter advance to term 9 and still deny a candidate?**

The election term describes the current round. The last log term describes
when the final entry was created. In the [test](../../../tests/consensus/test_freshness.py),
the voter advances from term 5 to 9 and clears its old vote. The candidate's
log ends in term 3 while the voter's ends in term 4. The candidate fails the
freshness check. The voter remains free to consider another candidate.

**3. Which local entry should the voter compare, and what if there is none?**

Use the final stored entry, including an uncommitted entry or a leader no-op.
Using only the commit index could hide a newer entry. A known empty log has
term 0 and index 0. A read error leaves the log unknown, so the voter cannot
safely assume it is empty.

**Code walkthrough** — [The comparison](../../../src/distributedfs/consensus/freshness.py)
uses Python's left-to-right tuple ordering. It only answers the freshness
question. A vote still requires an eligible candidate, a valid election term
and a compatible previous vote. The 14 local tests do not establish that a
cluster can elect a leader.

### Task 5 · Receiving a vote request

**1. How can two candidates race without both receiving a vote?**

Suppose B and C both ask A for a vote in term 3. Both logs qualify. A's
single SQLite worker runs one decision at a time. If B wins the race, A
persists `(3, B)` before returning a grant. C then finds a vote for B and
receives a refusal. An in-memory lock alone would forget the decision on restart.
The configured voter list also matters. A fifth voter belongs to the demo
cluster but cannot advance a three-voter development node's term.

**2. Can a higher-term request be refused without wasting the vote?**

Yes. A first adopts the higher term and clears the prior term's vote.
If B's last log entry is too old, A replies with its current term and
`granted=False`. A can still grant C a vote in that term if C qualifies.
An unreadable local log is a different case. A cannot judge freshness and
reports an operational error instead of assuming its log is empty.

**3. What if the candidate times out while the voter is saving?**

The caller can stop waiting while the worker continues. A saved vote still
counts as the voter's one choice in that term. A retry by the original
candidate can receive the same grant if it still qualifies. The candidate
must count that voter only once. A failed write blocks further decisions
until recovery because the voter cannot safely confirm what reached disk.

**Walkthrough** — Follow [VoteHandler.vote](../../../src/distributedfs/consensus/voting.py)
through [TermTracker.record_vote](../../../src/distributedfs/consensus/terms.py).
Compare the [race and timeout tests](../../../tests/consensus/test_voting.py).
The tests cover one receiving voter with real SQLite and an injected log tail.
They do not demonstrate a majority election or network failover.

### Task 6 · Starting an election

**1. Why must the new term and self-vote be saved together?**

Suppose A starts term 6 and counts itself. If A sends requests before saving
its choice, a crash could let it forget that vote and support B in term 6.
One SQLite transaction records both fields. After restart A is a follower
with its term-6 vote still assigned to A. If the write fails, the method
raises before returning a request and blocks further campaigning until recovery.

**2. What changes between retrying a message and starting another election?**

Retrying a message uses the original request and term. A new election advances
the term and reads the log tail again. In the test, a candidate moves from term
6 to 7 and ignores a delayed grant for term 6. A term-8 refusal makes it step
down because the reply reveals a newer term.

**3. Why does a self-vote leave the node in the candidate role?**

One voter contributes one vote. A three-voter cluster needs two distinct
votes, and a five-voter cluster needs three. A candidate still needs one or
two other voters respectively. A repeated reply from the same voter cannot
increase the count.

**Walkthrough** — Trace [the local transition](../../../src/distributedfs/consensus/terms.py)
from term 5 with a final entry at index 8 in term 4. The request advertises
election term 6, last index 8 and last term 4. An empty log uses two zeros.
A read error prevents a request. [The eight tests](../../../tests/consensus/test_election_start.py)
cover local state and recovery. A live election still requires timers, peer
requests and a majority decision.

### Task 7 · Randomized election deadlines

**1. Why draw a new timeout for each round?**

If several followers start together, they may vote for themselves and split
the vote. Independent draws give one voter a chance to start earlier in the
next round. In development each draw is between 800 and 1,500 ms. Polling
reads the same deadline until a reset. Drawing on each poll could keep
postponing the election.

**2. Why use a monotonic clock?**

Election timeouts measure elapsed time. A wall-clock adjustment could make a
healthy leader appear overdue. The timer converts milliseconds to nanoseconds
and compares the monotonic reading with the deadline. The test checks one
nanosecond before expiry and exactly at expiry.

**3. Which messages should postpone a campaign?**

Suppose the deadline is 800 ms. A valid leader heartbeat arrives at 799 ms
and the next draw is 800 ms. The new deadline is 1,599 ms. Granting a vote
also refreshes the deadline. Stale heartbeats and refusals by a follower
cannot keep an election from starting. A leader ignores its timer and gets a
fresh interval on stepping down.

**Walkthrough** — Follow [the timer](../../../src/distributedfs/consensus/election_timer.py)
into [poll_election](../../../src/distributedfs/consensus/terms.py). An expired
follower or candidate starts one round and saves its self-vote. The next poll
uses a new deadline. [The tests](../../../tests/consensus/test_election_timer.py)
drive these checks directly. Live timing still depends on the runtime's polling interval.

### Task 8 · Requesting votes from peers

**1. Why contact two peers in development and four in the demonstration?**

Each configured voter except the candidate gets one request. The candidate
already saved its own vote. All requests in the round carry the same trace ID
so the team can follow them across containers. The transport validates the
reply sender. The requester associates each grant with the contacted voter ID.

**2. What happens if one peer grants a vote and another never answers?**

Requests run concurrently. The slow peer reaches its RPC deadline and
contributes no vote. The fast grant remains available if the round is current.
In a three-voter cluster that grant plus the self-vote would reach two votes.
Five voters require three. Task 9 handles promotion.

**3. Can two grants become unusable before the round finishes?**

Yes. Suppose A campaigns in term 2. Two peers grant votes, then a third
refuses in term 5. A must step down and persist term 5 with no vote. The
term-2 grants are discarded. Even a heartbeat in term 2 can end A's candidacy.
The next step must recheck the role and term because they can change again
while the result waits for processing.

**Walkthrough** — Follow [request_votes](../../../src/distributedfs/consensus/vote_requests.py)
from the first campaign check to the final one. Compare the slow-peer,
cancelled-round and disk-error [tests](../../../tests/consensus/test_vote_requests.py).
Peer failure costs one possible grant. Failure to persist a higher term makes
the local voter unavailable. The tests simulate network responses.

### Task 9 · Majority counting and leader promotion

**1. Why does a five-voter cluster still need three votes if two nodes are offline?**

The majority comes from the configured membership at election start. Any
two groups of three among five overlap. A voter in that overlap can support
only one candidate per term. Shrinking the denominator to reachable peers
could let two isolated groups both claim leadership.

**2. How many votes does A have if B replies twice and A also appears in the replies?**

A has two distinct votes, its durable self-vote and B's grant. That elects A
in the three-voter profile. In the five-voter profile A still needs one more
configured voter. A storage node or an unknown peer contributes zero.

**3. Why check the role and term again after collecting a majority?**

A might receive a valid heartbeat while the result waits for the SQLite
worker. The heartbeat makes A a follower, even if its term stays the same.
The worker checks the role, term and saved candidate before setting the
leader identity. Restart also returns the voter to follower status while
preserving the vote.

**Walkthrough** — Compare the [majority cases](../../../tests/consensus/test_promotion.py)
with the [three-voter test](../../../tests/consensus/test_vote_requests.py).
The latter uses real vote handlers and independent SQLite files in one process.
It checks local promotion. Live network timing and failover still need measurement.

### Task 10 · Leader heartbeats and split-vote recovery

**1. Why does a leader send an empty AppendEntries instead of another vote request?**

An empty AppendEntries is a heartbeat. It says "I am still the leader of this
term" without changing any log. A follower that accepts it resets its election
deadline, so it does not start an election. A new RequestVote would begin a
new term and could replace a healthy leader. It also does not prove that the
sender leads: the receiver decides whether to grant a vote.

**2. What is a split vote, and why wait for a new timeout before retrying?**

Suppose three candidates start together and each votes for itself. Nobody has
two votes, so that term elects no leader. Votes in a term cannot be changed,
so retrying in the same term cannot help. Each candidate waits for its own
randomized timeout. The first to expire starts the next term, where peers may
have moved on. Fresh random deadlines make a repeated tie unlikely and avoid a
tight retry loop that would burn terms and messages.

**3. Why throw away acknowledgements if a heartbeat from another leader arrives mid-round?**

The acknowledgements belong to a role and term that no longer exist. A
same-term heartbeat from another leader makes the receiver a follower; a
higher term does too. Counting the old replies afterwards could let a stale
leader believe it still has a majority. A read served from that belief could
return old data. The final check runs on the serialized SQLite worker, so a
delayed reply cannot restore the old round.

**Walkthrough** — In [heartbeats.py](../../../src/distributedfs/consensus/heartbeats.py),
`send` first asks the worker to build a request. `_prepare` returns None unless
the tracker is still leader of its term. It then sends one empty AppendEntries
per peer in parallel with the RPC timeout. Every reply is observed on the
worker, so a higher term is persisted and ends leadership immediately. Only a
same-term `success=true` reply is acknowledged. The last worker check is
`is_leader`, which re-reads the role, leader identity and term. In
[terms.py](../../../src/distributedfs/consensus/terms.py), `retry_campaign`
re-arms the election timer only if the failed request is still the current
campaign.

**Real-world example** — etcd, Consul and TiKV leaders send heartbeats to keep
followers from campaigning. A split vote looks like two groups that each start
an election at the same moment; randomized timeouts break the tie.

**What the tests do and do not prove** — [Heartbeat tests](../../../tests/consensus/test_heartbeats.py)
use real SQLite and scripted transport replies for refusals, timeouts, higher
terms, rival heartbeats, cancellation and a write failure. [Split-vote tests](../../../tests/consensus/test_split_vote.py)
use a controlled clock and scripted draws. They do not prove real HTTP timing,
periodic scheduling, log repair or Docker behaviour. No live election ran.

**Connection to other members** — M3 supplies `Transport.post`, envelopes and
the trace ID, and its runtime will call `send` every `heartbeat_ms` and cancel
it on shutdown. The same round can later serve M2's fresh read barrier. M1's
clock is not involved: election deadlines use local monotonic time. M4 is not
involved until a committed command is applied.

### Task 11a · Durable Raft log

**1. Why must log indexes stay contiguous and terms never decrease?**

Raft identifies an entry by its index and term. The AppendEntries check asks
whether the entry at `prev_index` has `prev_term`. A gap would make "the entry
at index 7" ambiguous and break the success rule `match_index = prev_index +
entry count`. Terms also record history: a leader only appends entries of its
own term, so a later index can never have an older term. If terms decreased, the
election freshness rule and commitment rule could reason about the wrong entry.

**2. Why may a follower truncate only an uncommitted suffix?**

A committed entry has been stored by a majority and may already have been
returned to a client. Deleting it could lose an acknowledged decision. Worse,
another command could later take that index, so two different commands would
claim the same log position. Uncommitted entries can conflict with a new
leader's log and Raft repairs them. The commit index is the exact boundary:
entries at or below it are immutable; entries above it may be replaced.

**3. Why persist the commit index and never move it backwards?**

Entries become durable before the cluster knows they are committed. The commit
index says how far the state machine may apply. After a restart, replay must stop
at the same point. A lost commit index could reapply entries or apply entries
that were never committed. A decreasing value could let a later truncation delete
committed entries. Keeping it in the same SQLite file gives one consistent
recovery picture for the entries and the commit point.

**Walkthrough** — In [log.py](../../../src/distributedfs/consensus/log.py),
`initialize` creates the entry and metadata tables in one transaction.
`append` reserves the writer, validates the whole batch against the tail, then
inserts it, so a bad batch leaves nothing behind. `truncate_from` checks the
commit index under the same writer lock before deleting. `commit` reads the
current value and advances it only within the stored log. `_decode` turns a
corrupt row into an explicit database error instead of an empty log.

**Real-world example** — Suppose `POST /files` for `a.txt` was committed at index
7 and the client saw `created`. If a restart truncated index 7, a different
upload could take its place and the first client's result would disappear. Raft
keeps index 7 and its command forever.

**What the tests do and do not prove** — [Log tests](../../../tests/consensus/test_log.py)
use real temporary SQLite files and cover gaps, duplicates, atomic rejection,
term regression, committed truncation, commit bounds, restart, independent
files and corrupt rows. They do not prove behaviour under concurrent processes,
power loss or a live AppendEntries exchange.

**Connection to other members** — M3 supplies the persistent data directory and
the worker thread. Entries carry M4's `CreateFileCommand`. The metadata state
machine will apply only entries at or below this commit index. M1's clock is not
involved in log safety.

### Task 11b · AppendEntries receiver

**1. Why reply `success=false` with `match_index=0` instead of the follower's last index?**

A failure means no prefix was verified for this request. Reporting an index
could make the leader treat unverified entries as matching. The contract uses
zero on failure, so the leader must backtrack conservatively. A stale-term
refusal must also not leak a matching hint. Faster backtracking hints can be
added later only by changing the contract.

**2. Why refuse a conflict at or below the commit index instead of repairing it?**

Committed entries are immutable and may already be applied or returned to a
client. A correct leader always contains them, so a conflict there means
corruption or a broken leader. Deleting it would lose an acknowledged decision
and let another command take the index. The handler fails closed and reports an
error rather than guessing.

**3. Why is a duplicate AppendEntries safe?**

The handler compares stored entries by index and term. Identical entries are
skipped, `append` only inserts indexes beyond the tail, and commit only moves
forward. The reply recomputes the same `match_index`. Raft explicitly allows
duplicate and delayed messages, so every visible effect must be idempotent.

**Walkthrough** — In [append_entries.py](../../../src/distributedfs/consensus/append_entries.py),
`_decide` runs in a fixed order: observe the term, check the prefix, validate the
batch, repair a conflict, append the missing tail, bound commit, reply. Observing
first is important because a leader with an older term still deserves the newer
term in the refusal. The prefix check uses `term_at(prev_index)`, with zero for
the empty prefix. Commit uses `min(leader_commit, prev_index + entry count)` so a
follower never applies entries this request did not verify.

**Real-world example** — A leader crashes after replicating entry 7 to one
follower. A new leader without entry 7 overwrites that uncommitted suffix. If
entry 7 had been committed, the new leader could not lack it, so repair is safe
only above the commit index.

**What the tests do and do not prove** — [AppendEntries tests](../../../tests/consensus/test_append_entries.py)
use real SQLite and cover the empty prefix, append, commit bounds, duplicates,
stale and higher terms, candidate step-down, conflict repair, committed
conflicts, malformed batches and unknown leaders. They do not prove a real
leader-follower exchange, retries or recovery under power loss.

**Connection to other members** — M3 routes
`POST /internal/raft/append-entries` and checks the envelope sender. The leader
side of this exchange is Member 2's next increment. The metadata state machine
will apply the committed prefix. M4 supplies the commands.

### Task 12a · Leader replication state

**1. Why start `next_index` at last+1 and `match_index` at 0?**

The leader hopes a peer is up to date, so the first probe is a heartbeat at the
leader's tail. `match_index=0` says nothing is known to be replicated yet.
Starting at 1 would resend the whole log. `become_leader` must run before the
leader appends new entries; otherwise it could assume those entries already
reached peers. If it was not called, the fallback starts at 1, which is slower
but safe.

**2. Why backtrack one entry at a time instead of trusting a follower's last index?**

The AppendEntries contract returns `match_index=0` on failure. A follower's last
index may include a conflicting uncommitted suffix, so it is not a safe match
hint. Decrementing re-tests the prefix until the follower accepts. It is slower
but safe and bounded by the log length. A faster hint would need a contract
change.

**3. Why clamp a success reply to the request's range?**

A success proves the prefix through `prev_index` matched. A delayed or
malformed reply could claim more than this request covered. Accepting that
would mark unreplicated entries as matching, and a later commit or read could
be unsafe. The lower clamp keeps knowledge already proven by this request, and
the upper clamp is `prev_index + entry count`.

**Walkthrough** — In [replication.py](../../../src/distributedfs/consensus/replication.py),
`become_leader` seeds the maps on the worker. `replicate` locks in the round
term, runs one coroutine per peer, and reports whether leadership survived.
`_build` derives `prev_index`, `prev_term`, entries and `leader_commit` from the
per-peer next index. `_apply` observes the reply first, then either advances or
backs up. A refusal retries in the same round until the known match boundary.

**Real-world example** — A follower that missed 100 entries is repaired by
probing backwards until the logs agree, then copying forward. etcd and Consul
do the same with additional index hints.

**What the tests do and do not prove** — [Replication tests](../../../tests/consensus/test_replication.py)
use real SQLite and scripted replies for tail start, new entries, backtracking,
the match boundary, higher terms, stale replies, unreachable peers, term reset
and the conservative fallback. They do not prove a live leader-follower exchange,
periodic scheduling or commitment.

**Connection to other members** — M3 supplies the transport and the runtime
loop. The receiving side is Task 11b's handler. Commitment and the metadata
state machine build on these match indexes.

### Task 12b · Majority-based commitment

**1. Why can't a leader commit an old-term entry just because a majority has it?**

Suppose entry 5 from term 2 is on three of five voters, but the new leader in
term 4 does not have it. It can still win because its last term is higher, even
with a shorter log. A majority storing an old entry therefore does not prove a
future leader will have it. Raft's rule is that a leader commits only when an
entry **from its own term** reaches a majority. That proves the majority also
holds the whole prefix, and any future leader must contain the current-term
entry, so the prefix is safe. Followers then learn the commit index from
`leader_commit`.

**2. Why append a no-op on election?**

If the new leader's tail is from an older term, it cannot commit that tail
directly (question 1). A no-op entry in the leader's own term gives it something
that can reach a majority and commit the entire prefix, including all earlier
entries. It also establishes the current-term entry that a safe read needs. If
the tail already belongs to the current term, no no-op is needed.

**3. Why count the leader itself and only distinct voters?**

The leader's own log is durable locally, so it counts as one match at its last
index. A majority is of the full configured membership, never of replies.
Counting duplicates or only reachable peers could let a minority claim a
quorum. With three voters, self plus one peer is two; with five, self plus two
is three.

**Walkthrough** — `_ensure_current_term_entry` appends a no-op only when the tail
term differs. `_advance_commit` collects the two peer matches and the leader's
tail, sorts them high to low, takes the majority-th value, and commits only if
that entry's term is the current term. `RaftLog.commit` then refuses to move
backwards. The next AppendEntries advertises the new `leader_commit`.

**Real-world example** — Raft's Figure 8: an entry from term 2 reaches a
majority, a term-3 leader without it wins anyway, and overwrites it. Committing
it early would have lost an acknowledged command. The current-term gate prevents
that mistake.

**What the tests do and do not prove** — [Replication tests](../../../tests/consensus/test_replication.py)
use real SQLite and scripted replies. They prove the current-term gate, self
counting, a three-voter majority, commit advertisement, term reset and
backtracking. They do not prove a live five-voter election, application of
committed entries or power-loss recovery.

**Connection to other members** — M3 runs the loop and carries the requests.
The metadata state machine applies committed entries next. M4's commands are the
payload, and the read barrier will reuse the commit index.

### Task 13a · Metadata state machine

**1. Why decide by log order instead of timestamps or arrival time?**

Raft gives one agreed total order. Two concurrent creates for the same name may
arrive at the leader in any order, but every replica applies the committed log
in the same index order. Wall clocks can tie or be skewed, and Lamport stamps
show causality but grant no authority to commit. Applying by index makes every
replica choose the same winner.

**2. Why keep a result ledger keyed by request ID?**

A client may retry after a timeout because it does not know the outcome, and
duplicate log entries may exist. Without a ledger, a retry could get a different
answer or a duplicate entry could create a second record. The ledger stores the
first outcome: identical input returns it, including a conflict, and different
input with the same ID returns `id_reused`. That makes application idempotent.

**3. Why update the applied index in the same transaction as the file and ledger?**

Crash atomicity. If the file were written but the index not, replay would apply
the entry twice. If the index advanced but the file was not written, the command
would be considered applied but be missing. One SQLite transaction is all or
nothing, so a restart knows exactly what was applied.

**Walkthrough** — In [state_machine.py](../../../src/distributedfs/metadata/state_machine.py),
`apply` reserves the writer, checks for the next index, decides the outcome,
writes the catalog and ledger rows, and advances the index before committing.
`_saved_result` checks the request ID first, then compares filename, size and
digest. Replicas are ignored because a retry may have staged on different
stores, but a created file keeps its original replica list. `snapshot` sorts by
filename.

**Real-world example** — Two clients upload `a.txt` at the same moment. The first
committed entry creates it; the second gets `name_conflict` (HTTP 409). If the
first client times out and retries with a different store set, it still gets its
original `created` result.

**What the tests do and do not prove** — [State machine tests](../../../tests/metadata/test_state_machine.py)
use real SQLite and cover no-ops, first-name-wins, identical-content conflicts,
retries, changed replicas, `id_reused`, sorted catalogs, out-of-order rejection,
restart and missing state. They do not prove a live Raft pipeline, a crash in
the middle of a transaction or multi-process access.

**Connection to other members** — M4 calls `consensus.submit` and maps the
result to HTTP. Consensus delivers only committed entries in order. M3's runtime
will drive replay. M1 returns the catalog through `GET /files` after a read
barrier.

### Task 13b · Restart replay

**1. Why replay only up to the commit index?**

An entry above the commit index is stored but not yet known to be on a majority.
A future leader may legitimately overwrite it. Applying it could expose a file
that later disappears, breaking an acknowledged result. The commit index is the
durable proof that a majority holds the prefix, so replay stops there.

**2. Why resume from the applied index instead of replaying everything?**

Each apply commits the file effect, ledger row and applied index in one
transaction (Task 13a). After a crash, the applied index says exactly what took
effect. Replaying from the beginning would fail the next-index check and could
otherwise duplicate effects. Resuming gives the same visible result with no
entry applied twice.

**3. Why fail closed if applied is ahead of committed or an entry is missing?**

That state cannot arise from correct Raft operation: entries were applied only
after commitment. It means the wrong volume, corruption or a bug. Serving the
catalog anyway could expose uncommitted or missing data. Raising stops the
runtime from answering reads until recovery can rejoin and verify the node.

**Walkthrough** — [replay.py](../../../src/distributedfs/consensus/replay.py)
loops: read both durable indexes, raise if applied has passed committed, stop
when equal, fetch the next log entry, apply it, count it. The state machine
itself rejects any index other than the next one, so the driver cannot skip or
repeat. The returned count is diagnostic for the runtime and tests.

**Real-world example** — A leader commits a create for `a.txt` at index 7 and
crashes before applying it. On restart, replay applies index 7 once; the
uncommitted index 8 is ignored and may later be overwritten by a new leader.

**What the tests do and do not prove** — [Replay tests](../../../tests/consensus/test_replay.py)
use two real temporary SQLite databases and cover empty logs, ordering, the
uncommitted tail, idempotent second replay, restart resume, ledger survival
for retries, and both fail-closed cases. They do not simulate process death
mid-replay or a live runtime driving commit progress.

**Connection to other members** — M3's runtime calls replay at startup and after
each commit advance, before serving reads or writes. The read barrier (next
task) waits until applied reaches the captured commit index. M4's uploads become
visible only through this path.

### Task 14 · Fresh leader reads

**1. Why must a leader commit a current-term entry before serving reads?**

Winning an election proves a majority voted, but the new leader's commit index
may still point at an entry from an older term. Another candidate could have won
a later election without that read's data being established beyond doubt. Once
an entry from the leader's own term is committed, that commitment required a
majority match in this term, which proves the leader is established and its
prefix is the committed history. Reads before that point are refused.

**2. Why confirm leadership with a fresh round for every read?**

A leader can be partitioned after election and never learn it was replaced.
Cached heartbeat success would let it serve stale data. A new round started
after the read begins asks a majority, in this term, right now. That majority
overlaps any majority that elected a newer leader, so both cannot confirm at
once. The round's replies are bound to this term and this call; earlier rounds
never count.

**3. Why apply through commit before returning the catalog?**

The catalog comes from the state machine, which may lag the log's commit index
after a restart or a new commit. Returning it early could miss a committed file
or show a name whose creation is not yet durable in the applied view. Replay in
`_finish` brings applied up to commit on the same worker, then snapshots, so
the answer is one consistent point.

**Walkthrough** — In [reads.py](../../../src/distributedfs/consensus/reads.py),
`_begin` runs on the SQLite worker: leadership check, then `term_at(commit) ==
term` gate. `HeartbeatSender.send` runs the AppendEntries round and discards
its replies if leadership was lost. The reader rechecks leadership, counts the
leader once plus distinct acknowledgement peers against `n//2 + 1`, and only
then replays and snapshots in `_finish`, which rechecks leadership again. Codes
follow the contract: `not_leader` with a hint, or `no_quorum`.

**Real-world example** — An old leader is cut off from the majority but keeps
serving local reads. A client lists files and misses a file created by the new
majority leader. The fresh round fails for the isolated leader, so it returns
`no_quorum` instead of stale data.

**What the tests do and do not prove** — [Read tests](../../../tests/consensus/test_reads.py)
use real SQLite and scripted transport replies for the gate, follower refusal,
isolated and refusing quorums, leader-plus-one majority, a five-voter threshold,
rival and higher-term step-down mid-round, and a second read over a new commit.
They do not prove live HTTP, real partitions or the runtime's total timeout.

**Connection to other members** — M4 calls `consensus.read()` for list and
download and maps errors to HTTP 503. M3 supplies the trace ID, transport and
client bounds. M1's CLI receives the catalog. The submit path (next) uses the
same worker capture-and-recheck pattern.

### Task 15 · Leader submit path

**1. Why resolve a submit only after committed application?**

Appending locally proves nothing about durability on other voters, and
replicating proves storage but not yet the agreed outcome. The state machine
assigns the winner during application: the same name gets different results
depending on log order. Returning the ledger result after replay guarantees
the client sees exactly the outcome every replica will compute. Resolving
earlier could acknowledge a command a future leader overwrites.

**2. Why does a timed-out submit retry safely with a duplicate entry?**

The entry is durable in the leader's log even when the reply is lost. A retry
appends a second entry with the same request ID, and application of that entry
finds the ledger record from the first. `result_for` then returns the original
result, including its original file index. The duplicate advances the log but
creates no second visible effect.

**3. Why serialize submissions and make leadership start idempotent?**

Concurrent appends could interleave indexes and replication rounds. One lock
gives each submit a single append-replicate-apply sequence with distinct
indexes. Starting leadership appends the current-term no-op and seeds peer
indexes; repeating that in the same term would reset known matches and could
duplicate the no-op. Idempotence per term keeps progress while remaining safe
if the runtime and submitter both start the leadership.

**Walkthrough** — In [submissions.py](../../../src/distributedfs/consensus/submissions.py),
`submit` holds the lock, calls `become_leader`, appends on the worker, runs one
replication round, then `_finish` rechecks leadership, requires commit at or
past the entry, replays, and reads `result_for(command)`. Errors map to the
contract: `not_leader` with hint, `no_quorum` when the entry is durable but not
committed, `unavailable` if a committed command somehow has no ledger record.

**Real-world example** — A client uploads `report.pdf`, the leader commits it,
but the reply is lost in a partition. The client retries the same upload ID.
The duplicate entry applies to the existing ledger record and returns the
original `created` result with the first index, so no second file appears.

**What the tests do and do not prove** — [Submission tests](../../../tests/consensus/test_submission.py)
use real SQLite, a real replicator and scripted transport replies. They cover
creation with its no-op, explicit leadership start, follower refusal, missing
quorum leaving nothing applied, retry returning the original index, name
conflict, reused ID, rival and higher-term aborts, and concurrent submits. They
do not prove M4's receipt check, a live cluster, or the runtime timeout path.

**Connection to other members** — M4 verifies two storage receipts, then calls
`consensus.submit`, mapping `created` to 200 and `name_conflict`/`id_reused` to
409. M3 supplies transport, trace IDs and the client bound. M1 sees only the
final `ApplyResult` through the CLI.

### Task 16 · Service factory, run loop and progress

**1. Why does every store live on one worker thread?**

SQLite connections are bound to their creating thread, and Raft state updates
(term, log, commit, application) must be atomic relative to each other. One
serialized worker removes interleavings: a vote decision, an append and a
commit advance can never race. Async components queue bounded work on that
worker instead of locking around every statement.

**2. Why does the synchronous factory build stores on the worker thread?**

`build` must return ready protocols without network I/O, but the objects have
to be created where they will be used. The factory submits construction to the
worker and waits for that local initialization only: create tables, replay
committed entries, take the first progress snapshot. After that, `run()` is
the only driver and M3 can register handlers immediately.

**3. Why is `progress()` a cached snapshot instead of a fresh database read?**

The contract's progress function is synchronous and M3 calls it from status
handling. Reading SQLite would block the event loop and could deadlock if ever
called from the worker itself. Instead, every async operation and run-loop
cycle refreshes the cache after durable changes, and `progress()` returns it
instantly. Authoritative reads still go through the fresh-majority barrier.

**Walkthrough** — In [service.py](../../../src/distributedfs/consensus/service.py),
`build` returns the service twice (RaftRPC and Consensus views), `run`, and
`progress`. `_cycle` polls elections on the worker, runs a started election,
starts leadership and replicates when leader, then replays and refreshes.
`run` catches `OperationError` per cycle, sleeps one heartbeat interval, and
shuts the worker down in `finally` on cancellation. Submit and read draw their
trace ID from M3's `current_trace` when available, else a fresh UUID.

**Real-world example** — M3's runtime builds three services, starts each `run()`
as a task, and registers routes. `GET /status` calls `progress()` and shows the
leader, term, commit and applied indexes without touching the database.

**What the tests do and do not prove** — [Service tests](../../../tests/consensus/test_service.py)
use a scripted transport that grants votes and acknowledges appends. They prove
the factory shape, unknown-node rejection, election to a committed leader under
a fast config, submit and read through the returned protocols, startup replay,
RPC-driven progress, and clean cancellation. They do not prove a multi-node
cluster, M3's HTTP registration or Docker behaviour.

**Connection to other members** — M3 calls `build`, owns the run task's
lifecycle, registers `vote`/`append`/`submit`/`read` routes, and reads
`progress()` for `/status`. M4's `Files` gets the `Consensus` view. Until M3's
trace helper exists, the service falls back to fresh UUIDs per operation.

### Task 17 · Integrated three-voter E1/E2

**1. Why is an in-process transport enough evidence here, and what does it not prove?**

Every service, handler, store and election/replication path is the real code;
only the network hop is replaced by direct delivery with partition control.
That proves the components compose. It does not prove M3's envelope sender
checks, HTTP serialization, Docker networking or scripted faults, so this is
integrated evidence, not the final evaluated E1/E2 trial.

**2. Why does the isolated old leader answer `no_quorum` instead of its last catalog?**

Its local catalog is stale but internally consistent. The read barrier refuses
to trust leadership without a fresh majority round in its term, and the
partition makes that round fail. Returning the cached catalog would break
linearizability when the majority side has moved on. After healing it learns
the higher term, steps down and answers `not_leader` with the new hint.

**3. Why does the acknowledged file survive the leader's crash?**

Commit required a majority to store the entry before the client was answered.
Any future leader must be elected by a majority, and that majority intersects
the commit majority in a voter holding the entry — plus freshness rules stop a
stale candidate winning. The restarted node then receives the missing prefix
from the new leader and applies to the same commit index.

**Walkthrough** — The [cluster harness](../../../tests/integration/consensus/test_cluster.py)
builds three services from `build`, routes `request-vote` and `append-entries`
posts to the target service, and blocks directed pairs for partitions. Scenario
one settles a leader, submits `a.txt`, crashes and partitions it, elects a
replacement in a higher term, reads `a.txt`, submits `b.txt`, then rebuilds the
crashed node on its old data directory and waits for matching applied indexes.
Scenario two partitions a live leader away and shows its read failing with
`no_quorum`, then `not_leader` once healed. Client submits retry the same
request ID through the highest-term leader, as the contract intends. The
diagnostic phase also found that 50 ms election timeouts churn under cycle
latency; the harness uses heartbeat 25 ms and elections of 200–300 ms.

**Real-world example** — Start three etcd-like members, write a key, kill the
leader, and a new leader serves the key; the restarted member catches up. Cut
the old leader off and its reads must fail rather than serve the old value.

**What the tests do and do not prove** — The two scenarios ran repeatedly
(three consecutive passes) in about two seconds each. They prove election
uniqueness at settlement, durable acknowledgement survival, catch-up after
restart, and stale-leader read refusal across real services. They do not prove
five-voter behaviour, Docker partitions, power loss or M3 HTTP integration.

**Connection to other members** — M3 replaces `LocalTransport` with its HTTP
transport, envelope checks and fault injection for the evaluated E1/E2 trials.
M4's files ride on these commits. M1's measurements use the same scenarios under
Docker scripts in the final evaluation.

### Task 18 · Five-voter demonstration check

**1. Why can three of five voters commit when two are unavailable?**

A majority of five is three. Any two groups of three overlap in at least one
voter, and that voter supports only one candidate and stores only one history
per index. So a commit quorum and a later election quorum always share a voter
that carries the committed entry. Losing two of five is the maximum the
threshold tolerates; losing three would leave no majority anywhere.

**2. Why must all three remaining voters agree to elect the replacement?**

The denominator is the fixed membership, never the reachable set. The
candidate still needs three votes including its own, so with only three nodes
reachable both others must grant. If they split, nobody wins that term and the
randomized retry elects someone in a later term. Shrinking the denominator to
reachable peers would let two isolated groups both claim leadership.

**3. Why does the restarted voter catch up instead of needing its old state wiped?**

Its data directory still holds the durable election state, log and applied
index from before the crash. The new leader probes with `next_index` until the
prefix matches, then copies the missing entries. The restarted machine resumes
from its applied index, so nothing is applied twice and nothing committed is
lost.

**Walkthrough** — The [five-voter scenario](../../../tests/integration/consensus/test_cluster.py)
settles one leader among five and waits for every voter to apply the first
create. It then partitions the leader away, stops one follower, and watches
the remaining three elect a higher-term leader and commit a second create
through the normal submit retry. The isolated leader's own read returns
`no_quorum`. Healing plus restarting the crashed node brings it to the
leader's applied index, and the old leader steps down to follower.

**Real-world example** — A five-member etcd or Consul cluster keeps serving
writes with two members down and stops being available when a third fails.
That availability/safety trade-off is why the demonstration profile uses five
voters rather than three.

**What the tests do and do not prove** — Three consecutive runs of the cluster
file passed, and the full Member 2 plus contract suite reaches 225 tests. They
prove five-voter election, commit and recovery through real services in one
process. They do not prove the Docker five-container deployment, M3's HTTP
transport or fault scripts, or behaviour under power loss.

**Connection to other members** — M3 runs the demonstration profile in Docker
and owns the evaluated E1 trial. M4's storage receipts and M1's measurements
sit on top of these commits. The same factory serves both profiles unchanged.

## Student rehearsal record

| Topic | My own explanation | Point to revisit | Feedback |
|---|---|---|---|
| Task 1 · Voting and retries | Pending | | |
| Task 2 · Persistence and recovery | Pending | | |
| Task 3 · Higher terms and stepping down | Pending | | |
| Task 4 · Candidate log freshness | Pending | | |
| Task 5 · Receiving RequestVote | Pending | | |
| Task 6 · Starting an election | Pending | | |
| Task 7 · Election deadlines | Pending | | |
| Task 8 · Outgoing vote requests | Pending | | |
| Task 9 · Majority and promotion | Pending | | |
| Task 10 · Heartbeats and split-vote retry | Pending | | |
| Task 11a · Durable Raft log | Pending | | |
| Task 11b · AppendEntries receiver | Pending | | |
| Task 12a · Leader replication state | Pending | | |
| Task 12b · Majority commitment | Pending | | |
| Task 13a · Metadata state machine | Pending | | |
| Task 13b · Restart replay | Pending | | |
| Task 14 · Fresh leader reads | Pending | | |
| Task 15 · Leader submit path | Pending | | |
| Task 16 · Service factory and run loop | Pending | | |
| Task 17 · Integrated E1/E2 cluster | Pending | | |
| Task 18 · Five-voter majority check | Pending | | |

## Viva practice queue (deferred)

Answer each question aloud in your own words before reading the study notes above.

**Task 10**

1. Why does a leader send an empty AppendEntries instead of another vote request?
2. What is a split vote, and why wait for a new randomized timeout before retrying?
3. Why throw away acknowledgements if a heartbeat from another leader arrives mid-round?

**Task 11a**

1. Why must Raft log indexes stay contiguous and terms never decrease?
2. Why may a follower truncate only the uncommitted suffix?
3. Why is the commit index persisted and kept monotonic?

**Task 11b**

1. Why reply `success=false` with `match_index=0` instead of the follower's last index?
2. Why refuse a conflict at or below the commit index instead of repairing it?
3. Why is a duplicate AppendEntries safe?

**Task 12a**

1. Why start `next_index` at last+1 and `match_index` at 0?
2. Why backtrack one entry at a time instead of trusting a follower's last index?
3. Why clamp a success reply to the request's range?

**Task 12b**

1. Why can't a leader commit an old-term entry just because a majority has it?
2. Why append a no-op on election?
3. Why count the leader itself and only distinct voters?

**Task 13a**

1. Why decide by log order instead of timestamps or arrival time?
2. Why keep a result ledger keyed by request ID?
3. Why update the applied index in the same transaction as the file and ledger?

**Task 13b**

1. Why replay only up to the commit index?
2. Why resume from the applied index instead of replaying everything?
3. Why fail closed if applied is ahead of committed or an entry is missing?

**Task 14**

1. Why must a leader commit a current-term entry before serving reads?
2. Why confirm leadership with a fresh round for every read?
3. Why apply through commit before returning the catalog?

**Task 15**

1. Why resolve a submit only after committed application?
2. Why does a timed-out submit retry safely with a duplicate entry?
3. Why serialize submissions and make leadership start idempotent?

**Task 16**

1. Why does every store live on one worker thread?
2. Why does the synchronous factory build stores on the worker thread?
3. Why is `progress()` a cached snapshot instead of a fresh database read?

**Task 17**

1. Why is an in-process transport enough evidence here, and what does it not prove?
2. Why does the isolated old leader answer `no_quorum` instead of its last catalog?
3. Why does the acknowledged file survive the leader's crash?

**Task 18**

1. Why can three of five voters commit when two are unavailable?
2. Why must all three remaining voters agree to elect the replacement?
3. Why does the restarted voter catch up instead of needing its old state wiped?

No student answers have been recorded. Practice stays deferred until the student asks for it.

## Task 11a reference answers (agent-prepared, not student answers)

These are study references. They are not the student's own answers, and no
understanding is claimed.

1. **Contiguous indexes and non-decreasing terms.** Raft addresses entries by
   index and checks a prefix with `(prev_index, prev_term)`. A gap makes an
   entry's position ambiguous and breaks `match_index = prev_index + count`.
   A leader only appends entries of its own term, so a later index cannot have
   an older term. Elections and commitment compare last terms; a decreasing
   term would break that reasoning.
2. **Only the uncommitted suffix may be truncated.** A committed entry may
   already be visible to a client. Deleting it loses an acknowledged decision
   and lets a different command take the same index. Uncommitted entries may
   conflict with a new leader and are repaired. The commit index is the exact
   boundary, and a new leader is guaranteed to hold every committed entry.
3. **Persist and monotonically advance the commit index.** Entries can be
   durable before they are committed. The commit index bounds replay after a
   restart, so losing it could reapply entries or apply uncommitted ones. A
   decrease could allow committed entries to be truncated. Storing it with the
   entries gives one consistent recovery point.
