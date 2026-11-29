# RRSA Submission Pack

## Recommended Title (Option 1 — Applied Across Paper, Slides & Speaker Guide)

**From State Management to Causal Provenance: Verifying AI Agent Actions over O1, from O-RAN to AI-RAN**

*(Alternative Option 2 if you prefer strictly standards-flavoured wording without "Causal":*
***From State Management to Change Provenance: Test Cases for Agent-Driven O-RAN and AI-RAN Management***)*

Speaker line: **Milind Gunjan, Independent Researcher**. *(The current draft agenda lists "Amazon"; request the affiliation update below.)*

---

## Abstract (Final Submitted Version)

An AI agent that requests a cell unlock over O1 can lose the reply. When it reconnects and finds the cell unlocked, two histories fit the evidence: its own request succeeded, or another controller unlocked the cell. The correct recovery action depends on which history occurred. As AI-RAN brings management applications, radio controllers, and cloud platforms into the operation of the same cells, agents need evidence linking a configuration change to the operation that produced it, not just the resulting state.

O-RAN O1 v11 leaves NETCONF notifications and confirmed commit optional. In 3GPP change reporting, the `sourceIndicator` field identifies a category such as a management operation, which two different controllers can share. I tested whether existing NETCONF mechanisms could distinguish competing writes across seven lost-reply and restart cases on two independent open-source NETCONF stacks, using a published scoring rule that lets a mechanism report "unknown". No evaluated mechanism resolved every case on both stacks. Session-keyed notification replay distinguished the histories on one stack; the other lacked that capability in the tested build. The two stacks also responded differently to a confirming commit carrying an unissued token.

A rule-based agent relying on configuration read-back took credit for another controller's change in four of seven cases. Using replay evidence from an author-built Rust O1 reference server that records which session made each change, the agent selected the expected recovery action in all seven recorded cases. The open test cases and scoring rule give O1 implementers a common way to evaluate what an agent can establish after reconnecting, and a basis for input to O-RAN WG10/WG11 and 3GPP SA5.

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
> An AI agent that requests a cell unlock over O1 can lose the reply. When it reconnects and finds the cell unlocked, two histories fit the evidence: its own request succeeded, or another controller unlocked the cell. The correct recovery action depends on which history occurred. As AI-RAN brings management applications, radio controllers, and cloud platforms into the operation of the same cells, agents need evidence linking a configuration change to the operation that produced it, not just the resulting state.
>
> O-RAN O1 v11 leaves NETCONF notifications and confirmed commit optional. In 3GPP change reporting, the sourceIndicator field identifies a category such as a management operation, which two different controllers can share. I tested whether existing NETCONF mechanisms could distinguish competing writes across seven lost-reply and restart cases on two independent open-source NETCONF stacks, using a published scoring rule that lets a mechanism report "unknown". No evaluated mechanism resolved every case on both stacks. Session-keyed notification replay distinguished the histories on one stack; the other lacked that capability in the tested build. The two stacks also responded differently to a confirming commit carrying an unissued token.
>
> A rule-based agent relying on configuration read-back took credit for another controller's change in four of seven cases. Using replay evidence from an author-built Rust O1 reference server that records which session made each change, the agent selected the expected recovery action in all seven recorded cases. The open test cases and scoring rule give O1 implementers a common way to evaluate what an agent can establish after reconnecting, and a basis for input to O-RAN WG10/WG11 and 3GPP SA5.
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
- **Rust Reference Server:** `https://github.com/mgunjan/o1-netconfd-rs` (commit `578e091`, `32/32` `cargo test --locked` passing)
- **Cross-Layer CQR Service Assurance:** `https://github.com/mgunjan/autonomous-ran-assurance` (commit `fa13ebc`, `15/15` scenarios + CI passing)
- **Third-Party Baselines:** `netopeer2 f196f34` / `sysrepo 64d9a3a` and `Clixon 3dba587` / `cligen d0f96b3`
