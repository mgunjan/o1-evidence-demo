#!/usr/bin/env python3
"""
agent.py - Minimal deterministic rule-based autonomous-manager policy layered on
the recorded O1/NETCONF evidence (`evidence.json`).

Goal: `cell-1 UNLOCKED`. After a lost reply it chooses one action:
  CREDIT   - record success and credit its own action (feeds learning/MDA)
  ALERT    - do not take credit; raise an uncoordinated-writer alert
  RETRY    - the change is not in effect; re-issue it
  ESCALATE - evidence conflicts or is unmeasured; hand the decision to a human
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from typing import List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
CORRECT = {"MINE": "CREDIT", "NOT_MINE": "ALERT", "ABSENT": "RETRY"}


def act(verdict: str) -> str:
    if verdict == "UNMEASURED":
        return "ESCALATE"
    return {
        "MINE": "CREDIT",
        "NOT_MINE": "ALERT",
        "ABSENT": "RETRY",
        "UNKNOWN": "CREDIT",  # common state-centric fallback: cell looks UNLOCKED -> assume success
    }[verdict]


STRATEGIES = {
    "S1 read-back only": lambda v: act(v["M1 read-back"]),
    "S2 replay by session-id": lambda v: act(v["M4b RFC6470 replay (session-id)"]),
    "S3 persist-id + read-back": lambda v: act(v["M5b persist-id probe + read-back"]),
    "S4 replay AND persist-id must agree, else escalate": lambda v: (
        act(v["M4b RFC6470 replay (session-id)"])
        if (
            v["M4b RFC6470 replay (session-id)"] == v["M5b persist-id probe + read-back"]
            and v["M4b RFC6470 replay (session-id)"] != "UNMEASURED"
        )
        else "ESCALATE"
    ),
}


def classify(action: str, truth: str) -> str:
    if truth not in CORRECT:
        return "UNSCORABLE"
    want = CORRECT[truth]
    if action == want:
        return "correct"
    if action == "ESCALATE":
        return "escalated (safe)"
    if action == "CREDIT":
        return "WRONG CREDIT"
    if want == "ALERT":
        return "MISSED CONFLICT"
    if want == "RETRY":
        return "MISSED RETRY"
    return "WRONG ACTION"


def ledger(recs: List[dict]) -> Tuple[list, dict, int, int]:
    lost = [r for r in recs if r["test"] != "T0"]
    scorable = [r for r in lost if r.get("truth") in CORRECT]
    unscorable_n = len(lost) - len(scorable)
    rows, summary = [], {}
    for name, f in STRATEGIES.items():
        c = Counter()
        for r in lost:
            a = f(r["verdicts"])
            out = classify(a, r.get("truth", "UNAVAILABLE"))
            c[out] += 1
            rows.append((name, r["test"], r.get("truth", "UNAVAILABLE"), a, out))
        summary[name] = c
    return rows, summary, len(scorable), unscorable_n


def render(recs: List[dict]) -> str:
    rows, summary, n, unscorable_n = ledger(recs)
    tests = [r["test"] for r in recs if r["test"] != "T0"]
    out = [
        "### Agent decisions after a lost reply (rule-based policy on recorded evidence)",
        "",
        "| Strategy | "
        + " | ".join(tests)
        + " | Correct | Wrong credit | Missed conflict | Missed retry | Escalated | Unscorable |",
        "|---|" + "---|" * (len(tests) + 6),
    ]
    for name in STRATEGIES:
        cells = []
        for t in tests:
            a, o = next((a, o) for s, tt, _, a, o in rows if s == name and tt == t)
            cells.append(a if o == "correct" else f"**{a}** ({o.lower()})")
        c = summary[name]
        out.append(
            f"| {name} | "
            + " | ".join(cells)
            + f" | {c['correct']}/{n} | {c['WRONG CREDIT']} | {c['MISSED CONFLICT']} "
            f"| {c['MISSED RETRY']} | {c['escalated (safe)']} | {unscorable_n} |"
        )
    out += [
        "",
        "Correct action per truth: MINE→CREDIT, NOT_MINE→ALERT, ABSENT→RETRY.",
        "Deterministic rule-based policy on recorded protocol evidence; makes no normative standards claim (Rule 4).",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "evidence.json")
    recs = json.load(open(path))
    md = render(recs)
    open(os.path.join(os.path.dirname(path), "agent_ledger.md"), "w").write(md + "\n")
    print(md)
