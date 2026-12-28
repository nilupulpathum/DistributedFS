# Member 1 · Viva practice

**Starting questions** — Why does a smaller Lamport value fail to prove causation? How do you break ties? Why use a monotonic timer for durations? Avoid subtracting timers from different nodes.

## Loop 1 — skewed message-pair fixtures

**Questions and student answers (2026-12-28)**

1. **Why can receive wall time be earlier than send wall time?** The hosts' wall clocks may have different offsets; a sender clock sufficiently ahead of the receiver can make its later receive observation numerically smaller. Message delivery determines physical causality, not wall timestamp order.
2. **What does a shared message ID establish?** It correlates the send and receive endpoints and supports trace pairing or missing-receive detection. It does not order unrelated events or replace logical clocks and causal edges.
3. **Why not subtract monotonic readings from different nodes?** Monotonic clocks have host-local, unrelated origins. Their cross-host difference is not elapsed network time; duration measurement must use a valid local interval or a protocol with paired observations.

**Feedback:** Correct. The invariant is to correlate endpoints by message ID, preserve send-before-receive through causal/logical ordering, and treat wall times as potentially inverted observations. Monotonic values are suitable for durations only within one host. The tests establish the fixture's expected case, not production clock correctness.

**Understanding confirmation:** Student confirmed understanding before records were updated. No uncertainty remains for this increment.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal. No measured trials are recorded yet.
