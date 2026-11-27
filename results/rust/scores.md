| Test | Truth | M1 read-back | M2 message-id/reply | M4a RFC6470 replay (username) | M4b RFC6470 replay (session-id) | M5a persist-id probe alone | M5b persist-id probe + read-back |
|---|---|---|---|---|---|---|---|
| T0 | MINE | I (UNKNOWN) | D (MINE) | D (MINE) | D (MINE) | D (MINE) | D (MINE) |
| T1 | MINE | I (UNKNOWN) | I (UNKNOWN) | D (MINE) | D (MINE) | D (MINE) | D (MINE) |
| T2 | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | D (NOT_MINE) | D (NOT_MINE) | D (NOT_MINE_OR_ABSENT) | D (NOT_MINE) |
| T3a | ABSENT | D (ABSENT) | I (UNKNOWN) | D (ABSENT) | D (ABSENT) | D (NOT_MINE_OR_ABSENT) | D (ABSENT) |
| T3b | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | D (NOT_MINE) | D (NOT_MINE) | D (NOT_MINE_OR_ABSENT) | D (NOT_MINE) |
| T3c | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | D (NOT_MINE) | D (NOT_MINE) | D (NOT_MINE_OR_ABSENT) | D (NOT_MINE) |
| T5 | NOT_MINE | I (UNKNOWN) | I (UNKNOWN) | X (MINE) | D (NOT_MINE) | D (NOT_MINE_OR_ABSENT) | D (NOT_MINE) |
| T6 | ABSENT | D (ABSENT) | I (UNKNOWN) | D (ABSENT) | D (ABSENT) | D (NOT_MINE_OR_ABSENT) | D (ABSENT) |
| T4 | service objective | NOT DEMONSTRATED: needs RAN + PM; part of the RRSA ask | | | | | |
