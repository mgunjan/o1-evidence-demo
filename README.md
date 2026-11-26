# Can an AI Agent Tell Its Own Change? Action Verification over O1 on the Path to AI-RAN

Demo and test cases for the IEEE Open RAN and Future Networks RRSA talk (2 December 2026).

This test pack checks whether standardized NETCONF mechanisms let an SMO (or any autonomous manager) answer one question after a lost reply: **"Is my change in effect, and did my own operation cause it?"** It does this by constructing two histories that end in the same managed state.

## What this is, and what it is not

- **What it is:** a runnable harness and a frozen decision rule (`DECISION_RULE.md`), run against **one open-source NETCONF server**, netopeer2 + sysrepo, pinned to the commits listed below.
- **Not an O-RAN interoperability result.** No O-RAN product or O1 implementation was tested.
- **Not evidence of a standards gap.** Results from a single implementation trigger decision rule 4: no standards claim.
- **Faults are emulated in the client.** For a "lost reply", the SMO's harness discards the reply and drops the session. For a "request never sent", the SMO simply never sends it. No network fault is injected.
- **The cell model is a stand-in.** `yang/demo-nrcelldu.yang` mirrors the `administrativeState` attribute of the 3GPP NRCellDU class, but it is not the 3GPP YANG module.
- **T4 (service objective) is not demonstrated.** It needs a real RAN and performance-measurement data, and is part of the RRSA ask.

## Run it

```bash
./run_demo.sh            # builds the image (~5–10 min the first time), runs all tests
./run_demo.sh --tests T1,T2,T3c   # run selected tests only
./run_demo.sh --narrate 4          # live-demo mode: plain-language caption + 4 s pause before each test
```

Run the full pack (no `--tests`) when you need the headline numbers. A subset run rewrites `results/` with only those tests, and the agent ledger then covers only them.

You need Docker; Docker Desktop on macOS works. Results are written to `results/`:

- `scores.md` and `scores.csv`: the scored results tables
- `evidence.json`: the raw evidence per test, including every replayed notification

## Implementation under test (pinned)

| Component | Commit (devel) |
|---|---|
| libyang | bb0d55f |
| libnetconf2 | 33056f7 |
| sysrepo | 64d9a3a |
| netopeer2 | f196f34 |
| ncclient (client) | 0.7.1 |

## Tests

| ID | History |
|---|---|
| T0 | Control. The SMO locks, edits, and issues a confirmed commit with persist. The reply arrives. |
| T1 | H1: the SMO's confirmed commit is applied, then the reply is lost. |
| T2 | H2: the SMO's request never arrives. Writer `ops2` makes the same change. |
| T3a | H1, then the managed node (server process) restarts before the SMO collects evidence. |
| T3b | H2, then the node restarts before evidence collection. |
| T3c | H1, the restart rolls the SMO's change back, then `ops2` re-applies the same change. |
| T5 | H2 with shared credentials: the competing writer also logs in as `smo`. |
| T6 | H1, then another principal (`ops2`) cancels the commit using the SMO's persist-id. |
| T4 | Service objective. **Not demonstrated.** |

## Mechanisms scored

- **M1 read-back:** `get-config` of the cell.
- **M2 message-id/reply:** whether the SMO received its reply.
- **M4 RFC 6470 `netconf-config-change` with RFC 5277 replay:** keyed on (a) username or (b) NETCONF session-id.
- **M5 confirmed commit with persist-id (RFC 6241 §8.4):** the SMO sends a confirming commit with its own persist-id. Scored (a) alone and (b) combined with read-back.

The 3GPP `notifyMOIChanges` notification is not tested, because netopeer2 does not implement it.

## Results (identical in 10 consecutive full runs on the host, plus a clean-container run; see `results/repeat_summary.md`)

| Test | Truth | M1 read-back | M2 reply | M4a replay (username) | M4b replay (session-id) | M5a persist-id alone | M5b persist-id + read-back |
|---|---|---|---|---|---|---|---|
| T0 | MINE | I | D | D | D | D | D |
| T1 | MINE | I | I | D | D | D | D |
| T2 | NOT_MINE | I | I | D | D | D | D |
| T3a | ABSENT | D | I | D | D | **X** | D |
| T3b | NOT_MINE | I | I | D | D | D | D |
| T3c | NOT_MINE | I | I | D | D | **X** | **X** |
| T5 | NOT_MINE | I | I | **X** | D | D | D |
| T6 | ABSENT | D | I | D | D | D | D |
| T4 | service objective | not demonstrated | | | | | |

