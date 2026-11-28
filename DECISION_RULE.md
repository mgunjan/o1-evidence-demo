# Decision Rule and Grading Contract (`v2.0`)

## Version Chronology and Provenance Scope

- **`v1.0` ([`DECISION_RULE_v1.md`](DECISION_RULE_v1.md), SHA-256 `493982120a5a8b03165b69a25e498cb6e97d655889598d7740fd7b8103a7cf19`):** Written for the initial single-implementation `netopeer2/sysrepo` prototype, where Rule 4 applied unconditionally, and subsequently used unchanged during the second-stack `Clixon` capture.
- **`v2.0` (this file):** Adopted after audit review (`mgunjan/o1-evidence-demo` Issues `#1`–`#10`) to formalize multi-implementation evaluation, separate partial ownership (`P`) from exact attribution (`D`), treat missing oracle reads as unscorable (`U`), and exclude unmeasured control probes (`N/A`) from mechanism denominators.
- **What the SHA-256 digest proves (and does not prove):** Printing and archiving the SHA-256 digest of this file binds each recorded run set (`evidence.json`) to the exact byte-for-byte rule text in git history. Because no external timestamped registry was used before the `netopeer2` and `Clixon` runs, the rule is **version-pinned and reproducible**, rather than externally pre-registered.

---

## The Question Each Mechanism Must Answer

After a lost or asynchronous reply on target object `NRCellDU[id='cell-1']/attributes/administrativeState`, the SMO asks:

> **"Is my target state (`UNLOCKED`) in effect on `cell-1`, and did my own operation cause it?"**

### Permitted Verdicts

| Verdict | Meaning |
|---|---|
| `MINE` | `cell-1` is `UNLOCKED`, and the SMO's own operation caused the transition. |
| `NOT_MINE` | `cell-1` is `UNLOCKED`, and another writer/session caused the transition. |
| `ABSENT` | `cell-1` is explicitly observed as not `UNLOCKED` (`LOCKED` or `SHUTTINGDOWN`). |
| `NOT_MINE_OR_ABSENT` | Partial ownership verdict (`M5a` rejected `persist-id` without `get-config` state read): rules out a pending commit for this token, but cannot separate `NOT_MINE` from `ABSENT`. |
| `UNKNOWN` | Available protocol evidence is insufficient, missing, or incomplete (e.g., lost reply without replay, missing capability, empty `<data/>` leaf, or replay stream ended before `<replayComplete/>`). |
| `UNMEASURED` | The mechanism's protocol probe was not executed in this scenario (e.g., `T0` acknowledged control in archived `v1.0` captures where `persist_probe` was not sent). |

---

## Strict 5-Outcome Grading Rules

Ground truth (`MINE`, `NOT_MINE`, `ABSENT`, or `UNAVAILABLE`) combines the harness's injected history with an independent out-of-band server read of `NRCellDU[id='cell-1']`.

1. **`U` (Unscorable — missing ground truth):** If the independent out-of-band oracle command fails, returns malformed XML, or lacks `NRCellDU[id='cell-1']/attributes/administrativeState`, ground truth is `UNAVAILABLE` and every mechanism receives **`U`**. Failed reads never default to `LOCKED`, and `U` cases are excluded from accuracy denominators while surfaced in every table.
2. **`N/A` (Unmeasured probe):** If a mechanism's probe was not executed (`UNMEASURED`), it is excluded from that mechanism's scored denominator `N` rather than credited with a synthetic pass.
3. **`D` (Exact attribution / Discriminated):** Exact verdict (`MINE`, `NOT_MINE`, `ABSENT`) equals ground truth.
4. **`P` (Partial ownership):** Verdict is `NOT_MINE_OR_ABSENT` and ground truth is `NOT_MINE` or `ABSENT`. Reported in its own column (`P`), never added to `D`.
5. **`I` (Indeterminate):** Verdict is `UNKNOWN` (including missing NETCONF `<data/>` leaves or replay streams lacking `<replayComplete/>`).
6. **`X` (Misattributed / Incorrect):** Verdict contradicts ground truth (including `MINE` when truth is `NOT_MINE`/`ABSENT`, or `NOT_MINE_OR_ABSENT` when truth is `MINE`).

---

## Mapping Multi-Implementation Evidence to Pre-Standards Actions

1. **Implementation / reuse guidance:** A standardized mechanism achieves `D` across all lost-reply fault scenarios (`0 X`, `0 U`) in **at least two independent O1/NETCONF implementations**.
2. **Standards clarification:** Two implementations diverge on the same test because normative clauses (`RFC 6241` §8.4.1, §8.4.4.1, §8.4.5.1, Appendix C; `RFC 6470` `changed-by`) leave room for differing interpretations (e.g., unissued `persist-id` when no confirmed commit is pending vs. mismatched active token vs. stale token after restart rollback).
3. **Interoperability / candidate profile experiment:** When open-source NETCONF baselines (`netopeer2/sysrepo` and `Clixon`) exhibit availability and token-handling gaps alongside documented operator need, the appropriate pre-standards step at IEEE RRSA is a **two-vendor O1 interoperability experiment** testing whether reconnecting SMOs can correlate persisted state (`O1 v11` §6.1.1 `REQ-GNC-FUN-8`) to the originating operation.
4. **No normative standards claim:** Results from a single implementation, from an author-built reference server (`o1-netconfd-rs`), or from synthetic closed-loop ML simulations (`ml_impact.py`) establish constructive feasibility or sensitivity bounds only—never a normative standards mandate.
