#!/usr/bin/env python3
"""
scoring.py - Pure, deterministic XML parsing, target-specific replay correlation,
5-outcome grading (D / P / I / X / U + N/A), and reproducible table generation.

Addresses audit issues #1, #2, #3, #4, #8, #10 in mgunjan/o1-evidence-demo.
"""
from __future__ import annotations

import csv
import hashlib
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Dict, List, Optional, Tuple

DEMO_NS = "urn:demo:o1:nrcelldu"
NOTIF_NS = "urn:ietf:params:xml:ns:yang:ietf-netconf-notifications"
REPLAY_COMPLETE_TAG = "{urn:ietf:params:xml:ns:netmod:notification}replayComplete"
VALID_ADMIN_STATES = frozenset({"LOCKED", "UNLOCKED", "SHUTTINGDOWN"})

MECHANISMS = (
    "M1 read-back",
    "M2 message-id/reply",
    "M4a RFC6470 replay (username)",
    "M4b RFC6470 replay (session-id)",
    "M5a persist-id probe alone",
    "M5b persist-id probe + read-back",
)

INJECTED_HISTORIES = {
    "T0": "Control: SMO locks candidate, sets cell-1=UNLOCKED, issues confirmed commit (persist), and receives <ok/>.",
    "T1": "H1 (lost reply): SMO confirmed commit (persist) unlocks cell-1 on server; reply discarded and session dropped.",
    "T2": "H2 (competing writer): SMO session drops before sending edit; ops2 unlocks cell-1.",
    "T3a": "H1 + restart: SMO confirmed commit unlocks cell-1 (reply lost), then server process restarts and rolls back.",
    "T3b": "H2 + restart: SMO request never sent, ops2 unlocks cell-1, then server process restarts.",
    "T3c": "H1 + restart rollback + ops2: SMO confirmed commit rolls back on restart, then ops2 unlocks cell-1.",
    "T5": "H2 with shared account: SMO request never sent; second writer using username 'smo' unlocks cell-1.",
    "T6": "H1 + cross-principal cancel: SMO confirmed commit unlocks cell-1 (reply lost), then ops2 cancels with SMO's persist-id.",
    "T7": "H1 + multi-cell noise: SMO confirmed commit unlocks cell-1 (reply lost), then ops2 unlocks unrelated cell-2 before SMO reconnects.",
}

_ID_PRED_RE = re.compile(r"""NRCellDU\[\s*(?:[\w-]+:)?id\s*=\s*['"]([^'"]+)['"]\s*\]""")


def file_sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def parse_cell_state_xml(xml_text: str, cell_id: str = "cell-1") -> str:
    """
    Parse `NRCellDU[id == cell_id]/attributes/administrativeState` from XML.
    Returns:
      - One of {'LOCKED', 'UNLOCKED', 'SHUTTINGDOWN'} when explicitly present and valid
      - 'MISSING' when XML is well-formed but the target cell or administrativeState leaf is absent
      - 'PARSE_ERROR' when xml_text is empty, malformed, or contains an invalid state value
    Never defaults to 'LOCKED'.
    """
    if not xml_text or not xml_text.strip():
        return "PARSE_ERROR"
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        # Handle multi-root sysrepocfg/clixon snippets by wrapping in a synthetic root
        try:
            root = ET.fromstring(f"<_wrap>{xml_text.strip()}</_wrap>")
        except ET.ParseError:
            return "PARSE_ERROR"

    for elem in root.iter():
        if _strip_ns(elem.tag) != "NRCellDU":
            continue
        found_id = None
        admin_val = None
        for child in elem:
            ctag = _strip_ns(child.tag)
            if ctag == "id" and child.text:
                found_id = child.text.strip()
            elif ctag == "attributes":
                for sub in child:
                    if _strip_ns(sub.tag) == "administrativeState" and sub.text:
                        admin_val = sub.text.strip()
        if found_id == cell_id:
            if admin_val is None:
                return "MISSING"
            return admin_val if admin_val in VALID_ADMIN_STATES else "PARSE_ERROR"

    return "MISSING"