D = discriminated, I = indeterminate, X = misattributed.

## Observations

Each observation is followed, in brackets, by its classification under the decision rule.

1. **Read-back never tells H1 from H2.** It scores I in every case where the cell ended up unlocked. This confirms the premise; it is not a finding about any implementation.
2. **RFC 6470 replay keyed on session-id told the histories apart in all eight runnable cases.** In this build, `changed-by` carries the real NETCONF username and session-id. *[One implementation: no standards claim. Candidate for reuse guidance if a second implementation agrees.]*
3. **Attribution by username alone fails with shared credentials.** In T5 it scores X: the SMO credits itself with another writer's change. *[Reuse guidance should require attribution by session-id or per-writer accounts. Relevant to O1 security profiles.]*
4. **After a restart, the persist-id probe gives a false "mine".** netopeer2 rolls back a pending persistent confirmed commit on restart, which RFC 6241 Erratum 5790 permits ("MAY continue"). However, a later confirming commit with the stale persist-id is then **accepted** (T3a, T3c). In T2, the same probe with no commit pending is rejected. In T3c the SMO would conclude the change is its own when another writer made it. *[Most likely an implementation defect, to be reported upstream; no standards claim. It does show why a restart case belongs in any O1 conformance test pack.]*
5. **The restart rollback is attributed to `username=root, session-id=0`**, not to the `<server/>` choice in `changed-by`. RFC 6470 says a NETCONF session "MUST be identified by a non-zero value". *[Clarification or defect candidate. Compare with a second implementation.]*
6. **`source-host` was empty in every notification.**
7. **The persist-id works as a bearer token.** Another principal cancelled the SMO's pending commit with it (T6), which RFC 6241 allows. NACM was set to permit-all; whether NACM can scope this was not tested. *[Security reuse guidance: use unguessable per-operation tokens and protect them like credentials.]*
8. **Session-ids did not reset across a server process restart**, and no ID collision was seen in replay. A host reboot was not tested.

## Agent layer (`agent.py`)

`agent.py` is a minimal **rule-based** autonomous manager. Its goal is "cell-1 UNLOCKED". After a lost reply it picks one action:

| Action | Meaning |
|---|---|
| CREDIT | Record success and learn from it. |
| ALERT | Don't take credit; flag an uncoordinated writer. |
| RETRY | The change isn't in effect; re-issue it. |
| ESCALATE | The evidence conflicts; hand the decision to a human. |

The agent runs on the evidence recorded during the live run. It is **not** an ML or LLM agent.

Results from the same run, over the 7 lost-reply cases:

| Evidence strategy | Correct | Wrong credit | Escalated |
|---|---|---|---|
| S1 read-back only | 3/7 | **4** | 0 |
| S2 RFC 6470 replay by session-id | **7/7** | 0 | 0 |
| S3 persist-id + read-back | 6/7 | 1 (T3c, after restart) | 0 |
| S4 replay and persist-id must agree, else escalate | 6/7 | 0 | 1 (T3c) |

An agent relying on read-back credits itself with another writer's change in every case where someone else made it. Requiring two independent mechanisms to agree turns the restart misattribution into a safe escalation. The full per-test ledger is in `results/agent_ledger.md`.

## Why this matters on the path from O-RAN to AI-RAN

As the RAN moves toward AI-RAN, more software acts on the same managed objects: SMO applications, AI agents that tune the RAN, and platforms that schedule RAN and AI workloads on shared infrastructure. An agent that learns from outcomes needs operation-level evidence to know whether *its* action produced the effect. Observation 4 shows how an agent would credit itself with another writer's change after a routine restart. In cloud-native RAN, pod and process restarts are ordinary events, not edge cases.

## Lab evidence and paper

- `repeat.py N` runs the full pack N times and writes `results/repeat_summary.md`: whether scores are stable, evidence-retrieval latency, and session-ID collisions. Over 10 runs: every score was identical; median latency was 104 ms for read-back, 204 ms for the persist-id probe and 317 ms for the replay session (loopback, indicative only); 0 collisions.
- `paper/paper.tex` and `paper/paper.pdf`: IEEE-format technical paper describing the method, testbed and results.
- `SUBMISSION_PACK.md`: final title and abstract, the email to the organizer, and a draft upstream bug report.

## Next step (the RRSA ask)

Run this pack against at least two independent O1 implementations, for example an open CU/DU stack's O1 path and a commercial O1 provider, with operator participation. Publish all results, including negative ones, and route them to O-RAN WG10 and 3GPP SA5 (TR 32.801-01). Only then apply decision rules 1–3.
