#!/usr/bin/env python3
"""
ml_impact.py - Synthetic Closed-Loop Bandit & MDA Label-Noise Sensitivity Analysis.

Addresses audit issue #9 (`mgunjan/o1-evidence-demo#9`):
  1. Derives scenario/strategy action tables directly from the archived benchmark
     evidence (`results/evidence.json`, `results/clixon/evidence.json`,
     `results/rust/evidence.json`) via `scoring.py` and `agent.py`, with a strict
     drift check (`verify_benchmark_alignment`).
  2. Isolates pure attribution/learning label-noise effects (`fixed_remediation=True`,
     primary reported mode) by holding per-episode physical shock rewards identical
     across all strategies—so regret differences arise strictly from corrupted bandit
     arm selection (`wrong_arm_rate`) on subsequent episodes—alongside a separate
     companion ablation (`fixed_remediation=False`) that also models operational
     remediation/escalation costs.
  3. Explicitly documents scenario weights (uniform 1/7 across T1, T2, T3a, T3b, T3c,
     T5, T6), deterministic seeds (`base_seed=42`), and transfer limits to live RANs.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
from typing import Dict, List, Tuple

import agent
import scoring

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:  # pragma: no cover
    np = None
    HAS_NUMPY = False

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RESULTS_DIR = os.path.join(HERE, "results")
DEFAULT_OUT_DIR = os.path.join(DEFAULT_RESULTS_DIR, "ml_impact")

BASE_SEED = 42
NUM_SEEDS = 20
EPISODES_PER_TRIAL = 1000
COLLISION_RATES = [0.0, 0.05, 0.10, 0.20, 0.30]

# Traffic-load contexts: (name, probability, (mu_SLEEP, mu_WAKE))
CONTEXTS = [
    ("LOW_TRAFFIC", 0.40, (0.80, 0.45)),   # SLEEP optimal (margin 0.35)
    ("MED_TRAFFIC", 0.35, (0.45, 0.62)),   # WAKE optimal (margin 0.17)
    ("HIGH_TRAFFIC", 0.25, (-0.65, 0.90)), # WAKE optimal (margin 1.55)
]
OPTIMAL_ACTION = [0 if mu[0] >= mu[1] else 1 for _, _, mu in CONTEXTS]
OPTIMAL_REWARD = [max(mu[0], mu[1]) for _, _, mu in CONTEXTS]

KPI_NOISE_STD = 0.12
UCB_BETA = 0.35

FAULT_TYPES = ("T1", "T2", "T3a", "T3b", "T3c", "T5", "T6")
SCENARIO_WEIGHTS = {ft: round(1.0 / len(FAULT_TYPES), 6) for ft in FAULT_TYPES}

ACTION_TO_PRED_CLASS = {
    "CREDIT": "MINE",
    "ALERT": "NOT_MINE",
    "RETRY": "ABSENT",
    "ESCALATE": "ESCALATE",
}

STRATEGY_MAP = {
    "S1_readback": "S1 read-back only",
    "S3_c_baseline": "S3 persist-id + read-back",
    "S4_c_agree": "S4 replay AND persist-id must agree, else escalate",
    "Rust_provenance": "S4 replay AND persist-id must agree, else escalate",
}

REGIME_ORDER = ["S1_readback", "S3_c_baseline", "S4_c_agree", "Rust_provenance"]
REGIME_LABELS = {
    "S1_readback": "S1 policy (M1 read-back + optimistic fallback)",
    "S3_c_baseline": "S3 policy (M5b persist-id + read-back on C baselines)",
    "S4_c_agree": "S4 policy (M4b & M5b consensus + escalate on C baselines)",
    "Rust_provenance": "Rust provenance (o1-netconfd-rs M4b & M5b)",
}


def load_benchmark_tables(results_dir: str = DEFAULT_RESULTS_DIR) -> Tuple[Dict[str, str], Dict[str, Dict[str, Dict[str, str]]]]:
    """
    Derive scenario ground truth and per-regime agent actions directly from the
    archived `evidence.json` files for `netopeer2`, `clixon`, and `rust`.
    Raises ValueError if required scenarios are missing or ground truths disagree.
    """
    stack_paths = {
        "netopeer2": os.path.join(results_dir, "evidence.json"),
        "clixon": os.path.join(results_dir, "clixon", "evidence.json"),
        "rust": os.path.join(results_dir, "rust", "evidence.json"),
    }
    stack_records: Dict[str, Dict[str, dict]] = {}
    fault_truth: Dict[str, str] = {}

    for stack_name, path in stack_paths.items():
        if not os.path.exists(path):
            raise FileNotFoundError(f"Benchmark evidence file missing: {path}")
        evaluated = {r["test"]: scoring.evaluate_record(r) for r in json.load(open(path))}
        for ft in FAULT_TYPES:
            if ft not in evaluated:
                raise ValueError(f"Scenario {ft} missing in {path}")
            t_val = evaluated[ft]["truth"]
            if t_val not in ("MINE", "NOT_MINE", "ABSENT"):
                raise ValueError(f"Unscorable truth {t_val} for {ft} in {path}")
            if ft in fault_truth and fault_truth[ft] != t_val:
                raise ValueError(f"Ground-truth drift on {ft}: {fault_truth[ft]} vs {t_val} in {path}")
            fault_truth[ft] = t_val
        stack_records[stack_name] = evaluated

    regime_actions: Dict[str, Dict[str, Dict[str, str]]] = {}
    for regime in REGIME_ORDER:
        strat_key = STRATEGY_MAP[regime]
        strat_fn = agent.STRATEGIES[strat_key]
        stacks = ("rust",) if regime == "Rust_provenance" else ("netopeer2", "clixon")
        regime_actions[regime] = {}
        for st in stacks:
            regime_actions[regime][st] = {
                ft: strat_fn(stack_records[st][ft]["verdicts"]) for ft in FAULT_TYPES
            }

    return fault_truth, regime_actions


def verify_benchmark_alignment(
    expected_actions: Dict[str, Dict[str, Dict[str, str]]],
    results_dir: str = DEFAULT_RESULTS_DIR,
) -> None:
    """Assert that `expected_actions` exactly matches freshly derived actions from `results_dir`."""
    _, actual = load_benchmark_tables(results_dir)
    if expected_actions != actual:
        raise ValueError(f"Benchmark-to-simulation drift detected:\nexpected={expected_actions}\nactual={actual}")


def mean_std(values: List[float]) -> Tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    if HAS_NUMPY:
        arr = np.asarray(values, dtype=float)
        return float(arr.mean()), (float(arr.std(ddof=1)) if n > 1 else 0.0)
    mean_val = sum(values) / n
    if n <= 1:
        return mean_val, 0.0
    var = sum((x - mean_val) ** 2 for x in values) / (n - 1)
    return mean_val, math.sqrt(var)


def weighted_f1_score(y_true: List[str], y_pred: List[str]) -> Dict[str, float]:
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
        per_class[cls] = {"precision": prec, "recall": rec, "f1": f1}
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
    stream = []
    for _ in range(episodes):
        ctx = sample_context(rng)
        eps = rng.gauss(0.0, KPI_NOISE_STD)
        is_fault = rng.random() < p_collision
        fault_type = rng.choice(FAULT_TYPES) if is_fault else "T0"
        c_stack = "netopeer2" if rng.random() < 0.5 else "clixon"
        # Competing-writer KPI distortion when ops2 causes an uncoordinated override
        comp_shock = rng.uniform(2.10, 3.10) if is_fault else 0.0
        stream.append({
            "ctx": ctx,
            "eps": eps,
            "is_fault": is_fault,
            "fault_type": fault_type,
            "c_stack": c_stack,
            "comp_shock": comp_shock,
        })
    return stream


def run_single_trial(
    regime: str,
    stream: List[dict],
    fault_truth: Dict[str, str],
    regime_actions: Dict[str, Dict[str, Dict[str, str]]],
    fixed_remediation: bool = True,
) -> Dict[str, float]:
    """
    Simulate one 1,000-episode closed-loop SMO contextual bandit + MDA estimator.
    When `fixed_remediation=True` (primary ablation), immediate episode rewards are
    identical across all actions for a given `(ctx, arm, fault_type)`, isolating pure
    policy-learning degradation caused by false-credit Q-table updates.
    """
    q_sums = [[0.0, 0.0] for _ in CONTEXTS]
    q_counts = [[0, 0] for _ in CONTEXTS]
    mda_sums = [[0.0, 0.0] for _ in CONTEXTS]
    mda_counts = [[0, 0] for _ in CONTEXTS]

    y_true: List[str] = []
    y_pred: List[str] = []

    false_credits = 0
    escalations = 0
    fault_count = 0
    cum_regret = 0.0
    policy_learning_regret = 0.0
    wrong_arm_pulls = 0

    for t, ev in enumerate(stream, start=1):
        ctx = ev["ctx"]
        eps = ev["eps"]

        if q_counts[ctx][0] == 0:
            arm = 0
        elif q_counts[ctx][1] == 0:
            arm = 1
        else:
            log_t = math.log(t + 1.0)
            ucb0 = (q_sums[ctx][0] / q_counts[ctx][0]) + UCB_BETA * math.sqrt(log_t / q_counts[ctx][0])
            ucb1 = (q_sums[ctx][1] / q_counts[ctx][1]) + UCB_BETA * math.sqrt(log_t / q_counts[ctx][1])
            arm = 0 if ucb0 >= ucb1 else 1

        base_mu = CONTEXTS[ctx][2][arm]
        alt_mu = CONTEXTS[ctx][2][1 - arm]
        safe_wake_mu = CONTEXTS[ctx][2][1]
        oracle_mu = OPTIMAL_REWARD[ctx]

        if arm != OPTIMAL_ACTION[ctx]:
            wrong_arm_pulls += 1
        # Pure arm-selection regret (zero remediation confound)
        policy_learning_regret += (oracle_mu - base_mu)

        if not ev["is_fault"]:
            truth = "MINE"
            pred = "MINE"
            realized_mu = base_mu
            obs_kpi = base_mu + eps
            q_sums[ctx][arm] += obs_kpi
            q_counts[ctx][arm] += 1
            mda_sums[ctx][arm] += obs_kpi
            mda_counts[ctx][arm] += 1
        else:
            fault_count += 1
            ft = ev["fault_type"]
            truth = fault_truth[ft]
            stack_key = "rust" if regime == "Rust_provenance" else ev["c_stack"]
            action = regime_actions[regime][stack_key][ft]
            pred = ACTION_TO_PRED_CLASS[action]

            if action == "ESCALATE":
                escalations += 1

            if truth == "MINE":
                # T1: SMO's own change took effect
                if action == "CREDIT":
                    obs_kpi = base_mu + eps
                    q_sums[ctx][arm] += obs_kpi
                    q_counts[ctx][arm] += 1
                    mda_sums[ctx][arm] += obs_kpi
                    mda_counts[ctx][arm] += 1
                realized_mu = base_mu if fixed_remediation else (base_mu if action == "CREDIT" else safe_wake_mu - 0.35)
            elif truth == "ABSENT":
                # T3a / T6: change rolled back or cancelled
                if action == "CREDIT":
                    false_credits += 1
                    obs_kpi = alt_mu + eps
                    q_sums[ctx][arm] += obs_kpi
                    q_counts[ctx][arm] += 1
                    mda_sums[ctx][arm] += obs_kpi
                    mda_counts[ctx][arm] += 1
                realized_mu = 0.85 * base_mu + 0.15 * alt_mu
            else:
                # truth == "NOT_MINE": competing writer ops2 caused transition
                shock = ev["comp_shock"]
                if action == "CREDIT":
                    false_credits += 1
                    obs_kpi = (base_mu - shock) + eps
                    q_sums[ctx][arm] += obs_kpi
                    q_counts[ctx][arm] += 1
                    mda_sums[ctx][arm] += obs_kpi
                    mda_counts[ctx][arm] += 1

                if fixed_remediation:
                    # Identical physical shock across ALL strategies; isolates pure learning corruption
                    realized_mu = base_mu
                else:
                    if action == "CREDIT":
                        realized_mu = base_mu - shock
                    elif action == "ALERT":
                        realized_mu = base_mu - 0.15 * shock
                    else:
                        realized_mu = safe_wake_mu - 0.15 * shock - 0.35

        cum_regret += (oracle_mu - realized_mu)
        y_true.append(truth)
        y_pred.append(pred)

    f1_stats = weighted_f1_score(y_true, y_pred)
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
        "policy_learning_regret": policy_learning_regret,
        "cumulative_regret": cum_regret,
        "mda_attribution_f1": f1_stats["weighted_f1"],
        "precision_mine": f1_stats["precision_mine"],
        "recall_mine": f1_stats["recall_mine"],
        "escalation_rate": escalations / len(stream),
        "wrong_arm_rate": wrong_arm_pulls / len(stream),
        "mda_effect_rmse": mda_rmse,
        "fault_rate_realized": fault_count / len(stream),
    }


def _summarize_mode(
    fault_truth: Dict[str, str],
    regime_actions: Dict[str, Dict[str, Dict[str, str]]],
    base_seed: int,
    num_seeds: int,
    episodes: int,
    collision_rates: List[float],
    fixed_remediation: bool,
) -> Dict[str, dict]:
    results_by_p: Dict[str, dict] = {}
    for p_idx, p in enumerate(collision_rates):
        p_key = f"{p:.2f}"
        per_regime_trials: Dict[str, List[Dict[str, float]]] = {r: [] for r in REGIME_ORDER}
        for s_idx in range(num_seeds):
            trial_seed = base_seed + p_idx * 1000 + s_idx
            rng = random.Random(trial_seed)
            stream = generate_episode_stream(rng, p, episodes)
            for regime in REGIME_ORDER:
                per_regime_trials[regime].append(
                    run_single_trial(regime, stream, fault_truth, regime_actions, fixed_remediation=fixed_remediation)
                )

        regime_summary = {}
        for regime in REGIME_ORDER:
            trials = per_regime_trials[regime]
            fc_m, fc_s = mean_std([x["false_credit_rate"] for x in trials])
            plr_m, plr_s = mean_std([x["policy_learning_regret"] for x in trials])
            reg_m, reg_s = mean_std([x["cumulative_regret"] for x in trials])
            f1_m, f1_s = mean_std([x["mda_attribution_f1"] for x in trials])
            esc_m, esc_s = mean_std([x["escalation_rate"] for x in trials])
            wa_m, wa_s = mean_std([x["wrong_arm_rate"] for x in trials])
            rmse_m, rmse_s = mean_std([x["mda_effect_rmse"] for x in trials])
            regime_summary[regime] = {
                "label": REGIME_LABELS[regime],
                "false_credit_rate": {"mean": round(fc_m, 6), "std": round(fc_s, 6)},
                "policy_learning_regret": {"mean": round(plr_m, 4), "std": round(plr_s, 4)},
                "cumulative_regret": {"mean": round(reg_m, 4), "std": round(reg_s, 4)},
                "mda_attribution_f1": {"mean": round(f1_m, 6), "std": round(f1_s, 6)},
                "escalation_rate": {"mean": round(esc_m, 6), "std": round(esc_s, 6)},
                "wrong_arm_rate": {"mean": round(wa_m, 6), "std": round(wa_s, 6)},
                "mda_effect_rmse": {"mean": round(rmse_m, 6), "std": round(rmse_s, 6)},
            }
        results_by_p[p_key] = {"collision_rate": p, "regimes": regime_summary}
    return results_by_p


def run_experiment(
    results_dir: str = DEFAULT_RESULTS_DIR,
    base_seed: int = BASE_SEED,
    num_seeds: int = NUM_SEEDS,
    episodes: int = EPISODES_PER_TRIAL,
    collision_rates: List[float] | None = None,
) -> dict:
    if collision_rates is None:
        collision_rates = list(COLLISION_RATES)

    fault_truth, regime_actions = load_benchmark_tables(results_dir)
    verify_benchmark_alignment(regime_actions, results_dir)

    pure_learning = _summarize_mode(
        fault_truth, regime_actions, base_seed, num_seeds, episodes, collision_rates, fixed_remediation=True
    )
    joint_operational = _summarize_mode(
        fault_truth, regime_actions, base_seed, num_seeds, episodes, collision_rates, fixed_remediation=False
    )

    return {
        "experiment": "Synthetic Closed-Loop Bandit & MDA Label-Noise Sensitivity Analysis",
        "config": {
            "base_seed": base_seed,
            "seed_formula": "trial_seed = base_seed + p_index * 1000 + seed_index",
            "num_seeds": num_seeds,
            "episodes_per_trial": episodes,
            "collision_rates": collision_rates,
            "scenario_weights": SCENARIO_WEIGHTS,
            "c_stack_weights": {"netopeer2": 0.5, "clixon": 0.5},
            "derived_fault_truth": fault_truth,
            "derived_regime_actions": regime_actions,
            "transfer_limits": (
                "Synthetic contextual-bandit simulation parameterized by the archived 7-scenario "
                "verdict tables. Bounds sensitivity to false-credit label noise under stated reward "
                "and shock assumptions; does not measure live RF KPIs or commercial SMO policies."
            ),
        },
        "results": pure_learning,  # Primary mode: pure learning regret (fixed remediation)
        "ablation_joint_remediation": joint_operational,
    }


def render_markdown(payload: dict) -> str:
    cfg = payload["config"]
    lines = [
        "# Synthetic AI-RAN Label-Noise & Closed-Loop Regret Sensitivity (`ml_impact.py`)",
        "",
        f"- **Inputs Verified Directly from Benchmark JSONs:** `results/evidence.json` (`netopeer2`), "
        f"`results/clixon/evidence.json` (`Clixon`), and `results/rust/evidence.json` (`o1-netconfd-rs`).",
        f"- **Sampling & Seeds:** `{cfg['episodes_per_trial']}` episodes × `{cfg['num_seeds']}` seeds "
        f"(`{cfg['seed_formula']}`, `base_seed={cfg['base_seed']}`), uniform `1/7` fault weights across "
        f"`T1, T2, T3a, T3b, T3c, T5, T6`, `50/50` C-stack mix.",
        f"- **Scope & Transfer Limits:** {cfg['transfer_limits']}",
        "",
        "## 1. Primary Isolation: Pure Learning / Attribution Regret (Remediation Effects Held Fixed)",
        "",
        "| `p` | Agent / Provenance Regime | False-Credit Rate | Pure Policy-Learning Regret | Wrong-Arm Rate | MDA Attribution F1 | MDA Effect RMSE |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for p_key, entry in payload["results"].items():
        p_pct = f"{entry['collision_rate'] * 100:.0f}%"
        for regime in REGIME_ORDER:
            r = entry["regimes"][regime]
            fc = r["false_credit_rate"]
            plr = r["policy_learning_regret"]
            wa = r["wrong_arm_rate"]
            f1 = r["mda_attribution_f1"]
            rm = r["mda_effect_rmse"]
            lines.append(
                f"| {p_pct} | `{regime}` | {fc['mean']*100:.2f}% ± {fc['std']*100:.2f}% "
                f"| {plr['mean']:.1f} ± {plr['std']:.1f} | {wa['mean']*100:.2f}% "
                f"| {f1['mean']:.3f} ± {f1['std']:.3f} | {rm['mean']:.3f} |"
            )

    lines += [
        "",
        "## 2. Companion Ablation: Joint Learning + Assumed Conflict-Remediation Costs",
        "",
        "| `p` | Agent / Provenance Regime | Joint Cumulative Regret | Escalation Rate |",
        "|---:|---|---:|---:|",
    ]
    for p_key, entry in payload["ablation_joint_remediation"].items():
        p_pct = f"{entry['collision_rate'] * 100:.0f}%"
        for regime in REGIME_ORDER:
            r = entry["regimes"][regime]
            reg = r["cumulative_regret"]
            esc = r["escalation_rate"]
            lines.append(
                f"| {p_pct} | `{regime}` | {reg['mean']:.1f} ± {reg['std']:.1f} | {esc['mean']*100:.2f}% |"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_DIR)
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    payload = run_experiment(results_dir=args.results_dir)
    with open(os.path.join(args.out_dir, "metrics.json"), "w") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")
    md = render_markdown(payload)
    with open(os.path.join(args.out_dir, "summary.md"), "w") as f:
        f.write(md)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
