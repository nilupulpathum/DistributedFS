# Shared contracts v1

[Models](../src/distributedfs/common/models.py) · [Peer messages](../src/distributedfs/common/messages.py) · [Protocols](../src/distributedfs/common/protocols.py) · [Errors](../src/distributedfs/common/errors.py)

These files define exact field types, argument names and return signatures. The tables specify behaviour. M1 maintains the common files after approval. Implementation owners below supply concrete types. Import from `distributedfs.common` submodules. Do not instantiate Protocol classes. All service behaviour is pending.

## Transport conventions

Deploy nodes named `metadata-1` through `metadata-5` and `storage-1` through `storage-3`. M3 reads DFS_NODE and the NodeConfig JSON at DFS_CONFIG. Check identity belongs to the selected unique fixed lists, heartbeat < election_min < election_max, heartbeat < suspect < down and RPC < client timeout. All config durations are milliseconds. See [demo defaults](../config/demonstration.json). Internal base is `http://{node}:8000`. Host CLI maps metadata to loopback 8001–8005 and storage to 8101–8103. Only use configured IDs.

All bodies are JSON. Validate raw JSON with `model_validate_json` and emit `model_dump_json`. Strict Python construction requires UUID objects and tuples. Wire uses canonical UUID strings, arrays, UTC ISO 8601 timestamps with offset, integer counters and lowercase 64-digit SHA-256. Unknown fields fail. Models validate shape. Owners validate semantic relationships, decoded content, identity, term and timing. Pass raw request bytes through the contract parser so framework JSON coercions cannot break strict fields.

Client supplies `X-Trace-Id` UUID per operation, kept across retries. Generate if absent. Propagate in async task context to nested calls. Each internal request and reply wraps its body in `MessageEnvelope[T]` with sender, trace_id, fresh message_id and logical stamp. Each HTTP exchange pairs its reply. The sending and receiving event of one message share message_id. Reply gets its own ID. Check configured peer, role and sender before dispatch. Internal errors after successful envelope parsing use an enveloped ErrorResponse. Malformed envelopes return bare 400. Public errors are bare ErrorResponse. No raw bytes in logs.

## HTTP surface

Every success is 200 unless otherwise shown. M3 registers routes and maps exceptions. Implementation owners supply handlers. Public file operations require a confirmed leader for reads or committed application for writes.

| Route | Request → response body | Owner → caller | Rule and example |
|---|---|---|---|
| POST /files | Upload → ApplyResult | M4 → M1 | Validate bytes and submit. Only created is success, including replay. |
| GET /files | none → Catalog | M4 → M1 | Fresh barrier. Return names sorted by filename with original replica locations. |
| GET /files/{filename} | path → Blob | M4 → M1 | Example GET /files/a.txt. Missing after barrier yields 404. |
| GET /status | none → ClusterStatus | M3 → M1 | Local view even on followers. Store sets role storage, objects count and null Raft fields. Voters set objects null. |
| POST /internal/raft/request-vote | RequestVoteRequest → RequestVoteResponse | M2 → M2 | Sender must equal candidate. Refusal is granted=false. |
| POST /internal/raft/append-entries | AppendEntriesRequest → AppendEntriesResponse | M2 → M2 | Sender equals leader. Empty entries for heartbeat. Failure returns success=false and match_index=0. |
| POST /internal/health | Probe → Probe | M3 → M3 | Send ping, reply pong. No election side effects. |
| POST /internal/storage/put | Blob → StorageAck | M4 → M4 | Store durably or confirm matching existing bytes. Ack identifies responding store. |
| POST /internal/storage/fetch | FileKey → Blob | M4 → M4 | Verify key and content. Missing or corrupt must be explicit. |
| POST /admin/faults | FaultRule → FaultRule | M3 → scripts | Append validated node-local rule. Demo only. |
| DELETE /admin/faults | none → empty 204 | M3 → scripts | Idempotently clear all local rules. |

Internal routes alone use envelopes. Example public upload of one byte and an internal heartbeat:

```json
{"request_id":"11111111-1111-4111-8111-111111111111","filename":"a.txt","size":1,"sha256":"ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb","content_b64":"YQ=="}
```

```json
{"sender":"metadata-1","trace_id":"11111111-1111-4111-8111-111111111111","message_id":"22222222-2222-4222-8222-222222222222","logical":7,"body":{"term":2,"leader":"metadata-1","prev_index":0,"prev_term":0,"entries":[],"leader_commit":0}}
```

FaultRule example `{"kind":"skew","milliseconds":5000}`. Skew replaces local wall offset, peers empty. Delay requires positive milliseconds and explicit peers. Drop and partition use zero milliseconds and explicit peers. Match outbound peer traffic including replies. Partition scripts install both directions on every cross-group pair. Drop overrides delay. Use maximum matching delay within the RPC budget. Never alter monotonic timers or block admin controls.

## Python implementation boundaries

Arguments in the following example calls are typed as in protocols.py. Async calls use await. All operational failures raise OperationError carrying ErrorResponse. Model validation errors at the boundary map to invalid or too_large. Local synchronous methods require valid inputs and fail closed on persistence errors.

