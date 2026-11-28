# Repeated runs: 10 full runs of the test pack

## Stability: identical score in every run?

| Test | M1 read-back | M2 message-id/reply | M4a RFC6470 replay (username) | M4b RFC6470 replay (session-id) | M5a persist-id probe alone | M5b persist-id probe + read-back |
|---|---|---|---|---|---|---|
| T0 | I (10/10) | D (10/10) | D (10/10) | D (10/10) | N/A (10/10) | N/A (10/10) |
| T1 | I (10/10) | I (10/10) | D (10/10) | D (10/10) | D (10/10) | D (10/10) |
| T2 | I (10/10) | I (10/10) | D (10/10) | D (10/10) | P (10/10) | D (10/10) |
| T3a | D (10/10) | I (10/10) | D (10/10) | D (10/10) | X (10/10) | D (10/10) |
| T3b | I (10/10) | I (10/10) | D (10/10) | D (10/10) | P (10/10) | D (10/10) |
| T3c | I (10/10) | I (10/10) | D (10/10) | D (10/10) | X (10/10) | X (10/10) |
| T5 | I (10/10) | I (10/10) | X (10/10) | D (10/10) | P (10/10) | D (10/10) |
| T6 | D (10/10) | I (10/10) | D (10/10) | D (10/10) | P (10/10) | D (10/10) |

All scores identical across runs: **True**

## Evidence-retrieval latency (ms), lost-reply cases, all runs pooled

| Mechanism | median | p90 | min | max | samples |
|---|---|---|---|---|---|
| Read-back (get-config) | 104.2 | 120.6 | 101.9 | 121.8 | 70 |
| Persist-id probe (discard-changes + commit) | 204.0 | 237.7 | 202.6 | 239.4 | 70 |
| RFC 5277 replay session (subscribe to replayComplete, incl. session setup) | 317.1 | 334.7 | 213.1 | 353.1 | 70 |

Session-id collisions observed in replay after restart: 0

Single implementation (netopeer2/sysrepo); local loopback; timings are indicative only.
