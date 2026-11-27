# RRSA submission pack

## Title

**From State Management to Causal Provenance: Open Benchmarks and a Crash-Safe Rust Architecture for Autonomous O-RAN and AI-RAN**

Speaker line: **Milind Gunjan, Independent Researcher**. The agenda currently says "Amazon"; ask for it to be changed.

## Abstract (~205 words)

Telecom management interfaces—including O-RAN O1 and 3GPP Provisioning MnS—were designed for *state-centric* supervision (*what is the configuration now?*), whereas AI-RAN and 6G autonomous networks require *causal provenance* (*which actor and operation caused a state transition?*) alongside independent service-outcome verification. Across multi-writer RANs—where SMO applications, SON loops, EMS operators, and AI agents act on shared cells—state read-back is mathematically incapable of attributing transitions whenever responses are lost, asynchronous, or consumed offline. Yet O1 (ETSI TS 104 043) leaves NETCONF notifications and confirmed commit optional, 3GPP `notifyMOIChanges` (TS 28.532) provides only a coarse category label, and 3GPP analytics, federated learning, and AI/ML specifications (TS 28.104, TS 28.105, TS 23.288) ingest configuration history without writer identity—corrupting closed-loop credit assignment and downstream analytics. To diagnose and close this gap, this contribution introduces an open-source assurance and provenance suite (`autonomous-ran-assurance`, `o1-evidence-demo`, and `o1-netconfd-rs`). Multi-server fault benchmarks under a pre-registered decision rule show that no standardized mechanism succeeds across two independent C NETCONF stacks (`netopeer2/sysrepo` and `Clixon`), exposing an unstated token-validation rule in RFC 6241, 4/7 misattributions under read-back, and substantial closed-loop policy regret. In response, `o1-netconfd-rs` provides an extensible, memory-safe Rust O1/NETCONF architecture enforcing atomic commit-state transitions, tamper-evident session and transaction provenance, and standards-aligned O1/IETF telemetry—achieving zero misattributions across crash and network faults—anchoring a proposed IEEE RRSA provenance profile for O-RAN WG10/WG11, 3GPP SA5/SA3, ETSI ZSM, and IETF NMOP.

## Follow-on (after RRSA; not for this submission)

Working title: *The Chasm Is in the Management Plane: Change Provenance as a Precondition for Autonomous AI-RAN.* Next steps: (1) live RAN/Core integration (`yang-rs` + `NextgCoreLab/nextgcore` + `nextgsim`) to close `T4` service verification end-to-end, and (2) commercial O1 target validation.

## Short version (for the agenda, ~70 words)

O-RAN O1 and 3GPP MnS are state-centric, whereas AI-RAN agents and analytics require causal write provenance. Through an open-source benchmark and reference stack (`autonomous-ran-assurance`, `o1-evidence-demo`, and `o1-netconfd-rs`), this contribution demonstrates multi-server attribution failures across existing C NETCONF stacks (`netopeer2` and `Clixon`), quantifies downstream closed-loop impact, and introduces a memory-safe, crash-consistent Rust O1/NETCONF architecture achieving zero misattributions—anchoring a proposed IEEE RRSA provenance profile for O-RAN, 3GPP, ETSI ZSM, and IETF.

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
