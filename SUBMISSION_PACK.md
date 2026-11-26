# RRSA submission pack

## Title

**Identifying the Source of O1 Configuration Changes in Agent-Based 6G Management**

Speaker line: **Milind Gunjan, Independent Researcher**. The agenda currently says "Amazon"; ask for it to be changed.

## Abstract (about 190 words)

In O-RAN, the SMO manages network functions over O1 using the 3GPP Provisioning MnS. As management becomes agent-based, several MnS consumers (SMO applications, agents and other authorized managers) may modify the same managed objects. A consumer that loses a response must then determine whether an observed configuration change resulted from its own operation. O1 (ETSI TS 104 043 V11.0.0, clause 6.1.1) makes NETCONF notifications and confirmed commit optional, and the CM change notification notifyMOIChanges (3GPP TS 28.532) identifies the source of a change only through an optional, coarse sourceIndicator. This contribution examines whether existing IETF mechanisms can identify the source: RFC 6470 netconf-config-change with RFC 5277 replay, and RFC 6241 confirmed commit. In tests on an open-source NETCONF server (netopeer2), session-based RFC 6470 notifications identified the source in every case; username-based identification failed with shared credentials; and confirmed commit failed after a server restart. A rule-based consumer relying on read-back alone made the wrong decision in four of seven cases. Because management data analytics and AI/ML management (3GPP TS 28.104, TS 28.105) consume this change history without identifying the writer, we argue that source identification is a precondition for trustworthy AI-RAN automation. These results come from a single implementation. We propose RRSA test cases for source identification, to be validated on two independent O1 implementations, with input to O-RAN WG10 and 3GPP SA5.

## Follow-on (after RRSA; not for this submission)

Working title: *The Chasm Is in the Management Plane: Change Provenance as a Precondition for Autonomous AI-RAN.* It needs a new experiment first: inject misattribution into a CM-history dataset and measure how much a root-cause classifier degrades.

## Short version (for the agenda)

After a lost NETCONF reply, can an SMO agent tell its own O1 change from another writer's? On an open-source NETCONF server, read-back never could; session-keyed RFC 6470 change notifications always did; confirmed commit failed after a restart. We propose RRSA test cases for source identification, validated on two independent O1 implementations.

## Email to the organizer (draft; review before sending)

**To:** Ashutosh Dutta
**Subject:** RRSA Day 2 (2 Dec): title and abstract for the "TBD – Milind Gunjan" slot

> Hi Ashutosh,
>
> Thank you for the Day 2 slot. Here are my title and abstract, to replace the TBD entry:
>
> **Title:** Identifying the Source of O1 Configuration Changes in Agent-Based 6G Management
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
