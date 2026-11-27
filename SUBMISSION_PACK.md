# RRSA submission pack

## Title

**Write Provenance Over O1: Testing NETCONF Change Attribution Across Implementations for Autonomous AI-RAN**

Speaker line: **Milind Gunjan, Independent Researcher**. The agenda currently says "Amazon"; ask for it to be changed.

## Abstract (~195 words)

As radio access networks evolve from O-RAN toward AI-RAN, multiple authorized management service (MnS) consumers—SMO applications, SON functions, and autonomous agents—write to the same managed objects over the O1 interface. When a NETCONF reply is lost, configuration read-back (`get-config`) cannot distinguish a consumer's own committed edit from an identical edit by another writer, because both histories end in the same datastore state. Yet O1 (ETSI TS 104 043 V11.0.0, clause 6.1.1) leaves NETCONF notifications and confirmed commit optional, 3GPP `notifyMOIChanges` (TS 28.532) carries only an optional coarse `sourceIndicator`, and 3GPP analytics and AI/ML specifications (TS 28.104, TS 28.105) consume configuration-change history without writer identity. We introduce an observational-equivalence fault harness with a pre-registered (SHA-256-committed) standards decision rule, evaluated across eight O1 cell-unlock scenarios (lost replies, server restarts, shared credentials, and token misuse) on two independent open-source NETCONF servers: netopeer2/sysrepo and Clixon. No standardized mechanism identified the writer across both servers. On netopeer2, session-keyed RFC 6470/5277 replay achieved 7/7 correct agent decisions versus 3/7 for read-back (4 wrong credits), while username keying failed under shared credentials and RFC 6241 confirmed commit misattributed after restart rollback. Clixon omits RFC 6470 and accepted a confirming `<commit>` carrying a never-issued `persist-id`—an error case mandated by RFC 6241 §8.4.4.1 (`cancel-commit`) but unstated in §8.4.5.1 (`commit`). These open-source results are not O-RAN interoperability tests, but yield an RFC 6241 clarification candidate and an RRSA test pack for independent O1 implementations feeding O-RAN WG10 and 3GPP SA5.

## Follow-on (after RRSA; not for this submission)

Working title: *The Chasm Is in the Management Plane: Change Provenance as a Precondition for Autonomous AI-RAN.* It needs a new experiment first: inject misattribution into a CM-history dataset and measure how much a root-cause classifier degrades.

## Short version (for the agenda, ~65 words)

After a lost O1 NETCONF reply, can an autonomous SMO consumer tell its own cell change from another authorized writer's? Testing two independent open-source NETCONF servers (netopeer2 and Clixon) under a pre-registered decision rule, no standardized mechanism succeeded on both: read-back misattributed 4/7 cases, Clixon omits RFC 6470 and accepts unissued persist-IDs (RFC 6241 §8.4.5.1), and netopeer2 fails after restart. We propose an RRSA O1 source-identification test pack.

## Email to the organizer (draft; review before sending)

**To:** Ashutosh Dutta
**Subject:** RRSA Day 2 (2 Dec): title and abstract for the "TBD – Milind Gunjan" slot

> Hi Ashutosh,
>
> Thank you for the Day 2 slot. Here are my title and abstract, to replace the TBD entry:
>
> **Title:** Write Provenance Over O1: Testing NETCONF Change Attribution Across Implementations for Autonomous AI-RAN
>
> **Abstract:** [paste the abstract above]
>
> Two requests:
> 1. Please list my affiliation as **Independent Researcher**. This is independent work and doesn't represent my employer.
> 2. The agenda shows my talk and Venkata Ramanaiah Chinta's both at 4:40–5:00 PM. Could you confirm whether I have a full 20 minutes or a shared slot? I'll show a short live demo and plan its length around this.
>
> I'll bring a recorded backup of the demo in case of network issues.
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
