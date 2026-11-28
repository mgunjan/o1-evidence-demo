#!/usr/bin/env python3
"""
repeat.py - Run the full benchmark pack N times against a selected target and
summarize score stability, evidence-retrieval latency, and session-ID collisions.

Verifies per-invocation `run_id` and `target_stack` before aggregating so stale
evidence files or failed runs can never contaminate the summary (Closes #5).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from typing import Callable, List, Optional

import recompute_tables

HERE = os.path.dirname(os.path.abspath(__file__))


def target_results_dir(base_results_dir: str, target: str) -> str:
    return base_results_dir if target == "netopeer2" else os.path.join(base_results_dir, target)


def execute_repeats(
    n: int,
    target: str,
    base_results_dir: str,
    runner: Optional[Callable[[str, str, str], int]] = None,
) -> List[List[dict]]:
    out_dir = target_results_dir(base_results_dir, target)
    os.makedirs(out_dir, exist_ok=True)
    ev_path = os.path.join(out_dir, "evidence.json")

    runs: List[List[dict]] = []
    for i in range(n):
        run_id = uuid.uuid4().hex
        print(f"--- run {i + 1}/{n} (target={target}, run_id={run_id})", flush=True)
        if runner is not None:
            rc = runner(target, out_dir, run_id)
        else:
            env = dict(os.environ, TARGET=target)
            r = subprocess.run(
                [sys.executable, os.path.join(HERE, "o1demo.py"), "--run-id", run_id, "--out-dir", out_dir],
                env=env,
                capture_output=True,
                text=True,
            )
            rc = r.returncode
            if rc != 0:
                raise RuntimeError(f"o1demo.py failed on run {i + 1}/{n} (rc={rc}):\n{r.stdout[-1200:]}\n{r.stderr[-1200:]}")

        if rc != 0:
            raise RuntimeError(f"Runner returned non-zero exit code {rc} on run {i + 1}/{n}")
        if not os.path.exists(ev_path):
            raise RuntimeError(f"Expected evidence file missing after run {i + 1}/{n}: {ev_path}")

        recs = json.load(open(ev_path))
        if not recs:
            raise RuntimeError(f"Empty evidence list in {ev_path}")
        for rec in recs:
            if rec.get("run_id") != run_id:
                raise RuntimeError(
                    f"Stale evidence detected in {ev_path}: expected run_id={run_id}, found {rec.get('run_id')}"
                )
            if rec.get("target_stack") != target:
                raise RuntimeError(
                    f"Target mismatch in {ev_path}: expected target_stack={target}, found {rec.get('target_stack')}"
                )
        runs.append(recs)

    with open(os.path.join(out_dir, "repeat_runs.json"), "w") as f:
        json.dump(runs, f, indent=1)
        f.write("\n")
    summary_md = recompute_tables.build_repeat_summary(runs).replace(
        "Single implementation (netopeer2/sysrepo);",
        f"Target under test: `{target}`;",
    )
    with open(os.path.join(out_dir, "repeat_summary.md"), "w") as f:
        f.write(summary_md)
    return runs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("n", nargs="?", type=int, default=5, help="Number of full repetitions")
    ap.add_argument("--target", default=os.environ.get("TARGET", "netopeer2"), choices=("netopeer2", "clixon", "rust"))
    ap.add_argument("--results-dir", default=os.path.join(HERE, "results"))
    args = ap.parse_args()

    execute_repeats(args.n, args.target, args.results_dir)
    out_dir = target_results_dir(args.results_dir, args.target)
    print(open(os.path.join(out_dir, "repeat_summary.md")).read())
    return 0


if __name__ == "__main__":
    sys.exit(main())
