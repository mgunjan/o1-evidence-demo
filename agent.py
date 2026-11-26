#!/usr/bin/env python3
"""
agent.py - a minimal autonomous-manager agent layered on the test-pack evidence.

The agent's goal is "cell-1 UNLOCKED". After a lost reply it must choose one action:
  CREDIT  - record success and credit its own action (this is what it learns from)
  ALERT   - do not take credit; raise an uncoordinated-writer alert
  RETRY   - the change is not in effect; re-issue it
  ESCALATE- the evidence conflicts; hand the decision to a human

What this is: a deterministic, rule-based decision policy applied to the evidence
recorded in the live netopeer2 run (results/evidence.json). It shows how the
choice of evidence mechanism changes what an agent does and learns.
What this is NOT: an AI/ML or LLM agent, a test of any vendor agent, or an O-RAN result.
"""
import json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CORRECT = {"MINE": "CREDIT", "NOT_MINE": "ALERT", "ABSENT": "RETRY"}


def act(verdict):
    return {"MINE": "CREDIT", "NOT_MINE": "ALERT", "ABSENT": "RETRY",
            "UNKNOWN": "CREDIT"}[verdict]  # common fallback: state looks right -> assume success


STRATEGIES = {
    "S1 read-back only": lambda v: act(v["M1 read-back"]),
    "S2 replay by session-id": lambda v: act(v["M4b RFC6470 replay (session-id)"]),
    "S3 persist-id + read-back": lambda v: act(v["M5b persist-id probe + read-back"]),
    "S4 replay AND persist-id must agree, else escalate":
        lambda v: (act(v["M4b RFC6470 replay (session-id)"])
                   if v["M4b RFC6470 replay (session-id)"] == v["M5b persist-id probe + read-back"]
                   else "ESCALATE"),
}


def classify(action, truth):
    want = CORRECT[truth]
    if action == want:
        return "correct"
    if action == "ESCALATE":
        return "escalated (safe)"
    if action == "CREDIT":
        return "WRONG CREDIT"          # learns from an effect it did not cause
    if want == "ALERT":
        return "MISSED CONFLICT"
    if want == "RETRY":
        return "MISSED RETRY"
    return "WRONG ACTION"


def ledger(recs):
    lost = [r for r in recs if r["test"] != "T0"]  # agent decisions only matter after a lost reply
    rows, summary = [], {}
    for name, f in STRATEGIES.items():
        c = Counter()
        for r in lost:
            a = f(r["verdicts"])
            out = classify(a, r["truth"])
            c[out] += 1
            rows.append((name, r["test"], r["truth"], a, out))
        summary[name] = c
    return rows, summary, len(lost)


def render(recs):
    rows, summary, n = ledger(recs)
    tests = [r["test"] for r in recs if r["test"] != "T0"]
    out = ["### Agent decisions after a lost reply (rule-based agent on recorded evidence)", "",
           "| Strategy | " + " | ".join(tests) + " | Correct | Wrong credit | Missed conflict | Missed retry | Escalated |",
           "|---|" + "---|" * (len(tests) + 5)]
    for name in STRATEGIES:
        cells = []
        for t in tests:
            a, o = next((a, o) for s, tt, _, a, o in rows if s == name and tt == t)
            cells.append(a if o == "correct" else f"**{a}** ({o.lower()})")
        c = summary[name]
        out.append(f"| {name} | " + " | ".join(cells) +
                   f" | {c['correct']}/{n} | {c['WRONG CREDIT']} | {c['MISSED CONFLICT']} | {c['MISSED RETRY']} | {c['escalated (safe)']} |")
    out += ["", "Correct action per truth: MINE→CREDIT, NOT_MINE→ALERT, ABSENT→RETRY.",
            "Rule-based agent, one open-source server: illustrates consequences, makes no standards claim."]
    return "\n".join(out)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "evidence.json")
    recs = json.load(open(path))
    md = render(recs)
    open(os.path.join(os.path.dirname(path), "agent_ledger.md"), "w").write(md + "\n")
    print(md)
