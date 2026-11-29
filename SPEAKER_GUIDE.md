# Presenter Playbook & Stage Cue Sheet — IEEE RRSA Summit (Day 2 Closing Anchor)

- **Title:** *From State Management to Causal Provenance: Verifying AI Agent Actions over O1, from O-RAN to AI-RAN*
- **Speaker:** Milind Gunjan, Independent Researcher *(Verify podium/agenda reads **Independent Researcher**, not Amazon)*
- **Slot:** Day 2 — Wednesday, December 2, 2026 · **5:00 PM Standalone Closing-Anchor Slot** (`5:00–5:20 PM` 20-min track **or** `5:00–5:30 PM` 30-min track)
- **Role in the Room:** Closing technical talk of Day 2. Lead directly with the architectural shift from state-centric O-RAN supervision to causal write provenance for AI-RAN, run live crash-recovery code on stage, and deliver a concrete Release-20 → Release-21 standardization action plan.

---

## Pre-Stage Checklist (`T-15 min`)

1. **Confirm Pacing Track with Session Chair (Ashutosh Dutta / Moderator):**
   - Ask one question before the session starts: *"Am I running to `5:20 PM` or `5:30 PM` including Q&A?"* Lock **Track A (20 min)** or **Track B (30 min)** below.
2. **Pre-Warm the Rust Binary & Verify Clean Local Loopback (Zero Wi-Fi Dependency):**
   - Everything runs on `127.0.0.1:8831` (no conference Wi-Fi or Docker daemon required for the live Rust demo).
   - Pre-build once backstage so `cargo build --release` finishes in `0.1s` on stage:
     ```bash
     ./run_rust_demo.sh
     ```
   - Turn on **Do Not Disturb / Focus Mode**, plug into AC power, set Terminal font to **22–24 pt** (high-contrast theme, window width ≥ 110 columns so Markdown score tables do not wrap).
3. **Stage Three Tabs in Your Terminal / Browser:**
   - **Tab 1 (Live Stage Run):** `o1-evidence-demo` root directory with command pre-typed in history.
   - **Tab 2 (3-Server Reference Results):** Ready to display `results/scores.md` (`netopeer2`), `results/clixon/scores.md` (`Clixon`), and `results/rust/scores.md` (`o1-netconfd-rs`) if asked during Q&A.
   - **Tab 3 (Zero-Panic Backup):** Recorded `.mp4` run + `RRSA-Demo.html` (from `autonomous-ran-assurance/cqr-cross-layer-demo/`) for `Q3` Q&A.

---

## 1. Dual Pacing Tracks (Minute-by-Minute Run-of-Show)

### Track A: 20-Minute Slot (`5:00–5:20 PM` · `15:30` Talk + Demo / `4:30` Q&A)