| Owner → consumer | Example call and result | Preconditions and effect |
|---|---|---|
| M1 → M3,M2,M4 | `clock.tick()`, `clock.receive(remote)` → int | Serialize increments. Local/send adds one, receive takes max plus one. Remote positive. Persist before exposure. |
| M1 → all | `events.record(event)` → None | EventRecord contains physical, monotonic and logical values. Append one JSON line. Local message_id null. |
| M3 → M2,M4 | `await transport.post(peer, path, body, StorageAck, trace_id)` → StorageAck | Use correct route and response class. Wrap, stamp, bound wait, validate, unwrap. Never retry state-changing calls implicitly. |
| M2 → M3 | `await rpc.vote(request)` or `await rpc.append(request)` → corresponding response | Persist changes before reply. Index and term zero denote empty prefix. Consecutive entries follow prev_index. On success match_index equals prev_index plus entry count. |
| M2 → M4 | `await consensus.submit(command)` → ApplyResult | Require verified receipts and leadership. Resolve after ordered application. Outcome file present only on created. |
| M2 → M4 | `await consensus.read()` → Catalog | Current-term commitment, fresh quorum confirmation and applied barrier required. |
| M2 → M2 | `machine.apply(entry)` → ApplyResult or None, `machine.snapshot()` → Catalog | Next committed index only. Null command is no-op, advances applied and returns None. Local snapshot alone cannot answer public reads. |
| M3 → runtime | `monitor.observe(peer, now_ns)` → None, `monitor.evaluate(now_ns)` → tuple of NodeHealth | Monotonic local time. Use configured deadlines. No membership mutations. |
| M3 → scripts via HTTP | `faults.install(rule)`, `faults.clear()` → None | In-memory rules only. Clear between trials. |
| M3 → runtime | `await recovery.rejoin()` → None | Reopen same volume and coordinate catch-up. Return only when verified or raise unavailable. |
| M4 → M3 | `await storage.put(blob)` → StorageAck, `await storage.fetch(key)` → Blob | UUID plus digest identifies object. Require matching size and decoded hash. Failure cannot yield positive receipt. |
| M4 → M3 | `await files.create(upload)` → ApplyResult | Reject invalid data, stage on three, verify distinct replies, submit metadata only. Map non-created outcome to HTTP 409. |
| M4 → M3 | `await files.list_files()` → Catalog, `await files.download(filename)` → Blob | Use consensus.read first. Retry other sources on timeout or corruption. |
| M4 → M3 | `await files.repair()` → None | Leader scans committed catalog, verifies all stores and restores missing copies. Signal incomplete repair. |
| M3 → M1 via HTTP | `status.current()` → ClusterStatus | Report local term, leader hint, indices, clock, peer states and store count as applicable. |

### Cross-member integration

M3 builds and injects adapters. Use these concrete exports for final assembly, with keyword arguments as listed. A factory returns the indicated protocol, or the tuple in order. All factories are synchronous and perform no network I/O. M3 owns startup, cancellation and shutdown. Agree lifecycle changes before modifying contracts.

- M1 `ordering.build_clock(node, data_dir)` → Clock and `observability.build_events(node, data_dir)` → Events.
- M3 `networking.build_transport(node, config, clock, events, faults)` → Transport. M3 owns the shared trace context helper in networking, `current_trace() -> UUID`, creating a new ID outside requests.
- M2 `consensus.build(node, config, data_dir, transport)` → (RaftRPC, Consensus, async run function, synchronous progress function). `await run()` drives elections, replication and replay until cancelled. `progress()` returns (role, term, leader or None, commit, applied) for status and catch-up.
- M4 `storage.build(node, data_dir)` → Storage and `replication.build(node, config, transport, consensus)` → Files. Only instantiate relevant services. M3 counts locally stored objects via M4 `storage.count(data_dir) -> int`. M3 runs repair on the leader and records the result.
- Here node is NodeId, config NodeConfig and data_dir a pathlib.Path. Use dependency injection and test doubles until exports exist. No starter factory exists yet.

## Data invariants and errors

Filename is case-sensitive ASCII matching `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`. Never join it to a store path. Encode bytes as padded standard base64 without whitespace. Enforce 0–65,536 decoded bytes and exact size and digest on both ends. Bound HTTP body before decoding. Do not overwrite client output without consent. StorageAck must match node, request_id, size and digest. Snapshot files include winning index, original sorted receipts and identity. No bytes in Raft. See [retry ledger and recovery](ARCHITECTURE.md).

| HTTP | Code | Client rule |
|---|---|---|
| 400 / 413 | invalid / too_large | Correct request first |
| 404 | missing | No committed name or local source missing |
| 409 | name_conflict / id_reused | Terminal for that input |
| 503 | not_leader / no_quorum / insufficient_replicas / unavailable | Try a configured hint, then bounded rediscovery |
| 502 | corrupt | Never save bad data. Report after verified alternatives exhausted |
| 504 | timeout | Outcome unknown. Retry same UUID and bytes |

Example `{"code":"not_leader","detail":"leadership changed","leader":"metadata-2"}`. Stop at client_ms total per attempt cycle, report unknown and preserve UUID. A manual retry uses the same ID. Never follow arbitrary URLs.

## Contract change gate

Use the [CR template](contract-changes/TEMPLATE.md) and [review procedure](contract-changes/README.md). Document the failing case, current limitation, smallest proposed diff, affected members, compatibility and tests. Obtain explicit agreement of affected people and team approval for scope changes. M1 updates common definitions, examples and contract tests together in a reviewed commit. Notify all branches before adopting. Never work around an unsigned change with duplicate production models.
