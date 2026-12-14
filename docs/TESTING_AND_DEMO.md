# Test and demonstration runbook

**Planned experiments. No distributed results yet.** [Starter checks](DOCKER_SETUP.md) validate structure. Later run `python -m pytest -q` for component and integration tests, with live tests marked cluster and gated on an explicitly running project. M3 owns the shared Docker fixtures and lifecycle checks. Each member owns their own unit tests and [integration suite](OWNERSHIP.md). Run `python -m pytest -q -m "not cluster"` before the services exist. Later run `python -m pytest -q -m cluster tests/integration` against the explicitly started project. Follow the [evidence checklist](results/README.md). Use injected monotonic time, seeded election draws, scripted network replies and separate temporary volume paths. Avoid sleeps as assertions. Poll to bounded deadlines and retain every failure.

## Future operator interface

M3 implements scripts/cluster.py with start, status and stop (Compose wrappers) and scripts/faults.py using the admin contract. M1 implements scripts/workload.py and scripts/demo.py, plus `python -m distributedfs.client` with a future distributedfs console alias. These are planned commands only. Run the host tools from the activated environment after [demo launch](DOCKER_SETUP.md).

```bash
python -m distributedfs.client status
python -m distributedfs.client upload sample.txt
python -m distributedfs.client list
python -m distributedfs.client download sample.txt --output retrieved.txt
python scripts/workload.py writes --count 30 --interval-ms 250
python scripts/workload.py race --name contested.txt
python scripts/faults.py partition --minority metadata-1 metadata-2 storage-1
python scripts/faults.py skew metadata-2 --ms 5000
python scripts/faults.py delay metadata-2 --peer metadata-3 --ms 900
python scripts/faults.py drop metadata-2 --peer metadata-3
python scripts/faults.py clear
python scripts/demo.py E3
```

Use a new test name per trial. Writes creates small unique deterministic payloads with UUIDs. Race starts two clients together with distinct payloads and IDs for one fresh name. Keep one client pinned to an isolated node when checking minority errors. Admin clear contacts every running node. Clear between scenarios, confirm restored connectivity and restart stopped services. Never reset volumes to simulate catch-up.

## Demonstration matrix

| ID and requirement | Owner | Setup and procedure | Expected observable evidence | Measurements |
|---|---|---|---|---|
| E0 A01,A08–A11,F1–F3 | M4 + M1 | Fresh healthy 5+3. Upload known bytes, list, download, inspect logs on different stores. | One committed name, independent receipts, equal download bytes. | Bytes, digests, latency, receipt count |
| E1 A03,A04,D2 | M2 + M3 | Start writes. Identify leader from status. During traffic run `docker compose kill metadata-1` substituting current leader. Retry unknown IDs unchanged after election. | Later term, unique leader per successful term, progress resumes, all acknowledged results preserved. | Detection, election and service outage, lost and duplicated effects |
| E2 A03,A05,D5 | M2 + M4 | Isolate current leader, one other voter and one store with partition. Leave three voters and two stores together. Direct new reads and creates to both sides. Clear and compare. | Majority elects and commits, minority cannot serve fresh file requests. Healed logs and catalogs agree. | Per-side successes/errors, conflicting commits, convergence duration |
| E3 A02,D1 | M1 | Record equal workload without tracing overhead instrumentation baseline and with logical instrumentation. Add +5 s wall skew on receiving node, repeat, compare trace orders and clear. | Matched RPC edges reveal physical inversions. Logical receive exceeds send. Timeout scheduling unaffected. | Edge count, missing pairs, physical and logical inversions, overhead |
| E4 A04,D3 | M3 | Keep E1 node stopped during further successful writes. Record gap. Start same service with `docker compose start metadata-1` using actual ID. Poll status to catch up. | Same volume, recovering state and applied index reaches recorded committed target. Verify catalog via leader and node logs. | Gap entries and restart-to-catch-up time |
| E5 A05,A11,F4 | M4 + M1 | Run race, inspect both clients and catalog. Retry winner with identical ID, then try changed bytes with that ID. | One winning digest, explicit conflict, stable original result, ID reuse rejected. | Successful unique effects, conflicts, duplicate effects, wrong bytes |
| E6 A05,D4 | M4 | Stop storage-3 and create a fresh file, then stop storage-2 and attempt another. Restart stores. Test corrupted bytes in an isolated fixture. | Two receipts allow first create, one cannot publish second. Restore third copy and skip damaged bytes. | Acks, successful verified downloads, repair time, bad hashes |
| E7 A12,N1 | M3 | Apply delay exceeding RPC deadline, then drop on a selected link in separate trials. Clear each. | Bounded errors, suspicion evidence where applicable, no duplicate commits after recovery. | Timeout count, error durations, recovery interval |

## Evidence protocol

1. Record commit, machine, cluster profile, timing config, UTC start, workload size and trial number. Capture `docker compose logs --no-color`, per-client JSONL and status samples under ignored evidence/. Do not log contents or personal data.
2. Target three repeats per scenario as a team default. Use an external observer's monotonic clock for injection, first suspicion, new leader observation and first successful post-failure operation. Report each difference from injection separately and state polling resolution. Use the same observer for healing and restart timing.
3. Reconcile acknowledged unique request IDs against final names and hashes. Count missing acknowledged creates and extra visible effects separately. Keep unknown timeouts separate until resolved. Count unique elected leaders per term from election events, not just periodic status.
4. Pair message_id send and receive. Count receiver wall time earlier than sender and logical receive less than or equal to send. Report unmatched messages separately. For overhead use paired runs with skew off, identical workload and logging, comparing counter/stamp instrumentation off in a test harness versus on. Report median latency difference and percentage when baseline is positive. Never turn off consensus.
5. Report raw trial values, median and range with units, configuration, failures, limitations and interpretation in the PDF. Show actual measured results in the video. Each person explains their own code paths. Empty results are pending, never zero.
