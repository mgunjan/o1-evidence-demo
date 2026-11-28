### Agent decisions after a lost reply (rule-based policy on recorded evidence)

| Strategy | T1 | T2 | T3a | T3b | T3c | T5 | T6 | Correct | Wrong credit | Missed conflict | Missed retry | Escalated | Unscorable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 read-back only | CREDIT | **CREDIT** (wrong credit) | RETRY | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | RETRY | 3/7 | 4 | 0 | 0 | 0 | 0 |
| S2 replay by session-id | CREDIT | **CREDIT** (wrong credit) | RETRY | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | RETRY | 3/7 | 4 | 0 | 0 | 0 | 0 |
| S3 persist-id + read-back | CREDIT | **CREDIT** (wrong credit) | RETRY | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | **CREDIT** (wrong credit) | RETRY | 3/7 | 4 | 0 | 0 | 0 | 0 |
| S4 replay AND persist-id must agree, else escalate | **ESCALATE** (escalated (safe)) | **ESCALATE** (escalated (safe)) | RETRY | **ESCALATE** (escalated (safe)) | **ESCALATE** (escalated (safe)) | **ESCALATE** (escalated (safe)) | RETRY | 2/7 | 0 | 0 | 0 | 5 | 0 |

Correct action per truth: MINE→CREDIT, NOT_MINE→ALERT, ABSENT→RETRY.
Deterministic rule-based policy on recorded protocol evidence; makes no normative standards claim (Rule 4).