| Clock Time | Elapsed | Segment | Key Beat & Stage Action |
| :--- | :--- | :--- | :--- |
| **`5:00:00–5:01:30`** | `0:00–1:30` | **1. Architectural Thesis Open** | Deliver 90-second opening (Section 2): State-centric O1 vs. causal provenance → `O2 managedFields` vs. `O1 YANG` chasm → 3-server punchline + independent disclosure. |
| **`5:01:30–5:04:00`** | `1:30–4:00` | **2. Formal Problem (`Q1 ≠ Q2 ≠ Q3`)** | Contrast `H1` (commit applied, reply lost) vs. `H2` (request dropped, `ops2` wrote same `UNLOCKED` state). State **Proposition 1** and minimal tuple $\tau = (\texttt{principal}, \texttt{session\_id}, \texttt{op\_ref}, \texttt{target})$. Why `O1 V11.0.0` optionality + 3GPP `notifyMOIChanges` + `TS 28.104/28.105/23.288` leave `Q2` open. |
| **`5:04:00–5:05:30`** | `4:00–5:30` | **3. Pre-Registered Method** | Paired-history fault injection (`T0–T6`) + `D / I / X` scoring (`X` worse than `I`) + SHA-256 frozen `DECISION_RULE.md` (Rules 1–4). |
| **`5:05:30–5:08:30`** | **Hard Gate** | **4. C Baselines (`netopeer2` & `Clixon`)** | Read-back gets `4/7` wrong credits on both. `netopeer2` passes `M4b` (`7/7 D`, `317 ms` median replay vs `104 ms` read-back) but accepts **stale rolled-back `persist-id`** in `T3a/T3c` (`X`) and logs rollback as `root / session 0`. `Clixon` lacks RFC 6470 and **accepts never-issued `persist-id` with `<ok/>` (`6/7 X` on `M5a`, `4/7 X` on `M5b`)** due to `RFC 6241 §8.4.4.1` vs `§8.4.5.1` asymmetry. **Zero mechanisms pass both.** |
| **`5:08:30–5:10:00`** | `8:30–10:00` | **5. GPU AI-RAN Sidecar (`o1-netconfd-rs`)** | Show how GPU `O-CU`/`O-DU` pods face 4-loop contention (`O1`, `E2`, `<1 ms` GPU dApps, `O2` restarts) and `5.3x–5.9x` regret—and how `o1-netconfd-rs` (`Zero /dev/shm`, `aarch64` Grace/BlueField-3 DPU + `x86_64`, hash-chained WAL) eliminates both C failure classes (`7/7` lost-reply `D`, `0` wrong credit). |
| **`5:10:00–5:13:00`** | **Hard Gate** | **6. Live Mac Terminal Demo** | Switch to Terminal. Run surgical 4-test cut: `./run_rust_demo.sh --tests T1,T2,T3c,T5 --narrate 3` (~30s). Point at `scores.md` and `agent_ledger.md`. |
| **`5:13:00–5:15:30`** | `13:00–15:30` | **7. Rel-20 → Rel-21 RRSA Ask** | Present the 4-SDO roadmap (O-RAN WG10/WG11, 3GPP SA5/SA2/SA3 Rel-20 studies, ETSI ZSM, IETF NETCONF/NMOP) and closing call-to-action. |
| **`5:15:30–5:20:00`** | `15:30–20:00` | **8. Anchor Q&A** | Take 3–4 questions using crisp 2-sentence answers (Section 5). Yield floor cleanly at `5:20:00 PM`. |

---

### Track B: 30-Minute Slot (`5:00–5:30 PM` · `22:00` Talk + Full Demo / `8:00` Q&A)

| Clock Time | Elapsed | Segment | Key Beat & Stage Action |
| :--- | :--- | :--- | :--- |
| **`5:00:00–5:01:30`** | `0:00–1:30` | **1. Architectural Thesis Open** | Deliver 90-second opening (Section 2). |
| **`5:01:30–5:05:30`** | `1:30–5:30` | **2. Why State Is Not Provenance (`Q1/Q2/Q3`)** | Multi-writer RAN reality (SMO rApps, SON `TS 28.627`, EMS, AI agents `TR 32.801-01`; UK Telecom Security Code of Practice; FCC Feb 2024 AT&T outage). Walk `H1` vs. `H2`, **Proposition 1**, minimal tuple $\tau$, and *actor* vs. *temporal* credit assignment in AI-RAN RL / World Models. |
| **`5:05:30–5:08:00`** | `5:30–8:00` | **3. Pre-Registered Method & Agent Policy** | Observational-equivalence design (`T0–T6`), `D / I / X` asymmetric loss, SHA-256 `DECISION_RULE.md`, and agent strategies `S1–S4`. |
| **`5:08:00–5:12:30`** | `8:00–12:30` | **4. Empirical Findings (`netopeer2` vs `Clixon`)** | Unpack `netopeer2` post-restart defect, `Clixon` `RFC 6241 §8.4.5.1` loophole, and 10-run latency (`104 ms` vs `204 ms` vs `317 ms`). |
| **`5:12:30–5:14:30`** | `12:30–14:30` | **5. Crash-Safe Rust Server (`o1-netconfd-rs`)** | Algebraic `PendingCommitState`, atomic WAL crash recovery, `--strict-persist-owner` for `T6`, and cross-platform static binary portability. |
| **`5:14:30–5:19:00`** | **Hard Gate** | **6. Full 8-Test Live Mac Terminal Demo** | Run **full 8-test suite**: `./run_rust_demo.sh --narrate 3` (~62s). Narrate `T0`–`T6` including live `SIGKILL` crash recoveries and full `7/7` (`0` wrong credit, `0` escalation) ledger. |
| **`5:19:00–5:22:00`** | `19:00–22:00` | **7. Cross-Layer Tie-In (`Q3`) & RRSA Proposal** | Connect `Q2` provenance to `Q3` service assurance (`autonomous-ran-assurance` IEEE CQR gate) and Rel-20 → Rel-21 multi-SDO liaison plan. |
| **`5:22:00–5:30:00`** | `22:00–30:00` | **8. Extended Closing Anchor Q&A** | Engage operators, vendors, and SDO chairs across all 6 Q&A vectors (Section 5). |