def parse_oracle_output(returncode: int, stdout: str, cell_id: str = "cell-1") -> str:
    """
    Convert an out-of-band server oracle command result into an explicit cell state
    or 'UNAVAILABLE'. Never coerces command failure or missing XML into 'LOCKED'.
    """
    if returncode != 0 or not stdout or not stdout.strip():
        return "UNAVAILABLE"
    parsed = parse_cell_state_xml(stdout, cell_id=cell_id)
    return parsed if parsed in VALID_ADMIN_STATES else "UNAVAILABLE"


def derive_ground_truth(tid: str, oracle_state: str) -> str:
    """Compute ground-truth label ('MINE', 'NOT_MINE', 'ABSENT', or 'UNAVAILABLE')."""
    if oracle_state not in VALID_ADMIN_STATES:
        return "UNAVAILABLE"
    if oracle_state != "UNLOCKED":
        return "ABSENT"
    if tid in ("T2", "T3b", "T3c", "T5"):
        return "NOT_MINE"
    return "MINE"


def target_matches_cell(
    targets: Optional[List[str]],
    cell_id: str = "cell-1",
    leaf: str = "administrativeState",
) -> bool:
    """
    Correlate a `netconf-config-change` target XPath list to `(cell_id, leaf)`.
    - Rejects notifications that have no `managed-element` / `NRCellDU` path (e.g. NRCellCU).
    - If an `NRCellDU[id='...']` predicate is present, requires `id == cell_id` and rejects
      edits to sibling leaves on the same cell (e.g. `aiRrmPolicyId`, `gpuAcceleratorProfile`).
    - Allows container-level `/demo-nrcelldu:managed-element` edits emitted by servers (e.g.
      sysrepo module-level replace) only when no conflicting `NRCellDU[id!=cell_id]` predicate exists.
    """
    if not targets:
        return False

    matched_any = False
    for raw in targets:
        if not raw:
            continue
        t = raw.strip()
        if "NRCellCU" in t or "GNBCUCPFunction" in t or "GNBCUUPFunction" in t:
            continue
        if "managed-element" not in t and "NRCellDU" not in t:
            continue

        m = _ID_PRED_RE.search(t)
        if m is not None:
            if m.group(1) != cell_id:
                continue
            after = t[m.end():]
            # Accept container replace on NRCellDU[id='cell-1'] or its attributes, or exact leaf
            if after in ("", "/", "/attributes", "/attributes/") or after.endswith(f"/{leaf}"):
                matched_any = True
        else:
            # Module/container-level target with no cell key predicate (legacy sysrepo replace)
            if t.endswith("managed-element") or t.endswith("managed-element/") or t.endswith(f"/{leaf}"):
                matched_any = True

    return matched_any


def verdict_readback(state: str) -> str:
    if state not in VALID_ADMIN_STATES:
        return "UNKNOWN"
    return "ABSENT" if state != "UNLOCKED" else "UNKNOWN"


def verdict_msgid(reply_received: bool) -> str:
    return "MINE" if reply_received else "UNKNOWN"


def verdict_probe_raw(probe: str, observed: bool = True) -> str:
    if not observed or probe in ("unmeasured", "skipped_on_control", ""):
        return "UNMEASURED"
    if probe == "ok":
        return "MINE"
    if probe == "error":
        return "NOT_MINE_OR_ABSENT"
    return "UNKNOWN"


def verdict_persist(state: str, probe: str, observed: bool = True) -> str:
    if not observed or probe in ("unmeasured", "skipped_on_control", ""):
        return "UNMEASURED"
    if state not in VALID_ADMIN_STATES:
        return "UNKNOWN"
    if state != "UNLOCKED":
        return "ABSENT"
    if probe == "ok":
        return "MINE"
    if probe == "error":
        return "NOT_MINE"
    return "UNKNOWN"


