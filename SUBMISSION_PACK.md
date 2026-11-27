# RRSA submission pack

## Title

**From State Management to Causal Provenance: Open Benchmarks and a Crash-Safe Rust Architecture for Autonomous O-RAN and AI-RAN**

Speaker line: **Milind Gunjan, Independent Researcher**. The agenda currently says "Amazon"; ask for it to be changed.

## Abstract (~225 words)

Telecom management interfaces—including O-RAN O1 and 3GPP Provisioning MnS—were designed for *state-centric* supervision (*what is the configuration now?*), whereas GPU-accelerated AI-RAN and 6G autonomous networks require *causal provenance* (*which actor and operation caused a state transition?*) alongside independent service-outcome verification. In GPU AI-RAN pods—where `O-DU` L1 (`cuBB`), `O-CU-CP` AI-RRM, and GPU/DPU-accelerated `O-CU-UP` share `NRCellCU` and `NRCellDU` state over O1 (`3GPP TS 28.541`)—four concurrent loops act across timescales: SMO/rApps (`O1`), Near-RT RIC xApps (`E2`), sub-millisecond on-GPU dApps, and Kubernetes/O2 GPU pod lifecycle controllers. Under lost, asynchronous, or offline-consumed responses, state read-back is mathematically incapable of attributing transitions; yet O1 (`ETSI TS 104 043`) leaves notifications and confirmed commit optional, `notifyMOIChanges` (`TS 28.532`) reports only coarse categories, and 3GPP analytics and AI/ML pipelines (`TS 28.104`, `TS 28.105`, `TS 23.288`) ingest configuration updates without writer identity—inducing $5.3\times$–$5.9\times$ closed-loop policy regret. To close this gap, this contribution releases an open-source suite (`autonomous-ran-assurance`, `o1-evidence-demo`, and `o1-netconfd-rs`). Across seven lost-reply fault scenarios under a SHA-256 pre-registered decision rule, zero standardized mechanisms pass both C baselines (`netopeer2/sysrepo` and `Clixon`), exposing an unstated `RFC 6241` token rule and 4/7 read-back misattributions. In response, `o1-netconfd-rs` provides a zero-`/dev/shm` async Rust O1 sidecar natively targeting `aarch64` (Grace / BlueField-3 DPU) and `x86_64` GPU `O-CU`/`O-DU` pods without CUDA/DPDK shared-memory contention—achieving 7/7 lost-reply attribution (`0` misattributions) and anchoring an IEEE RRSA provenance profile for O-RAN, 3GPP, ETSI ZSM, and IETF.

## Follow-on (after RRSA; not for this submission)

Working title: *The Chasm Is in the Management Plane: Change Provenance as a Precondition for Autonomous AI-RAN.* Next steps: (1) live RAN/Core integration (`yang-rs` + `NextgCoreLab/nextgcore` + `nextgsim`) to close `T4` service verification end-to-end, and (2) commercial O1 target validation.

## Short version (for the agenda, ~75 words)

O-RAN O1 and 3GPP MnS are state-centric, whereas GPU-accelerated AI-RAN (`O-CU` / `O-DU`) control loops and 3GPP AI/ML pipelines require causal write provenance across concurrent O1, E2, on-GPU dApp, and O2 pod-restart transitions. Through an open-source suite (`autonomous-ran-assurance`, `o1-evidence-demo`, and `o1-netconfd-rs`), this contribution demonstrates multi-server attribution failures across C NETCONF stacks (`netopeer2` and `Clixon`), quantifies $5.3\times$–$5.9\times$ closed-loop regret, and introduces a zero-`/dev/shm` Rust O1 sidecar (`aarch64` Grace/DPU and `x86_64`) achieving 7/7 lost-reply attribution (`0` misattributions).

## Email to the organizer (draft; review before sending)

**To:** Ashutosh Dutta
**Subject:** RRSA Day 2 (2 Dec, 5:00 PM): title, abstract, and affiliation update for "TBD – Milind Gunjan"

> Hi Ashutosh,
>
> Thank you for the Day 2 slot at 5:00 PM. Here are my title and abstract to replace the TBD entry:
>
> **Title:** From State Management to Causal Provenance: Open Benchmarks and a Crash-Safe Rust Architecture for Autonomous O-RAN and AI-RAN
>
> **Abstract:** [paste the abstract above]
>
> Two quick requests:
> 1. Please update my affiliation from "Amazon" to **Independent Researcher** (this is independent research and does not represent my employer).
> 2. The schedule lists my slot as **5:00 PM – 5:30 PM** followed by an entry at **5:20 PM**—could you confirm whether my slot is 20 minutes (5:00–5:20 PM) or 30 minutes (5:00–5:30 PM)? I'll pace the live demo accordingly.
>
> Best regards,
> Milind Gunjan

## Upstream bug report for netopeer2 (draft; review before posting)

**Title:** Confirming commit with stale persist-id accepted after restart rollback of a persistent confirmed commit

**Environment:** netopeer2 devel f196f34, sysrepo 64d9a3a, libnetconf2 33056f7, libyang bb0d55f, Ubuntu 24.04.

**Steps:**
1. Session A: `edit-config` on candidate, then `<commit><confirmed/><confirm-timeout>300</confirm-timeout><persist>P</persist></commit>`. The commit is applied.
2. Drop session A without `close-session`.
3. Restart `netopeer2-server` before the timeout. On start-up the pending confirmed commit is rolled back; running shows the pre-commit value.
4. New session: `discard-changes`, then `<commit><persist-id>P</persist-id></commit>`.

**Expected:** an error (for example `invalid-value`), because no confirmed commit with persist-id P is pending once the rollback has happened. When no commit is pending and no restart has occurred, the same request is rejected with "Follow-up confirm commit does not match pending confirmed commit".

**Actual:** `<ok/>`. A `netconf-confirmed-commit` notification with `confirm-event` = `complete` is emitted for user `smo`.

**Also observed:** the restart rollback is reported in `netconf-config-change` with `changed-by` username `root` and session-id 0, rather than with the `<server/>` choice that RFC 6470 describes for changes caused by internal action.

**Reproducer:** o1-evidence-demo, tests T3a and T3c (`./run_demo.sh --tests T3a,T3c`).

## Before the talk

1. Send the email above.
2. Build and run the demo on your Mac (`./run_demo.sh`), then record a backup video of a narrated run (`./run_demo.sh --narrate 4`).
3. Post the bug report, then add its link to the deck's restart slide.
4. Publish the repository, then add its link to the deck's ask slide and to reference [21] in the paper.
