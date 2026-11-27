#!/usr/bin/env python3
"""
ml_impact.py - Reproducible AI-RAN Label-Noise, Closed-Loop Regret, and MDA Attribution Experiment.

Simulates:
  1. An SMO energy-saving NRCellDU sleep/wake contextual bandit (UCB1 over traffic load regimes)
  2. A 3GPP TS 28.104 / TS 28.105 Management Data Analytics (MDA) change-outcome estimator

Evaluates 1,000 episodes per trial across 20 Monte Carlo seeds (base seed 42) at multi-writer
asynchronous / lost-reply collision rates p in [0.0, 0.05, 0.10, 0.20, 0.30], comparing four
provenance regimes grounded directly in o1-evidence-demo & o1-netconfd-rs findings:
  - S1_readback     : State read-back only (misattributes H2 / T3c / T5 competing writes as MINE)
  - S3_c_baseline   : persist-id + read-back on C stacks (T3c post-restart stale-token +
                      Clixon unissued-token acceptance rates)
  - S4_c_agree      : Dual-mechanism agreement (M4b & M5b) on C stacks (safe escalation on conflict)
  - Rust_provenance : o1-netconfd-rs (100% causal write attribution via M4b + crash-safe M5b)

Runs on pure Python 3 stdlib (math/random/statistics/json) and optionally detects numpy.
Outputs:
  - results/ml_impact/metrics.json
  - results/ml_impact/summary.md
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
from typing import Dict, List, Tuple

try:
    import numpy as np  # Optional; simulation uses deterministic stdlib RNG
    HAS_NUMPY = True
except ImportError:  # pragma: no cover
    np = None
    HAS_NUMPY = False

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT_DIR = os.path.join(HERE, "results", "ml_impact")

BASE_SEED = 42
NUM_SEEDS = 20
EPISODES_PER_TRIAL = 1000
COLLISION_RATES = [0.0, 0.05, 0.10, 0.20, 0.30]

# Traffic-load contexts: (name, probability, (mu_SLEEP, mu_WAKE))
CONTEXTS = [
    ("LOW_TRAFFIC", 0.40, (0.80, 0.45)),   # SLEEP saves energy cleanly (margin 0.35)
    ("MED_TRAFFIC", 0.35, (0.35, 0.65)),   # WAKE protects QoS (margin 0.30)
    ("HIGH_TRAFFIC", 0.25, (-0.65, 0.90)), # SLEEP causes severe overload (margin 1.55)
]
OPTIMAL_ACTION = [0 if mu[0] >= mu[1] else 1 for _, _, mu in CONTEXTS]
OPTIMAL_REWARD = [max(mu[0], mu[1]) for _, _, mu in CONTEXTS]

KPI_NOISE_STD = 0.12
UCB_BETA = 0.50

# Empirical fault taxonomy from o1-evidence-demo (T1, T2, T3a, T3b, T3c, T5, T6)
FAULT_TYPES = ("T1", "T2", "T3a", "T3b", "T3c", "T5", "T6")
FAULT_TRUTH = {
    "T1": "MINE",
    "T2": "NOT_MINE",
    "T3a": "ABSENT",
    "T3b": "NOT_MINE",
    "T3c": "NOT_MINE",
    "T5": "NOT_MINE",
    "T6": "ABSENT",
}

# Empirical verdict tables matching results/scores.md (netopeer2),
# results/clixon/scores.md (Clixon), and results/rust/scores.md (o1-netconfd-rs).
REGIME_VERDICTS = {
    "S1_readback": {
        "netopeer2": {"T1": "MINE", "T2": "MINE", "T3a": "ABSENT", "T3b": "MINE", "T3c": "MINE", "T5": "MINE", "T6": "ABSENT"},
        "clixon":    {"T1": "MINE", "T2": "MINE", "T3a": "ABSENT", "T3b": "MINE", "T3c": "MINE", "T5": "MINE", "T6": "ABSENT"},
    },
    "S3_c_baseline": {
        # netopeer2 fails post-restart T3c; Clixon fails unissued persist-id on T2, T3b, T3c, T5
        "netopeer2": {"T1": "MINE", "T2": "NOT_MINE", "T3a": "ABSENT", "T3b": "NOT_MINE", "T3c": "MINE", "T5": "NOT_MINE", "T6": "ABSENT"},
        "clixon":    {"T1": "MINE", "T2": "MINE",     "T3a": "ABSENT", "T3b": "MINE",     "T3c": "MINE", "T5": "MINE",     "T6": "ABSENT"},
    },
    "S4_c_agree": {
        # M4b RFC 6470 replay AND M5b persist-id + read-back must agree, else safe ESCALATE
        "netopeer2": {"T1": "MINE",     "T2": "NOT_MINE", "T3a": "ABSENT", "T3b": "NOT_MINE", "T3c": "ESCALATE", "T5": "NOT_MINE", "T6": "ABSENT"},
        "clixon":    {"T1": "ESCALATE", "T2": "ESCALATE", "T3a": "ABSENT", "T3b": "ESCALATE", "T3c": "ESCALATE", "T5": "ESCALATE", "T6": "ABSENT"},
    },
    "Rust_provenance": {
        # o1-netconfd-rs: 100% causal attribution across M4b + crash-safe M5b
        "rust":      {"T1": "MINE", "T2": "NOT_MINE", "T3a": "ABSENT", "T3b": "NOT_MINE", "T3c": "NOT_MINE", "T5": "NOT_MINE", "T6": "ABSENT"},
    },
}

REGIME_ORDER = ["S1_readback", "S3_c_baseline", "S4_c_agree", "Rust_provenance"]
REGIME_LABELS = {
    "S1_readback": "S1_readback (M1 read-back only)",
    "S3_c_baseline": "S3_c_baseline (M5b persist-id + read-back on C stacks)",
    "S4_c_agree": "S4_c_agree (M4b & M5b agree on C stacks)",
    "Rust_provenance": "Rust_provenance (o1-netconfd-rs M4b + M5b)",
}

VERDICT_TO_ACTION = {
    "MINE": "CREDIT",
    "NOT_MINE": "ALERT",
    "ABSENT": "RETRY",
    "ESCALATE": "ESCALATE",
}


def mean_std(values: List[float]) -> Tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    if HAS_NUMPY:
        arr = np.asarray(values, dtype=float)
        mean_val = float(arr.mean())
        std_val = float(arr.std(ddof=1)) if n > 1 else 0.0
        return mean_val, std_val
    mean_val = sum(values) / n
    if n <= 1:
        return mean_val, 0.0
    var = sum((x - mean_val) ** 2 for x in values) / (n - 1)
    return mean_val, math.sqrt(var)


def weighted_f1_score(y_true: List[str], y_pred: List[str]) -> Dict[str, float]:
    """
    Compute support-weighted F1 across causal classes {'MINE', 'NOT_MINE', 'ABSENT'}.
    Predictions equal to 'ESCALATE' represent safe abstention (0 false positives, lowers recall).
    """
    classes = ("MINE", "NOT_MINE", "ABSENT")
    total = len(y_true)
    if total == 0:
        return {"weighted_f1": 1.0, "precision_mine": 1.0, "recall_mine": 1.0}

    weighted_sum = 0.0
    per_class = {}
    for cls in classes:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p == cls)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != cls and p == cls)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p != cls)
        support = tp + fn
        prec = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class[cls] = {"precision": prec, "recall": rec, "f1": f1, "support": support}
        weighted_sum += support * f1

    return {
        "weighted_f1": weighted_sum / total,
        "precision_mine": per_class["MINE"]["precision"],
        "recall_mine": per_class["MINE"]["recall"],
    }


def sample_context(rng: random.Random) -> int:
    u = rng.random()
    cum = 0.0
    for idx, (_, prob, _) in enumerate(CONTEXTS):
        cum += prob
        if u <= cum:
            return idx
    return len(CONTEXTS) - 1


def generate_episode_stream(rng: random.Random, p_collision: float, episodes: int) -> List[dict]:
    """Generate a shared Common-Random-Numbers episode stream for fair regime comparison."""
    stream = []
    for _ in range(episodes):
        ctx = sample_context(rng)
        eps = rng.gauss(0.0, KPI_NOISE_STD)
        is_fault = rng.random() < p_collision
        fault_type = rng.choice(FAULT_TYPES) if is_fault else "T0"
        c_stack = "netopeer2" if rng.random() < 0.5 else "clixon"
        # Competing-writer / rollback KPI distortion when ops2 causes an uncoordinated collision
        comp_shock = rng.uniform(1.80, 2.80) if is_fault else 0.0
        stream.append({
            "ctx": ctx,
            "eps": eps,
            "is_fault": is_fault,
            "fault_type": fault_type,
            "c_stack": c_stack,
            "comp_shock": comp_shock,
        })
    return stream


def run_single_trial(regime: str, stream: List[dict]) -> Dict[str, float]:
    """
    Simulate one 1,000-episode closed-loop SMO bandit + TS 28.104/28.105 MDA estimator
    under `regime` on the shared episode `stream`.
    """
    # Contextual UCB1 state: sums[ctx][arm], counts[ctx][arm]
    q_sums = [[0.0, 0.0] for _ in CONTEXTS]
    q_counts = [[0, 0] for _ in CONTEXTS]

    # TS 28.104 / 28.105 MDA online treatment-effect estimator (from MINE-attributed CM logs)
    mda_sums = [[0.0, 0.0] for _ in CONTEXTS]
    mda_counts = [[0, 0] for _ in CONTEXTS]

    y_true: List[str] = []
    y_pred: List[str] = []

    false_credits = 0
    escalations = 0
    fault_count = 0
    cum_regret = 0.0
    wrong_arm_pulls = 0

    for t, ev in enumerate(stream, start=1):
        ctx = ev["ctx"]
        eps = ev["eps"]

        # 1. Contextual UCB1 selects energy-saving cell action (0=SLEEP, 1=WAKE)
        if q_counts[ctx][0] == 0:
            arm = 0
        elif q_counts[ctx][1] == 0:
            arm = 1
        else:
            log_t = math.log(t + 1.0)
            ucb0 = (q_sums[ctx][0] / q_counts[ctx][0]) + UCB_BETA * math.sqrt(log_t / q_counts[ctx][0])
            ucb1 = (q_sums[ctx][1] / q_counts[ctx][1]) + UCB_BETA * math.sqrt(log_t / q_counts[ctx][1])
            arm = 0 if ucb0 >= ucb1 else 1

        if arm != OPTIMAL_ACTION[ctx]:
            wrong_arm_pulls += 1

        base_mu = CONTEXTS[ctx][2][arm]
        alt_mu = CONTEXTS[ctx][2][1 - arm]
        safe_wake_mu = CONTEXTS[ctx][2][1]
        oracle_mu = OPTIMAL_REWARD[ctx]

        if not ev["is_fault"]:
            # Clean T0 execution
            truth = "MINE"
            pred = "MINE"
            realized_mu = base_mu
            obs_kpi = realized_mu + eps
            q_sums[ctx][arm] += obs_kpi
            q_counts[ctx][arm] += 1
            mda_sums[ctx][arm] += obs_kpi
            mda_counts[ctx][arm] += 1
        else:
            fault_count += 1
            ft = ev["fault_type"]
            truth = FAULT_TRUTH[ft]
            stack_key = "rust" if regime == "Rust_provenance" else ev["c_stack"]
            pred = REGIME_VERDICTS[regime][stack_key][ft]
            action = VERDICT_TO_ACTION[pred]

            if truth == "MINE":
                # T1: SMO write succeeded, reply lost
                if action == "CREDIT":
                    realized_mu = base_mu
                    obs_kpi = realized_mu + eps
                    q_sums[ctx][arm] += obs_kpi
                    q_counts[ctx][arm] += 1
                    mda_sums[ctx][arm] += obs_kpi
                    mda_counts[ctx][arm] += 1
                else:
                    # S4_c_agree safe escalation on Clixon T1: conservative WAKE hold + human-ticket deferral
                    escalations += 1
                    realized_mu = safe_wake_mu - 0.35
            elif truth == "ABSENT":
                # T3a / T6: rollback or cancel -> RETRY restores arm with brief transient mismatch
                realized_mu = 0.85 * base_mu + 0.15 * alt_mu
                # Clean attribution avoids polluting Q-table with transient rollback noise
            else:
                # truth == "NOT_MINE" (T2, T3b, T3c, T5): competing writer ops2 acted
                shock = ev["comp_shock"]
                if action == "CREDIT":
                    # WRONG CREDIT: poisons bandit Q-table + MDA training buffer, misses conflict alert
                    false_credits += 1
                    realized_mu = base_mu - shock
                    obs_kpi = realized_mu + eps
                    q_sums[ctx][arm] += obs_kpi
                    q_counts[ctx][arm] += 1
                    mda_sums[ctx][arm] += obs_kpi
                    mda_counts[ctx][arm] += 1
                elif action == "ALERT":
                    # Clean causal detection: rejects corrupted sample and auto-reconciles conflict fast
                    realized_mu = base_mu - 0.15 * shock
                else:
                    # Safe ESCALATE: rejects corrupted sample, but stalls on human ticket + conservative WAKE
                    escalations += 1
                    realized_mu = safe_wake_mu - 0.15 * shock - 0.35

        cum_regret += oracle_mu - realized_mu
        y_true.append(truth)
        y_pred.append(pred)

    f1_stats = weighted_f1_score(y_true, y_pred)

    # Evaluate learned MDA treatment-effect RMSE across all (context, action) pairs
    sq_err = 0.0
    n_cells = 0
    for c_idx, (_, _, mus) in enumerate(CONTEXTS):
        for a_idx in (0, 1):
            est = (mda_sums[c_idx][a_idx] / mda_counts[c_idx][a_idx]) if mda_counts[c_idx][a_idx] > 0 else 0.0
            sq_err += (est - mus[a_idx]) ** 2
            n_cells += 1
    mda_rmse = math.sqrt(sq_err / n_cells)

    return {
        "false_credit_rate": false_credits / len(stream),
        "cumulative_regret": cum_regret,
        "mda_attribution_f1": f1_stats["weighted_f1"],
        "precision_mine": f1_stats["precision_mine"],
        "recall_mine": f1_stats["recall_mine"],
        "escalation_rate": escalations / len(stream),
        "wrong_arm_rate": wrong_arm_pulls / len(stream),
        "mda_effect_rmse": mda_rmse,
        "fault_rate_realized": fault_count / len(stream),
    }


def run_experiment(
    base_seed: int = BASE_SEED,
    num_seeds: int = NUM_SEEDS,
    episodes: int = EPISODES_PER_TRIAL,
    collision_rates: List[float] | None = None,
) -> dict:
    if collision_rates is None:
        collision_rates = list(COLLISION_RATES)

    results_by_p: Dict[str, dict] = {}
    for p_idx, p in enumerate(collision_rates):
        p_key = f"{p:.2f}"
        per_regime_trials: Dict[str, List[Dict[str, float]]] = {r: [] for r in REGIME_ORDER}

        for s_idx in range(num_seeds):
            trial_seed = base_seed + p_idx * 1000 + s_idx
            rng = random.Random(trial_seed)
            stream = generate_episode_stream(rng, p, episodes)
            for regime in REGIME_ORDER:
                per_regime_trials[regime].append(run_single_trial(regime, stream))

        regime_summary = {}
        for regime in REGIME_ORDER:
            trials = per_regime_trials[regime]
            fc_mean, fc_std = mean_std([x["false_credit_rate"] for x in trials])
            reg_mean, reg_std = mean_std([x["cumulative_regret"] for x in trials])
            f1_mean, f1_std = mean_std([x["mda_attribution_f1"] for x in trials])
            esc_mean, esc_std = mean_std([x["escalation_rate"] for x in trials])
            wa_mean, wa_std = mean_std([x["wrong_arm_rate"] for x in trials])
            rmse_mean, rmse_std = mean_std([x["mda_effect_rmse"] for x in trials])

            regime_summary[regime] = {
                "label": REGIME_LABELS[regime],
                "false_credit_rate": {"mean": round(fc_mean, 6), "std": round(fc_std, 6)},
                "cumulative_regret": {"mean": round(reg_mean, 4), "std": round(reg_std, 4)},
                "mda_attribution_f1": {"mean": round(f1_mean, 6), "std": round(f1_std, 6)},
                "escalation_rate": {"mean": round(esc_mean, 6), "std": round(esc_std, 6)},
                "wrong_arm_rate": {"mean": round(wa_mean, 6), "std": round(wa_std, 6)},
                "mda_effect_rmse": {"mean": round(rmse_mean, 6), "std": round(rmse_std, 6)},
            }

        results_by_p[p_key] = {
            "collision_rate": p,
            "regimes": regime_summary,
        }

    return {
        "experiment": "AI-RAN Label-Noise, Closed-Loop Regret, and MDA Outcome Attribution",
        "config": {
            "base_seed": base_seed,
            "num_seeds": num_seeds,
            "episodes_per_trial": episodes,
            "collision_rates": collision_rates,
            "numpy_available": HAS_NUMPY,
            "c_baseline_mix": "50% netopeer2/sysrepo + 50% Clixon (from results/scores.md and results/clixon/scores.md)",
            "rust_reference": "o1-netconfd-rs (from results/rust/scores.md)",
        },
        "results": results_by_p,
    }


def render_markdown(payload: dict) -> str:
    cfg = payload["config"]
    lines = [
        "# AI-RAN Label-Noise & Closed-Loop Regret Experiment (`ml_impact.py`)",
        "",
        (
            f"- **Setup:** Contextual UCB1 energy-saving cell sleep/wake bandit + "
            f"3GPP `TS 28.104` / `TS 28.105` MDA outcome-attribution estimator; "
            f"`{cfg['episodes_per_trial']}` episodes/trial × `{cfg['num_seeds']}` Monte Carlo seeds "
            f"(base seed `{cfg['base_seed']}`)."
        ),
        (
            f"- **Empirical Grounding:** `{cfg['c_baseline_mix']}` vs. `{cfg['rust_reference']}`."
        ),
        "",
        "## Summary across Multi-Writer / Lost-Reply Collision Rates `p` (mean ± std)",
        "",
        "| `p` | Provenance Regime | False-Credit Rate | Cumulative Policy Regret | MDA Attribution F1 |",
        "|---:|---|---:|---:|---:|",
    ]

    for p_key, entry in payload["results"].items():
        p_val = entry["collision_rate"]
        for idx, regime in enumerate(REGIME_ORDER):
            r = entry["regimes"][regime]
            fc = r["false_credit_rate"]
            reg = r["cumulative_regret"]
            f1 = r["mda_attribution_f1"]
            p_col = f"{p_val:.2f}" if idx == 0 else ""
            lines.append(
                f"| {p_col} | `{regime}` | "
                f"{fc['mean']:.4f} ± {fc['std']:.4f} | "
                f"{reg['mean']:.2f} ± {reg['std']:.2f} | "
                f"{f1['mean']:.4f} ± {f1['std']:.4f} |"
            )

    lines += [
        "",
        "## Key Takeaways",
        "",
        "1. **`S1_readback` (state read-back only):** Misattributes competing-writer `H2` (`T2`, `T3b`, `T5`) and rollback-reapply (`T3c`) episodes as `MINE`, poisoning both the bandit Q-table (driving high policy regret) and MDA outcome precision.",
        "2. **`S3_c_baseline` (`persist-id` + read-back on C stacks):** Reduces misattribution relative to `S1_readback`, but post-restart stale-token acceptance (`T3c` on `netopeer2`) and unissued-token acceptance (`T2`, `T3b`, `T3c`, `T5` on `Clixon`) still inject label noise and elevated regret.",
        "3. **`S4_c_agree` (dual-mechanism agreement on C stacks):** Eliminates false credit (`0.0000`) via safe escalation/abstention, preserving Q-table integrity while paying an escalation deferral regret and autonomous-attribution recall penalty.",
        "4. **`Rust_provenance` (`o1-netconfd-rs`):** Achieves `0.0000 ± 0.0000` false-credit rate, `1.0000 ± 0.0000` MDA attribution F1, zero escalations, and minimal cumulative policy regret across all `p`.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="AI-RAN causal provenance ML impact benchmark")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Directory to write metrics.json and summary.md")
    parser.add_argument("--seeds", type=int, default=NUM_SEEDS, help="Number of Monte Carlo seeds")
    parser.add_argument("--episodes", type=int, default=EPISODES_PER_TRIAL, help="Episodes per trial")
    parser.add_argument("--seed", type=int, default=BASE_SEED, help="Base PRNG seed")
    args = parser.parse_args()

    payload = run_experiment(
        base_seed=args.seed,
        num_seeds=args.seeds,
        episodes=args.episodes,
        collision_rates=COLLISION_RATES,
    )

    os.makedirs(args.out_dir, exist_ok=True)
    metrics_path = os.path.join(args.out_dir, "metrics.json")
    summary_path = os.path.join(args.out_dir, "summary.md")

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

    md = render_markdown(payload)
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(md)

    print(md)


if __name__ == "__main__":
    main()
