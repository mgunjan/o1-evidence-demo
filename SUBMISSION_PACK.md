# RRSA Submission Pack

## Recommended Title (Option 1 — Applied Across Paper, Slides & Speaker Guide)

**From State Management to Causal Provenance: Verifying AI Agent Actions over O1, from O-RAN to AI-RAN**

*(Alternative Option 2 if you prefer strictly standards-flavoured wording without "Causal":*
***From State Management to Change Provenance: Test Cases for Agent-Driven O-RAN and AI-RAN Management***)*

Speaker line: **Milind Gunjan, Independent Researcher**. *(The current draft agenda lists "Amazon"; request the affiliation update below.)*

---

## Abstract (~205 words)

As the RAN moves toward GPU-accelerated AI-RAN, more writers act on the same managed objects across timescales: SMO rApps and agents over O1, xApps over E2, on-GPU schedulers, and platform controllers that restart network-function pods. After a lost or asynchronous response, an agent must know whether an observed configuration change was its own, and configuration read-back cannot tell it. O1 (`ETSI TS 104 043 V11`, §6.1.1) requires persistence across reset (`REQ-GNC-FUN-8`) while leaving NETCONF notifications and confirmed commit optional, `notifyMOIChanges` (`3GPP TS 28.532`) carries only a coarse source category, and 3GPP analytics and AI/ML management (`TS 28.104`, `TS 28.105`) consume change history without writer identity. This work tests whether existing mechanisms close this gap across seven lost-reply and restart fault cases under a version-pinned decision rule. On two independent open-source NETCONF servers (`netopeer2` and `Clixon`), no standardized mechanism identified the writer on both: `RFC 6470` change notifications succeeded where implemented (`7/7`) but are optional, and the servers diverged on unissued and post-restart `persist-id` handling under `RFC 6241`. A rule-based agent policy using read-back took wrong credit in four of seven cases; in a simulated energy-saving bandit loop, false credit raised policy-learning regret more than six-fold. An author-built, zero-`/dev/shm` Rust reference server (`o1-netconfd-rs`) shows that a session-bound profile achieves seven of seven across process restarts. This contribution asks IEEE RRSA to adopt the test cases and invite independent O-RAN O1 implementations to run them, with input to O-RAN WG10/WG11, 3GPP SA5, and IETF NETCONF/NMOP.

---

## Short Version (for the Workshop Agenda, ~75 words)

As O-RAN evolves toward multi-writer AI-RAN (`O-CU` / `O-DU`), configuration read-back over O1 cannot tell an agent whether an observed change after a lost reply or pod restart was its own. Across seven fault cases on two independent C NETCONF servers (`netopeer2` and `Clixon`), no standardized mechanism succeeded on both, causing 4/7 wrong-credit agent decisions and >6x simulated policy regret; an author-built Rust reference server (`o1-netconfd-rs`) demonstrates a session-bound `7/7` profile, framing an IEEE RRSA multi-vendor O1 interoperability experiment.

---

## Email to the Organizer (Ready to Send Today)

**To:** Ashutosh Dutta
**Subject:** RRSA Day 2 (2 Dec, 5:00 PM): title, abstract, and affiliation update for "TBD – Milind Gunjan"

> Hi Ashutosh,
>
> Thank you for the Day 2 slot at 5:00 PM on December 2. Here are my final title and abstract to replace the TBD entry:
>
> **Title:** From State Management to Causal Provenance: Verifying AI Agent Actions over O1, from O-RAN to AI-RAN
>
> **Abstract:**
> As the RAN moves toward GPU-accelerated AI-RAN, more writers act on the same managed objects across timescales: SMO rApps and agents over O1, xApps over E2, on-GPU schedulers, and platform controllers that restart network-function pods. After a lost or asynchronous response, an agent must know whether an observed configuration change was its own, and configuration read-back cannot tell it. O1 (ETSI TS 104 043 V11, §6.1.1) requires persistence across reset (REQ-GNC-FUN-8) while leaving NETCONF notifications and confirmed commit optional, notifyMOIChanges (3GPP TS 28.532) carries only a coarse source category, and 3GPP analytics and AI/ML management (TS 28.104, TS 28.105) consume change history without writer identity. This work tests whether existing mechanisms close this gap across seven lost-reply and restart fault cases under a version-pinned decision rule. On two independent open-source NETCONF servers (netopeer2 and Clixon), no standardized mechanism identified the writer on both: RFC 6470 change notifications succeeded where implemented (7/7) but are optional, and the servers diverged on unissued and post-restart persist-id handling under RFC 6241. A rule-based agent policy using read-back took wrong credit in four of seven cases; in a simulated energy-saving bandit loop, false credit raised policy-learning regret more than six-fold. An author-built, zero-/dev/shm Rust reference server (o1-netconfd-rs) shows that a session-bound profile achieves seven of seven across process restarts. This contribution asks IEEE RRSA to adopt the test cases and invite independent O-RAN O1 implementations to run them, with input to O-RAN WG10/WG11, 3GPP SA5, and IETF NETCONF/NMOP.
>
> Two quick requests:
> 1. Please update my affiliation from "Amazon" to **Independent Researcher** (this is independent research and does not represent my employer).
> 2. The schedule lists my slot as **5:00 PM – 5:30 PM** followed by an entry at **5:20 PM**—could you confirm whether my slot is 20 minutes (5:00–5:20 PM) or 30 minutes (5:00–5:30 PM)? I will pace the live demo accordingly.
>
> Best regards,
> Milind Gunjan

---

## Pinned Reproducible Revisions (Audited Suite)

- **Test Pack, Scorer & Paper:** `https://github.com/mgunjan/o1-evidence-demo` (`python3 recompute_tables.py --check`)
- **Rust Reference Server:** `https://github.com/mgunjan/o1-netconfd-rs` (commit `31760cf`, `23/23` `cargo test --locked` passing)
- **Cross-Layer CQR Service Assurance:** `https://github.com/mgunjan/autonomous-ran-assurance` (commit `683abc7`, `15/15` scenarios + CI passing)
- **Third-Party Baselines:** `netopeer2 f196f34` / `sysrepo 64d9a3a` and `Clixon 3dba587` / `cligen d0f96b3`