---

## 2. Word-for-Word Standalone Opening (First 90 Seconds · `5:00:00–5:01:30 PM`)

> "Good evening everyone. Every management interface we rely on in Open RAN today—O1 over NETCONF and the 3GPP Provisioning MnS—was designed for **state-centric** supervision: *what is the configuration value right now?*
>
> As we move from O-RAN toward GPU-accelerated AI-RAN and 6G autonomous networks—where `O-CU` and `O-DU` pods share `NRCellCU` and `NRCellDU` state across SMO rApps on O1, Near-RT RIC xApps on E2, sub-millisecond on-GPU dApps, and Kubernetes O2 pod restarts—state-centric management breaks down. Autonomous control loops and 3GPP analytics and ML pipelines do not just read state; they assign credit and train models on *which actor and operation caused a state transition*, and misattributing competing writes inflates closed-loop policy regret more than fivefold.
>
> Look at the architectural gap in our stack today. On the cloud-native **O2** layer, Kubernetes Server-Side Apply and Nephio track per-field controller ownership right inside every object via `managedFields`, so one controller cannot silently claim another controller's write. Yet the instant management crosses the **O1** boundary into NETCONF, YANG, and 3GPP MnS, that writer provenance vanishes: YANG NMDA `origin` only says `intended` or `system`, and `notifyMOIChanges` only says `Management_operation`.
>
> For the record, this is independent research and solely my own view. Using an open observational-equivalence benchmark across seven lost-reply fault scenarios on two independent C NETCONF stacks—**`netopeer2`** and **`Clixon`**—I found that **zero** standardized mechanisms passed both, state read-back misattributed **four out of seven** recovery episodes, and `RFC 6241` contains an unstated token-validation gap. To close that gap constructively for GPU `O-CU` and `O-DU` pods without `/dev/shm` shared-memory contention, I built **`o1-netconfd-rs`**, a zero-C-dependency Rust O1 sidecar running on this Mac right now that scores **seven out of seven** across `SIGKILL` restarts with zero misattributions—and in a few minutes, we will test it live on stage."

---

## 3. Live Mac Terminal + 6G Fleet Mission-Control Visualizer Cue Sheet

