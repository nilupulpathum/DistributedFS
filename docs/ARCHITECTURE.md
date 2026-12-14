# Architecture and failure model

[Contracts](INTERFACES.md) · [Alternatives](DECISIONS.md) · [Acceptance targets](REQUIREMENTS.md)

## Two clusters, one client workflow

```mermaid
flowchart LR
  C[Concurrent CLI clients] -->|discover and retry| L
  subgraph Metadata
    L[Current leader] <-->|Raft over HTTP| V[Four other voters]
    L --> D[(Private SQLite)]
  end
  subgraph Storage
    S1[storage-1]
    S2[storage-2]
    S3[storage-3]
  end
  L -->|put or fetch| S1
  L -->|put or fetch| S2
  L -->|put or fetch| S3
```

All voters can contact each other and all stores. Leadership changes. Storage nodes never vote. Each voter has its own SQLite file in /data. Each store has its own /data volume. No shared database or shared file mount. Demonstration uses five voters and three stores. Development uses three voters and three stores in **a different Compose project**. Never change the membership of existing volumes.

M3 builds a FastAPI app selected by DFS_NODE, one Uvicorn worker per container. M1 supplies event recording and CLI, M2 consensus and catalog, M4 file orchestration and storage. Inject implementations through common protocols. M3 wraps HTTPX calls with deadlines, tracing and fault rules. Only metadata nodes register public file and Raft routes. A store exposes internal data, status, health and fault controls.

Use one asyncio event loop per process. Serialize term/log transitions and ordered state application. Keep SQLite transactions local and short. Offload blocking disk operations without sharing unsafe SQLite connections across threads. Use per-object exclusion for writes. Release state locks before awaiting network I/O, then recheck term, request identity and leadership. Bound concurrent tasks and cancel background jobs on shutdown.

## Create and retry

```mermaid
sequenceDiagram
  participant C as CLI
  participant L as Leader
  participant S as Storage peers
  participant V as Voters
  C->>L: Upload with stable request ID
  L->>S: Stage immutable blob on each peer
  S-->>L: Durable receipts bound to ID, size and digest
  alt Fewer than two verified peers
    L-->>C: Unavailable
  else Storage threshold met
    L->>V: Replicate metadata command
    V-->>L: Durable matching prefix
    L->>L: Commit by quorum and apply in log order
    L-->>C: Original result, creation or conflict
    L->>V: Advertise commit progress
  end
```

Validate before staging. Prefer a known leader. Bytes use an immutable key derived from UUID and digest, independent of client filenames. Store using an atomic durable local write, verify before acknowledgement and bind receipts to configured respondents. Attempt all three with bounded parallel requests. Persist sorted successful IDs as historical evidence. A receipt proves staging only.

M2 orders metadata commands. Atomically apply each committed entry with last-applied index and a durable result ledger keyed by UUID. Compare filename, size and digest, ignoring changed acknowledgement sets on retries. Same input returns its first result including a conflict. Different input with the same ID returns id_reused without replacing the record. Otherwise first committed create wins the name. Never use wall time or Lamport stamps to pick the winner. Duplicate log entries may exist. Visible effects must be idempotent.

A crash after staging can leave invisible objects. A timeout after consensus can hide a successful outcome. Retry unchanged, allowing fresh staging before resubmission. With insufficient stores a retry may remain unavailable until recovery. Retain orphans in this bounded exercise. No distributed delete or hidden cleanup.

## Consensus and reads

M2 owns fixed voter elections and recovery. Durable term and vote before responding, fresh candidate logs, one vote per term, randomized monotonic timeouts, step down on higher terms. Match previous index and term, reject stale requests, repair only uncommitted conflicting suffixes and persist before success. Count distinct configured voters including durable self. Advance leader commit by majority matching a current-term entry. Earlier entries become committed through that prefix. Followers bound commitment by the verified prefix. Persist commit progress and replay only committed entries in order. No health signal changes quorum.

On election, establish a committed current-term entry (no-op if necessary). For each read confirm leadership with a **fresh** majority heartbeat round after the request starts, bind responses to this term and round, and wait for application through the captured commit index. Abort on leadership change or timeout. No cached heartbeat lease. Return immutable catalog snapshot. Downloads use its committed key, prefer acknowledged stores, then try remaining stores. Verify size and SHA-256 before returning bytes. No readable copy means an error.

## Detection, recovery and evidence

M3 observes traffic and probes with monotonic timers. ALIVE → SUSPECTED → DOWN describes local suspicion. Renewed contact enters RECOVERING until catch-up. Health is advisory. M2 alone decides elections. M3 starts returning nodes with the same identity and persistent volume. Allow internal synchronization while public service is gated. M2 reconciles logs and applies the committed prefix. A stale voter still follows Raft's voting rules.

M4's leader-side repair scans a quorum-confirmed catalog on rejoin and periodically while leader. Probe all stores including locations absent from original receipts. Copy only verified data to missing or corrupt targets, preserving immutable identity. Verify again. A stale repair can write only the same committed immutable bytes. Do not silently change historical locations. Fail visibly if no valid source exists. M3 tracks lag and reports completion after verification.

M1 instruments every peer send and receive including replies. Preserve logical progress across restart with a durable counter before publishing stamps. Reconstruct by (logical, node ID) for deterministic display. This order respects observed causality, cannot detect concurrency, and grants no authority over commits. Wall skew affects log wall time alone. Durations use a single monotonic observer.

The consistency target concerns public file operations. Status is local and may lag. Safety assumes honest nodes and intact durable storage. Progress needs an eventual stable majority and enough reachable stores. Independent thresholds mean a functioning election alone cannot guarantee file availability.
