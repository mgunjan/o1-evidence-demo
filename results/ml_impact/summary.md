# Synthetic AI-RAN Label-Noise & Closed-Loop Regret Sensitivity (`ml_impact.py`)

- **Inputs Verified Directly from Benchmark JSONs:** `results/evidence.json` (`netopeer2`), `results/clixon/evidence.json` (`Clixon`), and `results/rust/evidence.json` (`o1-netconfd-rs`).
- **Sampling & Seeds:** `1000` episodes × `20` seeds (`trial_seed = base_seed + p_index * 1000 + seed_index`, `base_seed=42`), uniform `1/7` fault weights across `T1, T2, T3a, T3b, T3c, T5, T6`, `50/50` C-stack mix.
- **Scope & Transfer Limits:** Synthetic contextual-bandit simulation parameterized by the archived 7-scenario verdict tables. Bounds sensitivity to false-credit label noise under stated reward and shock assumptions; does not measure live RF KPIs or commercial SMO policies.

## 1. Primary Isolation: Pure Learning / Attribution Regret (Remediation Effects Held Fixed)

| `p` | Agent / Provenance Regime | False-Credit Rate | Pure Policy-Learning Regret | Wrong-Arm Rate | MDA Attribution F1 | MDA Effect RMSE |
|---:|---|---:|---:|---:|---:|---:|
| 0% | `S1_readback` | 0.00% ± 0.00% | 6.8 ± 1.1 | 2.50% | 1.000 ± 0.000 | 0.054 |
| 0% | `S3_c_baseline` | 0.00% ± 0.00% | 6.8 ± 1.1 | 2.50% | 1.000 ± 0.000 | 0.054 |
| 0% | `S4_c_agree` | 0.00% ± 0.00% | 6.8 ± 1.1 | 2.50% | 1.000 ± 0.000 | 0.054 |
| 0% | `Rust_provenance` | 0.00% ± 0.00% | 6.8 ± 1.1 | 2.50% | 1.000 ± 0.000 | 0.054 |
| 5% | `S1_readback` | 2.83% ± 0.69% | 53.3 ± 126.1 | 9.35% | 0.958 ± 0.010 | 0.316 |
| 5% | `S3_c_baseline` | 1.77% ± 0.52% | 11.5 ± 11.4 | 5.06% | 0.978 ± 0.007 | 0.177 |
| 5% | `S4_c_agree` | 0.00% ± 0.00% | 6.9 ± 0.9 | 2.59% | 0.985 ± 0.005 | 0.052 |
| 5% | `Rust_provenance` | 0.00% ± 0.00% | 6.7 ± 0.6 | 2.46% | 1.000 ± 0.000 | 0.052 |
| 10% | `S1_readback` | 5.83% ± 0.79% | 85.4 ± 97.7 | 22.79% | 0.913 ± 0.012 | 0.491 |
| 10% | `S3_c_baseline` | 3.69% ± 0.74% | 38.8 ± 45.6 | 12.80% | 0.955 ± 0.010 | 0.384 |
| 10% | `S4_c_agree` | 0.00% ± 0.00% | 7.1 ± 1.1 | 2.61% | 0.969 ± 0.006 | 0.053 |
| 10% | `Rust_provenance` | 0.00% ± 0.00% | 7.2 ± 1.1 | 2.66% | 1.000 ± 0.000 | 0.053 |
| 20% | `S1_readback` | 11.24% ± 0.77% | 55.1 ± 88.8 | 18.18% | 0.835 ± 0.011 | 0.783 |
| 20% | `S3_c_baseline` | 7.02% ± 0.67% | 56.8 ± 85.3 | 18.12% | 0.915 ± 0.009 | 0.599 |
| 20% | `S4_c_agree` | 0.00% ± 0.00% | 7.9 ± 1.2 | 2.90% | 0.942 ± 0.007 | 0.047 |
| 20% | `Rust_provenance` | 0.00% ± 0.00% | 7.8 ± 1.9 | 2.86% | 1.000 ± 0.000 | 0.045 |
| 30% | `S1_readback` | 17.34% ± 1.68% | 70.9 ± 90.1 | 22.59% | 0.749 ± 0.023 | 1.101 |
| 30% | `S3_c_baseline` | 10.74% ± 1.10% | 68.4 ± 110.0 | 20.58% | 0.872 ± 0.013 | 0.881 |
| 30% | `S4_c_agree` | 0.00% ± 0.00% | 9.5 ± 1.8 | 3.46% | 0.911 ± 0.009 | 0.045 |
| 30% | `Rust_provenance` | 0.00% ± 0.00% | 9.1 ± 1.9 | 3.19% | 1.000 ± 0.000 | 0.046 |

## 2. Companion Ablation: Joint Learning + Assumed Conflict-Remediation Costs

| `p` | Agent / Provenance Regime | Joint Cumulative Regret | Escalation Rate |
|---:|---|---:|---:|
| 0% | `S1_readback` | 6.8 ± 1.1 | 0.00% |
| 0% | `S3_c_baseline` | 6.8 ± 1.1 | 0.00% |
| 0% | `S4_c_agree` | 6.8 ± 1.1 | 0.00% |
| 0% | `Rust_provenance` | 6.8 ± 1.1 | 0.00% |
| 5% | `S1_readback` | 128.0 ± 122.8 | 0.00% |
| 5% | `S3_c_baseline` | 63.1 ± 18.2 | 0.00% |
| 5% | `S4_c_agree` | 29.2 ± 4.8 | 2.08% |
| 5% | `Rust_provenance` | 19.0 ± 2.5 | 0.00% |
| 10% | `S1_readback` | 238.8 ± 96.4 | 0.00% |
| 10% | `S3_c_baseline` | 145.3 ± 50.5 | 0.00% |
| 10% | `S4_c_agree` | 53.5 ± 5.9 | 4.35% |
| 10% | `Rust_provenance` | 32.6 ± 3.4 | 0.00% |
| 20% | `S1_readback` | 350.7 ± 89.5 | 0.00% |
| 20% | `S3_c_baseline` | 259.1 ± 91.4 | 0.00% |
| 20% | `S4_c_agree` | 97.5 ± 7.0 | 8.46% |
| 20% | `Rust_provenance` | 56.4 ± 3.9 | 0.00% |
| 30% | `S1_readback` | 527.2 ± 92.6 | 0.00% |
| 30% | `S3_c_baseline` | 379.0 ± 108.4 | 0.00% |
| 30% | `S4_c_agree` | 146.4 ± 12.3 | 12.99% |
| 30% | `Rust_provenance` | 83.8 ± 7.2 | 0.00% |