- **Part 1 — `<60s` Side-by-Side CLI Proof:** `.venv/bin/python demo_two_histories.py` *(shows `H1` vs `H2` side-by-side: identical `UNLOCKED` read-back, and the exact recovered `RFC 6470` / `persist-id` record that flips `MINE -> CREDIT` to `NOT_MINE -> ALERT`)*
- **Part 2 — Visual Finale (`http://127.0.0.1:8090` Live 36-Node 6G Fleet Mission Control):**
  - Pre-start in background tab before walking on stage (zero Wi-Fi required):
    ```bash
    ../o1-netconfd-rs/target/release/o1-netconfd-rs --fleet 36 --dashboard 127.0.0.1:8090 --listen 127.0.0.1:18900
    ```
  - Switch to Browser `http://127.0.0.1:8090` (zoom `125%`):
    1. Frame explicitly for 3GPP/O-RAN Chairs: *"While our 7-case benchmark tests O1 today, this 36-node single-process Rust sandbox (`urn:o1-6g-sandbox:*`) shows why 3GPP Release-20 6G OAM (`TR 32.801-01`) must solve causal provenance before Release-21 schemas freeze—across GPU AI-RAN, regenerative LEO NTN feeder-link blackouts, and 6G ISAC (`TR 22.837`) sensing guardrails."*
    2. Click **`⚡ 1. Inject Paired H1 vs H2 Multi-Writer Storm`** -> watch `Q1 Read-Back` turn coral (`WRONG CREDIT!`) while `Q2+Q3 Rust` proves `EXACT: NOT_MINE`.
    3. Click **`🛰️ 2. Simulate LEO NTN Eclipse (sat-obc) & AOS Pass`** and **`📡 3. Inject T4 Southbound Radio Fault (Q3 NMDA)`** -> click any node card to display its live `o1p:owner`, `o1p:writer-origin`, `operationalState`, and SHA-256 `entry_hash` XML!
- **Optional Full 8-Test CLI Suite (Track B 30-Min Slot, ~40s):** `./run_rust_demo.sh --narrate 3`

| Screen Moment | Point At | Spoken Cue |
| :--- | :--- | :--- |
| **Startup Banner** | `sha256 = ...` & `Implementation under test: rust` | *"Before a single NETCONF packet moves, the harness hashes the pre-registered decision rule and connects to `o1-netconfd-rs` over SSH on loopback—zero Docker, zero C libraries."* |
| **`T1` (`H1`: Lost reply)** | `read-back=UNLOCKED` & `M4b/M5b score=D` | *"In `T1`, SMO unlocked `cell-1` and lost the reply; on reconnect, both session-keyed replay and the `persist-id` probe confirm `MINE`."* |
| **`T2` (`H2`: `ops2` wrote)** | `read-back=UNLOCKED` & `persist-probe=error` | *"Look at `read-back=UNLOCKED`—identical to `T1` even though `ops2` made the edit; **Clixon returned `<ok/>` here (`X`) because `RFC 6241 §8.4.5.1` omits the mismatch error**, whereas Rust rejects the unissued token."* |
| **`T3c` (`SIGKILL` + `ops2`)** | `by: 'server'` & `M5b score=D` | *"Here is `T3c`: SMO's commit rolled back on `SIGKILL` (`by: 'server'`) and `ops2` re-unlocked the cell—**`netopeer2` accepted the stale `persist-id` (`X`)**, while Rust's atomic reset to `Idle` catches it (`D`)."* |
| **`T5` (Shared `smo` login)** | `M4a score=X` vs `M4b score=D` | *"Under shared credentials in `T5`, username attribution (`M4a`) fails (`X`), proving why session-bound provenance and unique per-agent identities are mandatory."* |
| **Bottom Agent Ledger** | `S1` (`4` wrong credits) vs `S2/S3/S4` (`0` wrong, `0` esc.) | *"An agent relying on state read-back (`S1`) poisons its own credit history every time another writer acts, whereas `o1-netconfd-rs` achieves 100% accuracy with zero wrong credits and zero escalations."* |

---

## 4. Closing Call-to-Action (Final 30 Seconds — One Concrete Question for the Room)

> "O1 V11 already requires preserving provisioning results across a reset (`REQ-GNC-FUN-8`). The open question for AI-RAN is retrieval and correlation after reconnect—right now, during the 3GPP Release 20 study window before Release 21 schemas harden in 2027. So I want to leave this room with one actionable request: **Will two independent O-RAN O1 implementers run these same lost-reply and process-restart cases under the version-pinned decision rule, and show what evidence their SMO can recover after reconnect?** If both attribute the write cleanly, RRSA has empirical deployment guidance; if they diverge, RRSA has reproducible multi-vendor input for O-RAN WG10, 3GPP SA5, and IETF NETCONF. Everything is open source and one command to verify—thank you."