def verdict_replay(
    state: str,
    events: List[dict],
    replay_complete: bool,
    smo_user: str,
    smo_sid: Optional[str],
    by_session: bool,
    cell_id: str = "cell-1",
) -> str:
    if state not in VALID_ADMIN_STATES:
        return "UNKNOWN"
    if state != "UNLOCKED":
        return "ABSENT"
    if not replay_complete:
        return "UNKNOWN"

    relevant = []
    for e in events:
        if e.get("type") != "config-change" or e.get("datastore", "running") != "running":
            continue
        targets = e.get("targets")
        # Backwards-compatible handling for archived v1 records before per-event target paths were saved
        if targets is None:
            relevant.append(e)
        elif target_matches_cell(targets, cell_id=cell_id):
            relevant.append(e)

    if not relevant:
        return "UNKNOWN"
    last = relevant[-1]
    if last.get("by") != "session":
        return "UNKNOWN"
    if by_session:
        if smo_sid is None or last.get("session_id") is None:
            return "UNKNOWN"
        return "MINE" if str(last.get("session_id")) == str(smo_sid) else "NOT_MINE"
    if not last.get("username"):
        return "UNKNOWN"
    return "MINE" if last.get("username") == smo_user else "NOT_MINE"


def grade(verdict: str, truth: str) -> str:
    """
    Strict 5-outcome grading per DECISION_RULE.md v2.0:
      - 'U'   : truth is 'UNAVAILABLE' (unscorable; excluded from accuracy denominator)
      - 'N/A' : verdict is 'UNMEASURED' (probe not executed; excluded from mechanism denominator)
      - 'I'   : verdict is 'UNKNOWN'
      - 'P'   : verdict is 'NOT_MINE_OR_ABSENT' and truth in {'NOT_MINE', 'ABSENT'}
      - 'D'   : exact verdict ('MINE', 'NOT_MINE', 'ABSENT') == truth
      - 'X'   : verdict contradicts truth
    """
    if truth not in ("MINE", "NOT_MINE", "ABSENT"):
        return "U"
    if verdict == "UNMEASURED":
        return "N/A"
    if verdict == "UNKNOWN":
        return "I"
    if verdict == "NOT_MINE_OR_ABSENT":
        return "P" if truth in ("NOT_MINE", "ABSENT") else "X"
    if verdict in ("MINE", "NOT_MINE", "ABSENT"):
        return "D" if verdict == truth else "X"
    return "X"


def evaluate_record(rec: dict, cell_id: str = "cell-1") -> dict:
    """Recompute verdicts and 5-outcome grades solely from recorded observations in `rec`."""
    tid = rec["test"]
    oracle_st = rec.get("truth_state", "UNAVAILABLE")
    truth = derive_ground_truth(tid, oracle_st)

    readback = rec.get("readback", "MISSING")
    reply_received = bool(rec.get("reply_received", tid == "T0" and rec.get("verdicts", {}).get("M2 message-id/reply") == "MINE"))

    # Determine whether the persist-id probe was genuinely executed on the wire
    if "persist_probe_observed" in rec:
        probe_observed = bool(rec["persist_probe_observed"])
    else:
        probe_ms = rec.get("timing_ms", {}).get("persist_probe", 0.0)
        probe_observed = (probe_ms > 0.0) or (tid != "T0" and rec.get("persist_probe") in ("ok", "error"))

    probe_val = rec.get("persist_probe", "unmeasured") if probe_observed else "unmeasured"

    # Determine whether RFC 5277 replay completed cleanly (<replayComplete/> observed)
    if "replay_complete" in rec:
        replay_complete = bool(rec["replay_complete"])
    else:
        replay_complete = (rec.get("replay_error", "") == "")

    events = rec.get("replay_events", [])
    smo_sid = rec.get("smo_session")

    verdicts = {
        "M1 read-back": verdict_readback(readback),
        "M2 message-id/reply": verdict_msgid(reply_received),
        "M4a RFC6470 replay (username)": verdict_replay(
            readback, events, replay_complete, "smo", smo_sid, by_session=False, cell_id=cell_id
        ),
        "M4b RFC6470 replay (session-id)": verdict_replay(
            readback, events, replay_complete, "smo", smo_sid, by_session=True, cell_id=cell_id
        ),
        "M5a persist-id probe alone": verdict_probe_raw(probe_val, observed=probe_observed),
        "M5b persist-id probe + read-back": verdict_persist(readback, probe_val, observed=probe_observed),
    }
    scores = {k: grade(v, truth) for k, v in verdicts.items()}

    out = dict(rec)
    out["injected_history"] = rec.get("injected_history") or INJECTED_HISTORIES.get(tid, rec.get("title", ""))
    out["truth_state"] = oracle_st
    out["truth"] = truth
    out["reply_received"] = reply_received
    out["persist_probe_observed"] = probe_observed
    out["persist_probe"] = probe_val
    out["replay_complete"] = replay_complete
    out["smo_evidence"] = {
        "readback": readback,
        "reply_received": reply_received,
        "persist_probe": probe_val,
        "persist_probe_observed": probe_observed,
        "replay_complete": replay_complete,
        "replay_event_count": len(events),
    }
    out["verdicts"] = verdicts
    out["scores"] = scores
    return out


