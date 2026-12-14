# Decision log

All entries describe targets. Team approval covers Docker, split clusters, numbered branches, shared interfaces and the original scope as amended. Detailed file names, port numbers, test layout, conservative timeouts and the historical receipt representation are engineering defaults. Revisit timing only with measurements.

| Context | Chosen approach | Alternative and trade-off |
|---|---|---|
| Team mandated Docker after delegating deployment | Compose with separate volumes and one Python image | Host processes simplify debugging. Containers make crash boundaries and shared setup explicit at the cost of Docker installation. |
| Team requested separate clusters | Five metadata voters and three storage peers, development three plus three | Unified nodes require fewer messages. Separation makes independent faults visible but introduces hidden staged objects and two thresholds. |
| Python 3.12, short schedule | FastAPI, HTTPX, Uvicorn, Pydantic v2, asyncio | Flask with threads adds synchronization, gRPC adds code generation. JSON costs bandwidth but permits direct inspection. |
| Durable state on ordinary laptops | Per-voter SQLite, per-store filesystem, private volumes | Database servers add setup. Files alone complicate transactional vote, log and ledger updates. Volumes share a physical host. |
| Show ordering across peers | Lamport plus physical baseline and monotonic deadlines | Vector clocks identify concurrency at greater complexity. Wall synchronization alone does not give causal evidence. |
| Agreement survives replacement | Fixed Raft-style majority log, fresh barrier reads | Simple leader voting lacks log safety. External frameworks reduce student ownership. No progress without quorum. |
| Separate commit and storage | Stage immutable bytes on all three, require two matching durable receipts, commit metadata only | Requiring three blocks writes during one outage. One risks immediate loss. Partial staging leaves hidden objects. |
| Conflict experiment | First committed create wins, UUID retries, 64 KiB whole files | Unique names per upload avoid conflicts. Overwrite and chunking add recovery states. Immutable data limits features. |
| Evaluation within three weeks | argparse CLI, JSON lines, pytest, pytest-asyncio and PyYAML for configuration tests | GUI and monitoring platforms add dependencies without improving required evidence. Real containers still need separate testing. |
| Independent roles and authorship | member1–member4, standardized small loops, human push and continuation decisions | Large generated changes obscure student contributions. More frequent reviews cost time. |

## Approved development update

Member branches start from dev and integrate into dev by reviewed PR. Reserve main for stable promotions and freeze docs/planning. This introduces a second review gate while protecting rehearsal revisions. Split integration tests by mechanism, keep Docker fixtures with M3 and require explicit plan, push and continuation decisions. Progress and viva records support session recovery and individual assessment. Ruff and automated ownership checks catch common mistakes. Reviewers still verify authorship and academic understanding. @nilupulpathum is the interim GitHub reviewer until all four handles are supplied.

Assume trusted local HTTP, crash/restart, eventual communication, small workloads and persistent volumes. Timing and consistency claims remain hypotheses until tested. Log any approved change here with the rationale, owner and impacted contracts.