---

## 5. Hardest 6 Q&A Questions & Crisp 2-Sentence Defenses

1. **Nokia Bell Labs (*EvidenceNet*, `arXiv:2609.10181`):**
   *EvidenceNet* verifies inter-domain outcomes across mediated interfaces using epoch-fresh state checks, but explicitly scopes out configuration changes that bypass its mediation layer onto network elements. This work closes that exact device-side residual inside the O1/NETCONF server (`Q2`), complementing both *EvidenceNet* and IEEE CQR cross-layer service gating (`Q3`).
2. **NVIDIA / AI-RAN (RL & Telecom World Models):**
   AI-RAN DRL and action-conditioned Telecom World Models handle *temporal* credit assignment across delayed KPIs, yet implicitly assume `(s_t, a_t, r_{t+k})` was caused by the agent's action `a_t` rather than a competing SON or EMS writer (`4/7` false credits under read-back). Because `3GPP TS 28.104`, `TS 28.105`, and `TS 23.288` ingest CM updates without writer identity, multi-writer O1 ambiguity injects silent *actor* credit-assignment corruption into policy and world-model training.
3. **Tier-1 Operators (`ConfD` / `YumaPro` / `ONAP SDN-R` in production):**
   Commercial ConfD or YumaPro O1 nodes may implement RFC 6470 replay and stricter `persist-id` tracking—which is why Rule 4 of the pre-registered decision rule makes no commercial product claim from open-source baselines, even though O1 `V11.0.0` leaves those capabilities optional. With a thin 3GPP `NRCellDU` target adapter, the exact RRSA proposal is to run these 8 cases against commercial ConfD/YumaPro O1 targets in an operator lab so WG10 and SA5 know empirically whether Rule 1 (profile mandate) or Rules 2–3 apply.
4. **3GPP SA5 / O-RAN WG10 Chairs (Exact Normative Delta):**
   In Release 20 (`SA5 TR 32.801-01` and `SA2 TR 23.801-01` KI#18/KI#21), RRSA should contribute multi-vendor `T0–T6` + `T4` test evidence before Release 21 freezes normative schemas in 2027. Normatively, WG10 should profile session-bound RFC 6470 + RFC 5277 replay as mandatory for agent-managed O1 nodes, and 3GPP SA5 should extend `notifyMOIChanges` (`TS 28.532`) and MDA/AIML inputs (`TS 28.104`/`28.105`) to carry authenticated principal, session, and operation correlation.
5. **IETF NETCONF / NMOP Veterans (`RFC 6241 §8.4.5.1` + `txid`):**
   While `txid` and `configuration-tracing` are valuable work-in-progress extensions, deployed O1 stacks rely on base `RFC 6241`, where `§8.4.4.1` mandates `invalid-value` on unmatched `persist-id` for `<cancel-commit>` while `§8.4.5.1` omits it for `<commit>`—allowing Clixon to return `<ok/>` on never-issued tokens. An immediate `RFC 6241 §8.4.5.1` erratum/clarification fixes base NETCONF, while the crash-restart equivalence cases (`T3a–T3c`) apply identically to `txid` implementations.
6. **O-RAN WG11 / 3GPP SA3 Security (`T5` & `T6`):**
   `T5` shows how shared SMO service accounts erase username attribution (`M4a = X`), while `T6` shows on the wire that RFC 6241 treats `persist-id` as a cross-session bearer token under standard NACM. Autonomous O1 security profiles (`WG11 TS 104 104`, `ETSI GR ZSM 020`, `SA3 TR 33.801-01`) should require per-agent NACM identities and principal-scoped confirmation tokens—implemented and verified in `o1-netconfd-rs --strict-persist-owner`.
