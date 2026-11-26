#!/usr/bin/env python3
"""repeat.py - run the full pack N times and summarise stability and evidence-retrieval latency.
Usage: python3 repeat.py N   (writes results/repeat_summary.md and results/repeat_runs.json)"""
import json, os, statistics, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "results")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
runs = []
for i in range(n):
    print(f"--- run {i+1}/{n}", flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, "o1demo.py")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit("run failed")
    runs.append(json.load(open(os.path.join(OUT, "evidence.json"))))
json.dump(runs, open(os.path.join(OUT, "repeat_runs.json"), "w"), indent=1)
tests = [r["test"] for r in runs[0]]; mechs = list(runs[0][0]["scores"].keys())
lines = [f"# Repeated runs: {n} full runs of the test pack", "",
         "## Stability: identical score in every run?", "", "| Test | " + " | ".join(mechs) + " |", "|---|" + "---|" * len(mechs)]
stable_all = True
for ti, t in enumerate(tests):
    cells = []
    for m in mechs:
        vals = {run[ti]["scores"][m] for run in runs}
        if len(vals) == 1: cells.append(f"{vals.pop()} ({n}/{n})")
        else: stable_all = False; cells.append("VARIES: " + ",".join(sorted(vals)))
    lines.append(f"| {t} | " + " | ".join(cells) + " |")
lines += ["", f"All scores identical across runs: **{stable_all}**", "",
          "## Evidence-retrieval latency (ms), lost-reply cases, all runs pooled", "",
          "| Mechanism | median | p90 | min | max | samples |", "|---|---|---|---|---|---|"]
for k, label in [("readback", "Read-back (get-config)"), ("persist_probe", "Persist-id probe (discard-changes + commit)"), ("replay_total", "RFC 5277 replay session (subscribe to replayComplete, incl. session setup)")]:
    xs = sorted(run[ti]["timing_ms"][k] for run in runs for ti, t in enumerate(tests) if t != "T0")
    p90 = xs[min(len(xs)-1, int(0.9*len(xs)))]
    lines.append(f"| {label} | {statistics.median(xs):.1f} | {p90:.1f} | {xs[0]:.1f} | {xs[-1]:.1f} | {len(xs)} |")
# session-id behaviour across restart
coll = sum(1 for run in runs for r in run if r.get("session_id_collision_in_replay"))
lines += ["", f"Session-id collisions observed in replay after restart: {coll}", "",
          "Single implementation (netopeer2/sysrepo); local loopback; timings are indicative only."]
open(os.path.join(OUT, "repeat_summary.md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
