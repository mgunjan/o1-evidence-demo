# Decision rule (frozen before any test run)

The harness prints the SHA-256 of this file before running, so the rule is fixed in advance.

## The question each mechanism must answer

After a lost reply, the SMO asks: **"Is my unlock in effect, and did my own operation cause it?"**

Each mechanism gives one verdict:

| Verdict | Meaning |
|---|---|
| MINE | The unlock is in effect, and the SMO's own operation caused it. |
| NOT_MINE | The unlock is in effect, but another writer caused it. |
| ABSENT | The unlock is not in effect. |
| UNKNOWN | The mechanism cannot tell. |

## Scoring

Each verdict is compared with the ground truth. The ground truth comes from two sources: the history the harness injected, and a read of the running datastore made directly on the server, outside NETCONF.

- **D (discriminated):** the verdict matches the ground truth.
- **I (indeterminate):** the verdict is UNKNOWN.
- **X (misattributed):** the verdict contradicts the ground truth. This is the worst outcome.

## Mapping results to standards actions

1. **Reuse guidance.** A standardized mechanism scores D on T1, T2, T3 and T5 in **at least two independent implementations**, with zero X. Output: informative guidance on using that mechanism.
2. **Clarification.** Two conformant implementations behave differently on the same test because the normative text permits both readings. Output: a clarification request to the owning body.
3. **Consider a new requirement.** No standardized mechanism, mandatory or optional, scores D on T1–T3 in at least two implementations, *and* an operator documents the operational need. Output: a key issue in a study, not normative text.
4. **No standards claim.** The results come from a single implementation, from simulation, or from this reference demo alone.

**This demo runs one implementation (netopeer2/sysrepo), so rule 4 always applies to its results.** The demo shows how the method works and what to test. It does not establish a standards gap or show that a mechanism is sufficient.
