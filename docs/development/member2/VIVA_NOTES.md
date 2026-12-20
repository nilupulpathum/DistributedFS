# Member 2 · Viva practice

**Starting questions** — Why must votes be durable? Why is a majority of an old-term entry alone insufficient? How does a stale leader fail a read? Avoid counting replies instead of distinct voters.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal. No completed answers or measurements yet.

## Agent-prepared study notes

Understanding confirmed for Tasks 1 and 2. The student deferred viva practice.
Try answering each question aloud before reading the notes.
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

## Student rehearsal record

| Topic | My own explanation | Point to revisit | Feedback |
|---|---|---|---|
| Task 1 · Voting and retries | Pending | | |
| Task 2 · Persistence and recovery | Pending | | |
