# Risk register

| Risk and trigger | Likelihood | Impact | Mitigation and owner |
|---|---|---|---|
| No durable election by day 7 | High | Critical | M2 demonstrates term/vote persistence early and adds deterministic split-vote tests. M3 reviews transport. |
| Mismatched signatures at assembly | Medium | High | M3 runs a first envelope exchange by day 4 and verifies factories by day 7. |
| Isolated former leader returns stale data | Medium | Critical | M2 requires a fresh barrier and runs a read on the isolated former leader. |
| Staging survives a rejected upload | High | Moderate | M4 hides unreferenced objects, bounds trial size and never lists disk contents as committed files. |
| Incorrect or repeated receipts | Medium | Critical | M4 checks identity, digest and length, then tests corruption and missing sources. |
| Flaky elections under laptop load | Medium | High | M3 measures RTT and timer gaps, tunes settings before trials, freezes one measured configuration. |
| Skew experiment proves little | Medium | High | M1 preselects actual matched messages, counts inversions and reports overhead on identical workloads. |
| Shared host or volume loss | Low | High | M3 separates projects, preserves volumes and tests recovery on a second laptop. Host loss outside model. |
| Agent exceeds role or student cannot defend code | Medium | High | M1 audits role locks and PR paths. All rehearse a peer viva and write their own mechanisms. |
| Missing link or rushed submission | Medium | Critical | M3 confirms exact cutoff immediately and checks the two-file ZIP and links on day 20. |
