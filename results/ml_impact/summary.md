# AI-RAN Label-Noise & Closed-Loop Regret Experiment (`ml_impact.py`)

- **Setup:** Contextual UCB1 energy-saving cell sleep/wake bandit + 3GPP `TS 28.104` / `TS 28.105` MDA outcome-attribution estimator; `1000` episodes/trial × `20` Monte Carlo seeds (base seed `42`).
- **Empirical Grounding:** `50% netopeer2/sysrepo + 50% Clixon (from results/scores.md and results/clixon/scores.md)` vs. `o1-netconfd-rs (from results/rust/scores.md)`.

## Summary across Multi-Writer / Lost-Reply Collision Rates `p` (mean ± std)

| `p` | Provenance Regime | False-Credit Rate | Cumulative Policy Regret | MDA Attribution F1 |
|---:|---|---:|---:|---:|
| 0.00 | `S1_readback` | 0.0000 ± 0.0000 | 9.15 ± 0.79 | 1.0000 ± 0.0000 |
|  | `S3_c_baseline` | 0.0000 ± 0.0000 | 9.15 ± 0.79 | 1.0000 ± 0.0000 |
|  | `S4_c_agree` | 0.0000 ± 0.0000 | 9.15 ± 0.79 | 1.0000 ± 0.0000 |
|  | `Rust_provenance` | 0.0000 ± 0.0000 | 9.15 ± 0.79 | 1.0000 ± 0.0000 |
| 0.05 | `S1_readback` | 0.0284 ± 0.0069 | 79.15 ± 15.67 | 0.9577 ± 0.0102 |
|  | `S3_c_baseline` | 0.0177 ± 0.0052 | 57.34 ± 12.91 | 0.9781 ± 0.0070 |
|  | `S4_c_agree` | 0.0000 ± 0.0000 | 30.83 ± 4.83 | 0.9853 ± 0.0047 |
|  | `Rust_provenance` | 0.0000 ± 0.0000 | 21.01 ± 2.63 | 1.0000 ± 0.0000 |
| 0.10 | `S1_readback` | 0.0583 ± 0.0079 | 176.43 ± 47.83 | 0.9134 ± 0.0116 |
|  | `S3_c_baseline` | 0.0369 ± 0.0074 | 121.56 ± 45.78 | 0.9546 ± 0.0102 |
|  | `S4_c_agree` | 0.0000 ± 0.0000 | 53.89 ± 5.86 | 0.9695 ± 0.0065 |
|  | `Rust_provenance` | 0.0000 ± 0.0000 | 32.95 ± 3.06 | 1.0000 ± 0.0000 |
| 0.20 | `S1_readback` | 0.1124 ± 0.0077 | 294.10 ± 50.99 | 0.8349 ± 0.0111 |
|  | `S3_c_baseline` | 0.0702 ± 0.0067 | 211.43 ± 43.36 | 0.9152 ± 0.0092 |
|  | `S4_c_agree` | 0.0000 ± 0.0000 | 95.52 ± 6.70 | 0.9416 ± 0.0069 |
|  | `Rust_provenance` | 0.0000 ± 0.0000 | 54.63 ± 3.20 | 1.0000 ± 0.0000 |
| 0.30 | `S1_readback` | 0.1734 ± 0.0168 | 471.62 ± 75.19 | 0.7491 ± 0.0234 |
|  | `S3_c_baseline` | 0.1074 ± 0.0110 | 302.82 ± 54.30 | 0.8721 ± 0.0132 |
|  | `S4_c_agree` | 0.0000 ± 0.0000 | 141.38 ± 11.42 | 0.9107 ± 0.0088 |
|  | `Rust_provenance` | 0.0000 ± 0.0000 | 79.81 ± 6.43 | 1.0000 ± 0.0000 |

## Key Takeaways

1. **`S1_readback` (state read-back only):** Misattributes competing-writer `H2` (`T2`, `T3b`, `T5`) and rollback-reapply (`T3c`) episodes as `MINE`, poisoning both the bandit Q-table (driving high policy regret) and MDA outcome precision.
2. **`S3_c_baseline` (`persist-id` + read-back on C stacks):** Reduces misattribution relative to `S1_readback`, but post-restart stale-token acceptance (`T3c` on `netopeer2`) and unissued-token acceptance (`T2`, `T3b`, `T3c`, `T5` on `Clixon`) still inject label noise and elevated regret.
3. **`S4_c_agree` (dual-mechanism agreement on C stacks):** Eliminates false credit (`0.0000`) via safe escalation/abstention, preserving Q-table integrity while paying an escalation deferral regret and autonomous-attribution recall penalty.
4. **`Rust_provenance` (`o1-netconfd-rs`):** Achieves `0.0000 ± 0.0000` false-credit rate, `1.0000 ± 0.0000` MDA attribution F1, zero escalations, and minimal cumulative policy regret across all `p`.
