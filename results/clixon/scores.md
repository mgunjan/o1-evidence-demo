| Test | Oracle | Truth | M1 read-back | M2 message-id/reply | M4a RFC6470 replay (username) | M4b RFC6470 replay (session-id) | M5a persist-id probe alone | M5b persist-id probe + read-back |
|---|---|---|---|---|---|---|---|---|
| T0 | UNLOCKED | MINE | I (UNKNOWN) | D (MINE) | I (UNKNOWN) | I (UNKNOWN) | N/A (UNMEASURED) | N/A (UNMEASURED) |
| T1 | UNLOCKED | MINE | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | D (MINE) | D (MINE) |
| T2 | UNLOCKED | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | X (MINE) | X (MINE) |
| T3a | LOCKED | ABSENT | D (ABSENT) | I (UNKNOWN) | D (ABSENT) | D (ABSENT) | X (MINE) | D (ABSENT) |
| T3b | UNLOCKED | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | X (MINE) | X (MINE) |
| T3c | UNLOCKED | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | X (MINE) | X (MINE) |
| T5 | UNLOCKED | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | I (UNKNOWN) | X (MINE) | X (MINE) |
| T6 | LOCKED | ABSENT | D (ABSENT) | I (UNKNOWN) | D (ABSENT) | D (ABSENT) | X (MINE) | D (ABSENT) |
| T4 | n/a | service objective | NOT DEMONSTRATED: needs live RAN + PM; part of the RRSA experiment | | | | | |

### Lost-reply fault totals (excluding T0 control; D=exact, P=partial, I=indeterminate, X=incorrect, U=unscorable)

| Mechanism | Exact (D) | Partial (P) | Indeterminate (I) | Incorrect (X) | Unscorable (U) | Unmeasured (N/A) | Scored N |
|---|---:|---:|---:|---:|---:|---:|---:|
| M1 read-back | 2/7 | 0 | 5 | 0 | 0 | 0 | 7 |
| M2 message-id/reply | 0/7 | 0 | 7 | 0 | 0 | 0 | 7 |
| M4a RFC6470 replay (username) | 2/7 | 0 | 5 | 0 | 0 | 0 | 7 |
| M4b RFC6470 replay (session-id) | 2/7 | 0 | 5 | 0 | 0 | 0 | 7 |
| M5a persist-id probe alone | 1/7 | 0 | 0 | 6 | 0 | 0 | 7 |
| M5b persist-id probe + read-back | 3/7 | 0 | 0 | 4 | 0 | 0 | 7 |