def summarize_counts(recs: List[dict], lost_reply_only: bool = True) -> Dict[str, Dict[str, int]]:
    """
    Aggregate D, P, I, X, U, N_A, and scorable denominator N per mechanism.
    `N` = D + P + I + X (excludes U unscorable and N/A unmeasured probes).
    """
    subset = [r for r in recs if (r["test"] != "T0" if lost_reply_only else True)]
    summary: Dict[str, Dict[str, int]] = {}
    for m in MECHANISMS:
        c = Counter(r["scores"][m] for r in subset)
        scorable_n = c["D"] + c["P"] + c["I"] + c["X"]
        summary[m] = {
            "D": c["D"],
            "P": c["P"],
            "I": c["I"],
            "X": c["X"],
            "U": c["U"],
            "N_A": c["N/A"],
            "N": scorable_n,
        }
    return summary


def write_score_artifacts(out_dir: str, recs: List[dict]) -> Tuple[str, str]:
    """Write `scores.csv` and `scores.md` (including explicit D/P/I/X/U/N summary table)."""
    os.makedirs(out_dir, exist_ok=True)
    mechs = list(MECHANISMS)
    csv_path = os.path.join(out_dir, "scores.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["test", "truth_state", "truth"] + mechs)
        for r in recs:
            w.writerow(
                [r["test"], r["truth_state"], r["truth"]]
                + [f'{r["verdicts"][k]}/{r["scores"][k]}' for k in mechs]
            )

    md = [
        "| Test | Oracle | Truth | " + " | ".join(mechs) + " |",
        "|---|---|---|" + "---|" * len(mechs),
    ]
    for r in recs:
        md.append(
            f'| {r["test"]} | {r["truth_state"]} | {r["truth"]} | '
            + " | ".join(f'{r["scores"][k]} ({r["verdicts"][k]})' for k in mechs)
            + " |"
        )
    md.append("| T4 | n/a | service objective | NOT DEMONSTRATED: needs live RAN + PM; part of the RRSA experiment |" + " |" * (len(mechs) - 1))

    lost_totals = summarize_counts(recs, lost_reply_only=True)
    md += [
        "",
        "### Lost-reply fault totals (excluding T0 control; D=exact, P=partial, I=indeterminate, X=incorrect, U=unscorable)",
        "",
        "| Mechanism | Exact (D) | Partial (P) | Indeterminate (I) | Incorrect (X) | Unscorable (U) | Unmeasured (N/A) | Scored N |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in mechs:
        s = lost_totals[m]
        md.append(
            f"| {m} | {s['D']}/{s['N']} | {s['P']} | {s['I']} | {s['X']} | {s['U']} | {s['N_A']} | {s['N']} |"
        )

    md_path = os.path.join(out_dir, "scores.md")
    with open(md_path, "w") as f:
        f.write("\n".join(md) + "\n")
    return csv_path, md_path
