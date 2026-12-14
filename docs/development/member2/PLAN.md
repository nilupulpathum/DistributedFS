# Member 2 plan · Consensus and metadata

Branch `member2`. Seeded backlog, no development loops completed. On first use inspect the repository and refine this into your own small feature plan. Preserve [role boundaries](../../OWNERSHIP.md).

**Next increment** — Specify durable term and vote fixtures, including a restart in the same term.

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

Propose a personal plan on START. Wait for approval and NEXT. Apply [phase gates](../../DEVELOPMENT_WORKFLOW.md) to each stage. Divide each stage into single tested changes before starting it.

Integration suite — `tests/integration/consensus/`. Record the real consumer, dev revision and evidence in [progress](PROGRESS.md). Keep student explanations in [viva notes](VIVA_NOTES.md). No approval or completed feature is implied by this seeded backlog.
