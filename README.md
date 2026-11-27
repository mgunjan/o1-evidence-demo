# From State Management to Causal Provenance: Open Benchmarks and a Crash-Safe Rust Architecture for Autonomous O-RAN and AI-RAN

Demo, multi-server benchmark, and reference architecture links for the IEEE Open RAN and Future Networks RRSA talk (2 December 2026), part of the 3-pillar [**Autonomous RAN Assurance**](https://github.com/mgunjan/autonomous-ran-assurance) research program (Zero-Trust Agent Identity · O1 Causal Write Provenance · IEEE CQR Cross-Layer Service Assurance).

This test pack checks whether standardized NETCONF mechanisms let an SMO (or any autonomous manager) answer one question after a lost reply: **"Is my change in effect, and did my own operation cause it?"** It does this by constructing two histories that end in the same managed state.

## What this is, and what it is not

- **What it is:** a runnable observational-equivalence harness and a frozen decision rule (`DECISION_RULE.md`), evaluated across **two independent C NETCONF baselines** (`netopeer2 + sysrepo` in `results/` and `Clixon` in `results/clixon/`), paired with **[`o1-netconfd-rs`](https://github.com/mgunjan/o1-netconfd-rs)** (`results/rust/`), a memory-safe, zero-C-dependency Rust O1/NETCONF reference server that eliminates both baselines' failure modes.
- **Scope boundary:** Evaluates open-source C NETCONF baselines and our Rust reference architecture; commercial O-RAN O1 product validation (with 3GPP `TS 28.541` YANG and live RAN `T4` PM counters) is the proposed IEEE RRSA multi-vendor activity.
- **Faults are emulated in the client.** For a "lost reply", the SMO's harness discards the reply and drops the session. For a "request never sent", the SMO simply never sends it. No network fault is injected.
- **The cell model is a stand-in.** `yang/demo-nrcelldu.yang` mirrors the `administrativeState` attribute of the 3GPP NRCellDU class, but it is not the 3GPP YANG module.
- **T4 (service objective) is not demonstrated.** It needs a real RAN and performance-measurement data, and is part of the RRSA ask.

## Run it

```bash
./run_demo.sh            # Docker (netopeer2/sysrepo): builds image (~5–10 min first time), runs all tests
./run_demo.sh --tests T1,T2,T3c   # run selected tests only
./run_demo.sh --narrate 4          # live-demo mode: plain-language caption + 4 s pause before each test

./run_rust_demo.sh       # Zero-Docker native run against o1-netconfd-rs (https://github.com/mgunjan/o1-netconfd-rs)
./run_rust_demo.sh --narrate 4
```

Run the full pack (no `--tests`) when you need the headline numbers. A subset run rewrites `results/` with only those tests, and the agent ledger then covers only them.

You need Docker; Docker Desktop on macOS works. Results are written to `results/`:

- `scores.md` and `scores.csv`: the scored results tables
- `evidence.json`: the raw evidence per test, including every replayed notification

## Run it in GitHub Codespaces

Open the repo on GitHub, then go to **Code › Codespaces › Create codespace on main**. The included `.devcontainer` provides Docker. Then run `./run_demo.sh`. A 2-core codespace is enough.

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
| T0 | MINE | I | D | D | D | I | I |
| T1 | MINE | I | I | D | D | D | D |
| T2 | NOT_MINE | I | I | D | D | I | D |
| T3a | ABSENT | D | I | D | D | **X** | D |
| T3b | NOT_MINE | I | I | D | D | I | D |
| T3c | NOT_MINE | I | I | D | D | **X** | **X** |
| T5 | NOT_MINE | I | I | **X** | D | I | D |
| T6 | ABSENT | D | I | D | D | I | D |
| T4 | service objective | not demonstrated | | | | | |

D = discriminated, I = indeterminate, X = misattributed. *(Under strict 4-verdict scoring, `M5a` without read-back yields `I` whenever a probe is rejected because it cannot separate `NOT_MINE` from `ABSENT`; in the frozen C-baseline runs `T0` skipped the post-loss `persist-id` probe (`I`), whereas the updated `o1demo.py` executes it on all runs. Headline comparisons are strictly over the 7 lost-reply fault scenarios `T1–T6`.)*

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

## Why this matters for GPU-Accelerated AI-RAN (`O-CU` & `O-DU`) and the O2-to-O1 Gap

In GPU-accelerated **AI-RAN** pods—where `O-DU` L1 (`cuBB`), `O-CU-CP` (RRC/handover/AI-RRM), and GPU/DPU-offloaded `O-CU-UP` (PDCP/IPsec) expose shared `NRCellCU` and `NRCellDU` objects over **O1** (`3GPP TS 28.541`)—four concurrent control loops touch overlapping state across timescales: (1) **SMO / rApps** over **O1** (`s`–`min`), (2) **Near-RT RIC xApps** over **E2** (`10 ms`–`1 s`), (3) **on-GPU dApps / AI schedulers** (`<1 ms`), and (4) **Kubernetes / O2 DMS** reconciling GPU pod lifecycles and restarts. While Kubernetes Server-Side Apply (`managedFields`) tracks per-field controller ownership on **O2**, that writer ownership vanishes across **O1** (`RFC 8342` `origin` records only `intended` / `system`). Consequently, state read-back misattributes competing updates and GPU container-restart rollbacks (`T3a`–`T3c`), inducing **$5.3\times$–$5.9\times$ higher closed-loop policy regret** (`ml_impact.py`) in `3GPP TS 28.104` / `TS 28.105` / `TS 23.288` pipelines.

### Alignment with Active 6G Standardization (Release-20 Study → Release-21 Normative Window)

| Program Pillar | Open-Source Artifact | Active 6G / Open RAN Work Items (Late 2026) |
|---|---|---|
| **1. Zero-Trust Agent Identity** | `T5` / `T6` + `o1-netconfd-rs --strict-persist-owner` | **3GPP SA3 `TR 33.801-01`** (`FS_6G_SEC`), **O-RAN WG11 (`TS 104 104`)**, **ETSI `GR ZSM 020`** |
| **2. Causal Write Provenance (`Q2`)** | [`o1-evidence-demo`](https://github.com/mgunjan/o1-evidence-demo) + [`o1-netconfd-rs`](https://github.com/mgunjan/o1-netconfd-rs) | **3GPP SA5 `TR 32.801-01`** (`FS_6G_OAM`), **SA2 `TR 23.801-01`** (KI#18, KI#21), **O-RAN WG10**, **IETF NMOP/NETCONF** (`RFC 6241 §8.4.5.1`, `txid`, `draft-mw-nmop-yang-ai-challenges`) |
| **3. Cross-Layer Service Assurance (`Q3 / T4`)** | [`autonomous-ran-assurance`](https://github.com/mgunjan/autonomous-ran-assurance) (IEEE CQR / RTC 2026) | **3GPP `TS 28.100`**, **SA5 `TR 32.801-01`**, **ETSI `ZSM 022` / `ZSM 009-1`**, **O-RAN `nGRG`** |


## Second independent implementation: Clixon

The same pack was run against **Clixon** (`clicon/clixon` 3dba587, `cligen` d0f96b3), a separate open-source NETCONF server with its own codebase. It was exposed over SSH on port 8830 (`TARGET=clixon NC_PORT=8830 python3 o1demo.py`). Results are in `results/clixon/`.

| Mechanism | netopeer2 | Clixon |
|---|---|---|
| Read-back | Never identifies the writer | Never identifies the writer |
| RFC 6470 replay by session-id | D in all cases | **Not implemented** (no `ietf-netconf-notifications`), so I |
| Persist-id probe | D, except X after restart (T3a, T3c) | **Accepts a persist-id that was never issued**: X in T2, T3b, T3c, T5 (also X in T3a and T6 when used alone) |
| Agent, read-back only | 3/7, 4 wrong credits | 3/7, 4 wrong credits |
| Agent, both mechanisms must agree | 6/7, 0 wrong, 1 escalation | 2/7, 0 wrong, 5 escalations |

What happens on a direct probe with a persist-id that was never issued: netopeer2 returns `invalid-value` ("Commit does not match pending confirmed commit"); Clixon returns `<ok/>`. RFC 6241 states the `invalid-value` rule for `<cancel-commit>` (§8.4.4.1) but not for `<commit>` (§8.4.5.1), so both behaviours can be read as conformant.

Decision rule applied to two implementations:
- **Clarification candidate (rule 2):** confirmed commit with a persist-id. Two implementations differ on the same test, and the text permits both readings.
- **No mechanism scored D with zero X in both implementations.** Session-keyed RFC 6470 worked on one server and is absent from the other because it is optional. This meets the first condition of rule 3 (consider a new requirement). The second condition, a documented operator need, is supported by NGMN Phase III and the UK Telecommunications Security Code of Practice. The candidate requirement is that O1 mandate a writer-identifying change notification, such as session-bound RFC 6470 `changed-by` or an authenticated requester in notifyMOIChanges.
- These are still **two open-source C NETCONF servers, not commercial O-RAN O1 products**.

## Constructive GPU-ready sidecar architecture: [`o1-netconfd-rs`](https://github.com/mgunjan/o1-netconfd-rs)

To prove that both failure classes (`netopeer2`'s post-restart stale `persist-id` and `Clixon`'s unissued `persist-id` acceptance) can be eliminated cleanly on the wire—and deployed inside GPU `O-CU`/`O-DU` pods without POSIX `/dev/shm` contention against CUDA IPC, NCCL, or DPDK—we built **[`o1-netconfd-rs`](https://github.com/mgunjan/o1-netconfd-rs)**: a zero-C-dependency Rust NETCONF-over-SSH sidecar (`tokio` + `russh` + `quick-xml`, native `aarch64` Grace/BlueField-3 DPU and `x86_64`) with a SHA-256 hash-chained WAL (`Idle | PendingConfirmed`) and durable RFC 6470/5277 replay (`<changed-by><server/></changed-by>` on rollback). Driven by `o1demo.py` (`./run_rust_demo.sh`, results in `results/rust/`), it achieves **7/7 `D` with `0 X`** across all seven lost-reply fault scenarios on `M4b` and `M5b` (`0 X` on `M5a`), and **7/7 correct agent decisions (`0` wrong credits, `0` escalations)** across `S2`, `S3`, and `S4`.

## Lab evidence and paper

- `repeat.py N` runs the full pack N times and writes `results/repeat_summary.md`: whether scores are stable, evidence-retrieval latency, and session-ID collisions. Over 10 runs: every score was identical; median latency was 104 ms for read-back, 204 ms for the persist-id probe and 317 ms for the replay session (loopback, indicative only); 0 collisions.
- `paper/paper.tex` and `paper/paper.pdf`: IEEE-format technical paper describing the method, testbed and results.
- `SUBMISSION_PACK.md`: final title and abstract, the email to the organizer, and a draft upstream bug report.

## Next step (the RRSA ask)

Run this pack against at least two independent O1 implementations, for example an open CU/DU stack's O1 path and a commercial O1 provider, with operator participation. Publish all results, including negative ones, and route them to O-RAN WG10 and 3GPP SA5 (TR 32.801-01). Only then apply decision rules 1–3.
