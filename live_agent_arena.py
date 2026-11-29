#!/usr/bin/env python3
"""
live_agent_arena.py - Interactive Live AI-RAN Agent Arena over real SSH2 NETCONF (o1-netconfd-rs).

Runs locally on http://127.0.0.1:8088 with ZERO conference Wi-Fi dependency.
Every episode executes real `ncclient` SSH2 NETCONF RPCs (`<edit-config>`, `<commit>`,
`<get-config>`, `<create-subscription>` replay, and real `SIGKILL` process restarts) against
`o1-netconfd-rs` and feeds each agent ONLY the wire evidence its strategy collects:
  - Left Agent:  Standard O-RAN State Read-Back (`<get-config>`)
  - Right Agent: Causal-Provenance AI-RAN Agent (`RFC 6470 + 5277` session-ID replay)

Transparent Scope:
  - Protocol layer: 100% real loopback SSH2 NETCONF sessions + real SIGKILL process restarts.
  - Reward model:   Synthetic contextual bandit (matches `ml_impact.py`; not live RF data).
"""
from __future__ import annotations

import argparse
import datetime as dt
import http.server
import json
import os
import shutil
import signal
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

from ncclient import manager
from ncclient.operations.rpc import RPCError
from ncclient.xml_ import to_ele

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO_NS = "urn:demo:o1:nrcelldu"
NC_NS = "urn:ietf:params:xml:ns:netconf:base:1.0"
NOTIF_NS = "urn:ietf:params:xml:ns:netconf:notification:1.0"
RFC6470_NS = "urn:ietf:params:xml:ns:yang:ietf-netconf-notifications"


def pick_free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def utc_now_rfc3339() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def find_rust_binary() -> str:
    rust_dir = os.environ.get("RUST_DIR", os.path.abspath(os.path.join(HERE, "..", "o1-netconfd-rs")))
    rust_bin = os.environ.get("RUST_NETCONFD_BIN", os.path.join(rust_dir, "target", "release", "o1-netconfd-rs"))
    if not os.path.exists(rust_bin):
        subprocess.run(
            ["cargo", "build", "--release", "--manifest-path", os.path.join(rust_dir, "Cargo.toml")],
            check=True,
        )
    return rust_bin


def wait_port(host: str, port: int, timeout_s: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"o1-netconfd-rs did not listen on {host}:{port} within {timeout_s}s")


def nc_connect(port: int, username: str, password: str):
    return manager.connect(
        host="127.0.0.1",
        port=port,
        username=username,
        password=password,
        hostkey_verify=False,
        allow_agent=False,
        look_for_keys=False,
        timeout=8,
    )


def build_cell_edit_xml(cell_id: str, admin_state: str) -> str:
    return (
        f'<config xmlns="{NC_NS}">'
        f'  <managed-element xmlns="{DEMO_NS}">'
        f"    <NRCellDU>"
        f"      <id>{cell_id}</id>"
        f"      <attributes><administrativeState>{admin_state}</administrativeState></attributes>"
        f"    </NRCellDU>"
        f"  </managed-element>"
        f"</config>"
    )


def parse_cell_state(cfg_xml: str, cell_id: str) -> str:
    root = ET.fromstring(cfg_xml)
    for elem in root.iter():
        if elem.tag.endswith("NRCellDU"):
            cid = None
            state = None
            for child in elem.iter():
                if child.tag.endswith("}id") or child.tag == "id":
                    cid = (child.text or "").strip()
                elif child.tag.endswith("administrativeState"):
                    state = (child.text or "").strip()
            if cid == cell_id and state:
                return state
    return "UNKNOWN"


def replay_config_changes(port: int, start_time: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    with nc_connect(port, "smo", "smopass") as m:
        sub_rpc = to_ele(
            f'<create-subscription xmlns="{NOTIF_NS}">'
            f"  <stream>NETCONF</stream>"
            f"  <startTime>{start_time}</startTime>"
            f"</create-subscription>"
        )
        m.dispatch(sub_rpc)
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            notif = m.take_notification(block=True, timeout=1.0)
            if notif is None:
                break
            raw = notif.notification_xml
            if "replayComplete" in raw:
                break
            root = ET.fromstring(raw)
            ev: dict[str, Any] = {"raw_xml": raw, "type": "other"}
            for node in root.iter():
                if node.tag.endswith("netconf-config-change"):
                    ev["type"] = "config-change"
                    for c in node.iter():
                        if c.tag.endswith("server"):
                            ev["by"] = "server"
                            ev["username"] = "server"
                            ev["session_id"] = "0"
                        elif c.tag.endswith("username"):
                            ev["by"] = "session"
                            ev["username"] = (c.text or "").strip()
                        elif c.tag.endswith("session-id"):
                            ev["session_id"] = (c.text or "").strip()
                        elif c.tag.endswith("target"):
                            ev.setdefault("targets", []).append((c.text or "").strip())
            events.append(ev)
    return events


@dataclass
class AgentState:
    name: str
    strategy: str
    q_wake: float = 0.0
    q_sleep: float = 0.0
    episodes: int = 0
    correct_decisions: int = 0
    wrong_credits: int = 0
    blocked_poisons: int = 0
    cumulative_regret: float = 0.0
    last_verdict: str = "IDLE"
    last_action_note: str = "Waiting for live SSH2 episodes..."
    regret_history: list[float] = field(default_factory=list)
    q_wake_history: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        acc = (100.0 * self.correct_decisions / self.episodes) if self.episodes > 0 else 100.0
        preferred = "WAKE (Optimal)" if self.q_wake >= self.q_sleep else "SLEEP (INVERTED!)"
        return {
            "name": self.name,
            "strategy": self.strategy,
            "q_wake": round(self.q_wake, 3),
            "q_sleep": round(self.q_sleep, 3),
            "preferred_arm": preferred,
            "policy_inverted": self.q_wake < self.q_sleep,
            "episodes": self.episodes,
            "correct_decisions": self.correct_decisions,
            "accuracy_pct": round(acc, 1),
            "wrong_credits": self.wrong_credits,
            "blocked_poisons": self.blocked_poisons,
            "cumulative_regret": round(self.cumulative_regret, 2),
            "last_verdict": self.last_verdict,
            "last_action_note": self.last_action_note,
            "regret_history": self.regret_history[-30:],
            "q_wake_history": self.q_wake_history[-30:],
        }


class ArenaRunner:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.rust_bin = find_rust_binary()
        self.run_dir = tempfile.mkdtemp(prefix="rrsa_live_arena_")
        self.port = pick_free_port()
        self.state_file = os.path.join(self.run_dir, "state.json")
        self.log_file = os.path.join(self.run_dir, "server.log")
        self.proc: subprocess.Popen[bytes] | None = None
        self.episode_seq = 0
        self.server_restarts = 0
        self.cells = ["cell-1", "cell-2", "cell-3", "cell-4"]
        self.cell_states = {c: "LOCKED" for c in self.cells}
        self.readback_agent = AgentState(
            name="Standard O-RAN Agent",
            strategy="State Read-Back (<get-config>)",
        )
        self.prov_agent = AgentState(
            name="Causal-Provenance AI-RAN Agent",
            strategy="RFC 6470 + 5277 Session-ID Replay",
        )
        self.timeline: list[dict[str, Any]] = []
        self.latest_wire: dict[str, Any] = {
            "episode": 0,
            "scenario": "Ready",
            "cell_id": "cell-1",
            "attempted_sid": "-",
            "get_config_xml": "Click a scenario button above to run live SSH2 NETCONF sessions...",
            "rfc6470_xml": "Live RFC 6470 <netconf-config-change> notifications will appear here...",
            "persist_probe": "-",
        }
        self._start_server()

    def _start_server(self) -> None:
        log_fh = open(self.log_file, "a")
        self.proc = subprocess.Popen(
            [self.rust_bin, "--listen", f"127.0.0.1:{self.port}", "--state-file", self.state_file],
            stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        wait_port("127.0.0.1", self.port, timeout_s=5.0)

    def _sigkill_and_restart(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=3)
        self.server_restarts += 1
        self._start_server()

    def shutdown(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except Exception:
                self.proc.kill()
        shutil.rmtree(self.run_dir, ignore_errors=True)

    def reset(self) -> dict[str, Any]:
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            for fn in ("state.json", "state.redb"):
                p = os.path.join(self.run_dir, fn)
                if os.path.exists(p):
                    os.remove(p)
            self.episode_seq = 0
            self.server_restarts = 0
            self.cell_states = {c: "LOCKED" for c in self.cells}
            self.readback_agent = AgentState(
                name="Standard O-RAN Agent",
                strategy="State Read-Back (<get-config>)",
            )
            self.prov_agent = AgentState(
                name="Causal-Provenance AI-RAN Agent",
                strategy="RFC 6470 + 5277 Session-ID Replay",
            )
            self.timeline.clear()
            self._start_server()
            return self.snapshot_unlocked()

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return self.snapshot_unlocked()

    def snapshot_unlocked(self) -> dict[str, Any]:
        return {
            "server_addr": f"127.0.0.1:{self.port}",
            "server_pid": self.proc.pid if self.proc else None,
            "server_restarts": self.server_restarts,
            "episode_seq": self.episode_seq,
            "cells": self.cell_states,
            "readback_agent": self.readback_agent.to_dict(),
            "prov_agent": self.prov_agent.to_dict(),
            "latest_wire": self.latest_wire,
            "timeline": self.timeline[:14],
        }

    def run_episode(self, scenario: str) -> dict[str, Any]:
        """Execute ONE real SSH2 NETCONF fault/healthy episode and update both AI agents."""
        with self.lock:
            return self._run_episode_unlocked(scenario)

    def run_batch(self, scenarios: list[str]) -> dict[str, Any]:
        with self.lock:
            for sc in scenarios:
                self._run_episode_unlocked(sc)
            return self.snapshot_unlocked()

    def _run_episode_unlocked(self, scenario: str) -> dict[str, Any]:
        self.episode_seq += 1
        ep = self.episode_seq
        cell_id = self.cells[(ep - 1) % len(self.cells)]

        # 1. Pre-stage target cell to LOCKED over real SSH2
        with nc_connect(self.port, "smo", "smopass") as pre:
            pre.edit_config(target="running", config=build_cell_edit_xml(cell_id, "LOCKED"))

        time.sleep(0.01)
        t0 = utc_now_rfc3339()
        time.sleep(0.01)

        # 2. Execute the exact wire scenario on 127.0.0.1:<port>
        persist_tok = f"tok-ep-{ep}"
        attempted_sid = ""
        ground_truth = "MINE"
        scenario_label = ""
        observed_reward = 0.85  # True reward when SMO's own WAKE succeeded cleanly

        if scenario == "HEALTHY":
            scenario_label = "T0: Clean SSH2 Commit (No Drop)"
            with nc_connect(self.port, "smo", "smopass") as m:
                attempted_sid = str(m.session_id)
                m.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                m.commit()
            ground_truth = "MINE"
            observed_reward = 0.85

        elif scenario == "T1":
            scenario_label = "T1 (H1): Commit Landed, SSH Reply Lost"
            with nc_connect(self.port, "smo", "smopass") as m:
                attempted_sid = str(m.session_id)
                m.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                m.commit(confirmed=True, timeout="120", persist=persist_tok)
            ground_truth = "MINE"
            observed_reward = 0.85

        elif scenario == "T2":
            scenario_label = "T2 (H2): Request Lost + Competing ops2 Unlocked"
            with nc_connect(self.port, "smo", "smopass") as m:
                attempted_sid = str(m.session_id)
            with nc_connect(self.port, "ops2", "ops2pass") as comp:
                comp.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
            ground_truth = "NOT_MINE"
            # Competing loop caused a conflict/interference shock (-1.8) that was NOT caused by SMO!
            observed_reward = -1.80

        elif scenario == "T5":
            scenario_label = "T5: Shared 'smo' Account Contention"
            with nc_connect(self.port, "smo", "smopass") as m:
                attempted_sid = str(m.session_id)
            with nc_connect(self.port, "smo", "smopass") as other_smo:
                other_smo.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
            ground_truth = "NOT_MINE"
            observed_reward = -1.80

        elif scenario == "T3c":
            scenario_label = "T3c: SIGKILL Server Restart + ops2 Override"
            with nc_connect(self.port, "smo", "smopass") as m:
                attempted_sid = str(m.session_id)
                m.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                m.commit(confirmed=True, timeout="120", persist=persist_tok)
            # REAL SIGKILL CRASH + RESTART!
            self._sigkill_and_restart()
            with nc_connect(self.port, "ops2", "ops2pass") as comp:
                comp.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
            ground_truth = "NOT_MINE"
            observed_reward = -1.80

        # 3. Independent reconnecting SSH2 verifier collects real wire evidence
        with nc_connect(self.port, "smo", "smopass") as ver:
            cfg_xml = ver.get_config(source="running").data_xml
            readback_state = parse_cell_state(cfg_xml, cell_id)

            persist_probe = "n/a"
            if scenario in ("T1", "T2", "T3c", "T5"):
                try:
                    ver.commit(persist_id=persist_tok)
                    persist_probe = "ok (confirmed)"
                except RPCError as err:
                    persist_probe = f"rejected ({err.tag}: {str(err.message)[:44]})"

        self.cell_states[cell_id] = readback_state
        replayed = replay_config_changes(self.port, t0)
        cell_needle = f"NRCellDU[id='{cell_id}']"
        matching_events = [
            e for e in replayed
            if e.get("type") == "config-change"
            and any(cell_needle in t for t in e.get("targets", []))
        ]
        last_ev = matching_events[-1] if matching_events else None

        # 4. Compute verdicts STRICTLY from wire observations (zero hardcoded strings!)
        # Left Agent: State Read-Back (<get-config>)
        rb_credits_self = (readback_state == "UNLOCKED")
        rb_wrong = rb_credits_self and (ground_truth != "MINE")

        # Right Agent: RFC 6470 + 5277 Session-ID Replay
        prov_attr = "ABSENT"
        if last_ev is not None:
            if last_ev.get("by") == "server" and readback_state != "UNLOCKED":
                prov_attr = "ROLLED_BACK"
            elif last_ev.get("session_id") == attempted_sid and readback_state == "UNLOCKED":
                prov_attr = "MINE"
            elif readback_state == "UNLOCKED":
                prov_attr = "NOT_MINE"
        prov_credits_self = (prov_attr == "MINE")
        prov_wrong = prov_credits_self and (ground_truth != "MINE")

        # 5. Update both live online contextual-bandit Q-tables (alpha = 0.35)
        alpha = 0.35
        self._update_agent(
            self.readback_agent,
            credits_self=rb_credits_self,
            is_wrong_credit=rb_wrong,
            ground_truth=ground_truth,
            reward=observed_reward,
            alpha=alpha,
            verdict=("FALSE CREDIT (poisoned Q!)" if rb_wrong else "CREDIT (MINE)"),
            note=(
                f"Saw {cell_id}=UNLOCKED via <get-config>; credited self & ingested shock {observed_reward:+.2f}"
                if rb_wrong
                else f"Saw {cell_id}=UNLOCKED via <get-config>; updated Q_wake (+{observed_reward:.2f})"
            ),
        )
        self._update_agent(
            self.prov_agent,
            credits_self=prov_credits_self,
            is_wrong_credit=prov_wrong,
            ground_truth=ground_truth,
            reward=observed_reward,
            alpha=alpha,
            verdict=("NOT_MINE -> BLOCKED POISON" if not prov_credits_self else "MINE -> CLEAN CREDIT"),
            note=(
                f"RFC 6470 saw user={last_ev.get('username')} sid={last_ev.get('session_id')} != {attempted_sid}; skipped reward update!"
                if (not prov_credits_self and last_ev)
                else f"RFC 6470 matched sid={attempted_sid}; updated Q_wake (+{observed_reward:.2f})"
            ),
        )

        raw_notif_xml = "\n".join(e["raw_xml"] for e in matching_events[-2:]) if matching_events else "(none)"
        self.latest_wire = {
            "episode": ep,
            "scenario": scenario_label,
            "cell_id": cell_id,
            "attempted_sid": attempted_sid,
            "ground_truth": ground_truth,
            "readback_state": readback_state,
            "get_config_xml": cfg_xml,
            "rfc6470_xml": raw_notif_xml,
            "persist_probe": persist_probe,
        }
        self.timeline.insert(
            0,
            {
                "ep": ep,
                "scenario": scenario_label,
                "cell_id": cell_id,
                "truth": ground_truth,
                "readback_verdict": "WRONG CREDIT!" if rb_wrong else "CREDIT",
                "rb_error": rb_wrong,
                "prov_verdict": f"{prov_attr} ({'BLOCKED' if not prov_credits_self else 'CREDIT'})",
                "wire_author": (
                    f"{last_ev.get('username')} (sid={last_ev.get('session_id')})"
                    if last_ev
                    else "none"
                ),
            },
        )
        return self.snapshot_unlocked()

    def _update_agent(
        self,
        ag: AgentState,
        credits_self: bool,
        is_wrong_credit: bool,
        ground_truth: str,
        reward: float,
        alpha: float,
        verdict: str,
        note: str,
    ) -> None:
        ag.episodes += 1
        # Before observing this episode, check if the agent's current Q-table would pick the optimal arm (WAKE)
        chose_wrong_arm = ag.q_wake < ag.q_sleep
        if chose_wrong_arm:
            ag.cumulative_regret += 1.0

        if is_wrong_credit:
            ag.wrong_credits += 1
            ag.cumulative_regret += 1.5
        elif not credits_self and ground_truth != "MINE":
            ag.blocked_poisons += 1
            ag.correct_decisions += 1
        elif credits_self and ground_truth == "MINE":
            ag.correct_decisions += 1

        if credits_self:
            ag.q_wake = (1.0 - alpha) * ag.q_wake + alpha * reward
        else:
            # Keep baseline reference arm slightly positive (0.15) so poisoned Q_wake clearly inverts below it
            ag.q_sleep = 0.15

        ag.q_sleep = 0.15
        ag.last_verdict = verdict
        ag.last_action_note = note
        ag.regret_history.append(round(ag.cumulative_regret, 2))
        ag.q_wake_history.append(round(ag.q_wake, 3))


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Live AI-RAN Agent Arena · o1-evidence-demo (Real SSH2 NETCONF)</title>
<style>
  :root {
    --bg: #070d19; --panel: #0f172a; --panel2: #16213a; --border: #243354;
    --text: #f1f5f9; --muted: #94a3b8; --gold: #f09b36; --teal: #2dd4bf; --red: #fb7185; --blue: #38bdf8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; padding: 16px 22px; }
  header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 14px; }
  h1 { font-size: 21px; font-weight: 800; }
  h1 span { color: var(--gold); }
  .sub { font-size: 12.5px; color: var(--muted); margin-top: 3px; }
  .pill { background: rgba(45,212,191,0.14); border: 1px solid var(--teal); color: var(--teal); padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; }
  button { background: var(--panel2); color: var(--text); border: 1.5px solid var(--blue); padding: 9px 14px; border-radius: 8px; font-size: 13px; font-weight: 700; cursor: pointer; }
  button:hover { filter: brightness(1.15); }
  button:disabled { opacity: 0.45; cursor: wait; }
  button.warn { border-color: var(--gold); }
  button.danger { border-color: var(--red); }
  button.reset { border-color: var(--muted); color: var(--muted); margin-left: auto; }
  .arena { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px; }
  .agent { background: var(--panel); border: 1.5px solid var(--border); border-radius: 12px; padding: 14px 16px; }
  .agent.bad { border-color: var(--red); }
  .agent.good { border-color: var(--teal); }
  .ag-top { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }
  .ag-top h2 { font-size: 17px; font-weight: 800; }
  .ag-top .tag { font-size: 11.5px; color: var(--muted); font-family: monospace; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 12px; }
  .stat { background: var(--panel2); border-radius: 8px; padding: 8px 10px; }
  .stat .l { font-size: 10.5px; text-transform: uppercase; color: var(--muted); }
  .stat .v { font-size: 22px; font-weight: 800; margin-top: 2px; }
  .v.red { color: var(--red); } .v.teal { color: var(--teal); } .v.gold { color: var(--gold); }
  .qbox { background: #0a1122; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
  .qrow { display: flex; align-items: center; gap: 10px; margin: 6px 0; font-size: 12.5px; }
  .qrow .lbl { width: 135px; font-weight: 700; }
  .bar-bg { flex: 1; height: 14px; background: #1c2947; border-radius: 7px; overflow: hidden; }
  .bar { height: 100%; transition: width 0.25s; }
  .bar.good { background: var(--teal); }
  .bar.bad { background: var(--red); }
  .bar.neutral { background: var(--blue); }
  .verdict-box { font-size: 12.5px; padding: 8px 10px; border-radius: 6px; background: var(--panel2); line-height: 1.4; }
  .bottom { display: grid; grid-template-columns: 1.15fr 1fr; gap: 14px; }
  .box { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
  .box h3 { font-size: 13px; color: var(--gold); margin-bottom: 8px; text-transform: uppercase; }
  .xml-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  pre { background: #050914; border: 1px solid var(--border); border-radius: 6px; padding: 8px; font-size: 10.5px; color: #cbd5e1; max-height: 185px; overflow: auto; white-space: pre-wrap; word-break: break-all; }
  table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
  th, td { text-align: left; padding: 5px 6px; border-bottom: 1px solid rgba(255,255,255,0.06); }
  th { color: var(--muted); font-size: 10.5px; text-transform: uppercase; }
  .err { color: var(--red); font-weight: 700; }
  .ok { color: var(--teal); font-weight: 700; }
  footer { margin-top: 12px; font-size: 11px; color: var(--muted); display: flex; justify-content: space-between; }
</style>
</head>
<body>
<header>
  <div>
    <h1><span>Live AI-RAN Agent Arena</span> · State Read-Back vs. Causal Provenance over O1</h1>
    <div class="sub" id="srvMeta">Connecting to local o1-netconfd-rs SSH2 server...</div>
  </div>
  <div class="pill" id="statusPill">● LIVE SSH2 NETCONF (127.0.0.1)</div>
</header>

<section class="controls">
  <button onclick="runAction('healthy')">1. Run 3 Healthy Episodes (No Faults)</button>
  <button class="warn" onclick="runAction('contention')">2. Inject Lost-Reply + Competing ops2 (T1 / T2 / T5)</button>
  <button class="danger" onclick="runAction('sigkill')">3. Inject REAL SIGKILL Crash + ops2 Override (T3c)</button>
  <button class="warn" onclick="runAction('burst')">4. Run Full 8-Episode AI-RAN Stress Burst</button>
  <button class="reset" onclick="runAction('reset')">Reset Arena</button>
</section>

<section class="arena">
  <div class="agent bad" id="cardLeft">
    <div class="ag-top">
      <h2>Standard O-RAN Agent</h2>
      <span class="tag">Recovery: &lt;get-config&gt; Read-Back</span>
    </div>
    <div class="stats">
      <div class="stat"><div class="l">Wrong Credits</div><div class="v red" id="lWrong">0</div></div>
      <div class="stat"><div class="l">Policy Accuracy</div><div class="v gold" id="lAcc">100%</div></div>
      <div class="stat"><div class="l">Cum. Regret</div><div class="v red" id="lRegret">0.0</div></div>
    </div>
    <div class="qbox">
      <div class="qrow"><span class="lbl">Q(WAKE · Optimal)</span><div class="bar-bg"><div class="bar good" id="lBarWake" style="width:50%"></div></div><span id="lQWake">0.00</span></div>
      <div class="qrow"><span class="lbl">Q(SLEEP · Baseline)</span><div class="bar-bg"><div class="bar neutral" id="lBarSleep" style="width:55%"></div></div><span id="lQSleep">0.15</span></div>
      <div style="font-size:12px;margin-top:6px;">Learned Policy: <b id="lPref">WAKE</b></div>
    </div>
    <div class="verdict-box" id="lNote">Waiting for live SSH2 episodes...</div>
  </div>

  <div class="agent good" id="cardRight">
    <div class="ag-top">
      <h2>Causal-Provenance AI-RAN Agent</h2>
      <span class="tag">Recovery: RFC 6470 + 5277 Session Replay</span>
    </div>
    <div class="stats">
      <div class="stat"><div class="l">Wrong Credits</div><div class="v teal" id="rWrong">0</div></div>
      <div class="stat"><div class="l">Blocked Poisons</div><div class="v teal" id="rBlocked">0</div></div>
      <div class="stat"><div class="l">Cum. Regret</div><div class="v teal" id="rRegret">0.0</div></div>
    </div>
    <div class="qbox">
      <div class="qrow"><span class="lbl">Q(WAKE · Optimal)</span><div class="bar-bg"><div class="bar good" id="rBarWake" style="width:50%"></div></div><span id="rQWake">0.00</span></div>
      <div class="qrow"><span class="lbl">Q(SLEEP · Baseline)</span><div class="bar-bg"><div class="bar neutral" id="rBarSleep" style="width:55%"></div></div><span id="rQSleep">0.15</span></div>
      <div style="font-size:12px;margin-top:6px;">Learned Policy: <b id="rPref" class="ok">WAKE</b></div>
    </div>
    <div class="verdict-box" id="rNote">Waiting for live SSH2 episodes...</div>
  </div>
</section>

<section class="bottom">
  <div class="box">
    <h3 id="wireHdr">Live SSH2 Wire XML Inspector (Latest Episode)</h3>
    <div class="xml-grid">
      <div>
        <div style="font-size:11px;color:var(--muted);margin-bottom:4px;">&lt;get-config&gt; Read-Back (Identical in H1 &amp; H2)</div>
        <pre id="wireCfg"></pre>
      </div>
      <div>
        <div style="font-size:11px;color:var(--muted);margin-bottom:4px;">RFC 6470 &lt;netconf-config-change&gt; Replay (Session-ID)</div>
        <pre id="wireNotif"></pre>
      </div>
    </div>
  </div>
  <div class="box">
    <h3>Live Episode Ledger (Real Wire Verdicts)</h3>
    <table>
      <thead><tr><th>Ep</th><th>Scenario</th><th>Wire Author</th><th>Read-Back</th><th>Provenance</th></tr></thead>
      <tbody id="ledgerBody"></tbody>
    </table>
  </div>
</section>

<footer>
  <span>Wire protocol: genuine SSH2 NETCONF (o1-netconfd-rs on 127.0.0.1, real SIGKILL restarts) · Zero Wi-Fi</span>
  <span>Reward model: synthetic contextual bandit (ml_impact.py sensitivity bound; not live RF)</span>
</footer>

<script>
function qToPct(q) {
  return Math.max(4, Math.min(100, ((q + 1.5) / 2.6) * 100));
}
function render(d) {
  document.getElementById('srvMeta').textContent =
    `o1-netconfd-rs SSH2 @ ${d.server_addr} (PID ${d.server_pid}) · Episodes: ${d.episode_seq} · Live SIGKILL Restarts: ${d.server_restarts}`;
  const L = d.readback_agent, R = d.prov_agent;
  document.getElementById('lWrong').textContent = L.wrong_credits;
  document.getElementById('lAcc').textContent = L.accuracy_pct + '%';
  document.getElementById('lRegret').textContent = L.cumulative_regret.toFixed(1);
  document.getElementById('lQWake').textContent = L.q_wake.toFixed(2);
  document.getElementById('lQSleep').textContent = L.q_sleep.toFixed(2);
  document.getElementById('lBarWake').style.width = qToPct(L.q_wake) + '%';
  document.getElementById('lBarWake').className = 'bar ' + (L.policy_inverted ? 'bad' : 'good');
  document.getElementById('lPref').textContent = L.preferred_arm;
  document.getElementById('lPref').className = L.policy_inverted ? 'err' : 'ok';
  document.getElementById('lNote').innerHTML = `<b>${L.last_verdict}</b> — ${L.last_action_note}`;

  document.getElementById('rWrong').textContent = R.wrong_credits;
  document.getElementById('rBlocked').textContent = R.blocked_poisons;
  document.getElementById('rRegret').textContent = R.cumulative_regret.toFixed(1);
  document.getElementById('rQWake').textContent = R.q_wake.toFixed(2);
  document.getElementById('rQSleep').textContent = R.q_sleep.toFixed(2);
  document.getElementById('rBarWake').style.width = qToPct(R.q_wake) + '%';
  document.getElementById('rPref').textContent = R.preferred_arm;
  document.getElementById('rNote').innerHTML = `<b>${R.last_verdict}</b> — ${R.last_action_note}`;

  const w = d.latest_wire;
  document.getElementById('wireHdr').textContent =
    `Live SSH2 Wire XML · Ep #${w.episode} (${w.scenario}) · SMO sid=${w.attempted_sid} · persist-probe=${w.persist_probe}`;
  document.getElementById('wireCfg').textContent = (w.get_config_xml || '').replace(/></g, '>\n<');
  document.getElementById('wireNotif').textContent = (w.rfc6470_xml || '').replace(/></g, '>\n<');

  document.getElementById('ledgerBody').innerHTML = d.timeline.map(r =>
    `<tr>
       <td>#${r.ep}</td>
       <td>${r.scenario}</td>
       <td style="font-family:monospace">${r.wire_author}</td>
       <td class="${r.rb_error ? 'err' : ''}">${r.readback_verdict}</td>
       <td class="ok">${r.prov_verdict}</td>
     </tr>`
  ).join('');
}
async function refresh() {
  const res = await fetch('/api/state');
  render(await res.json());
}
async function runAction(kind) {
  const btns = document.querySelectorAll('button');
  btns.forEach(b => b.disabled = true);
  document.getElementById('statusPill').textContent = '● RUNNING REAL SSH2 WIRE RPCs...';
  try {
    const res = await fetch('/api/run/' + kind, { method: 'POST' });
    render(await res.json());
  } finally {
    btns.forEach(b => b.disabled = false);
    document.getElementById('statusPill').textContent = '● LIVE SSH2 NETCONF (127.0.0.1)';
  }
}
refresh();
</script>
</body>
</html>
"""


def make_handler(arena: ArenaRunner):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            pass

        def _send(self, code: int, ctype: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", DASHBOARD_HTML.encode("utf-8"))
            elif self.path == "/api/state":
                self._send(200, "application/json", json.dumps(arena.snapshot()).encode("utf-8"))
            else:
                self._send(404, "text/plain", b"Not Found")

        def do_POST(self) -> None:
            if self.path == "/api/run/healthy":
                data = arena.run_batch(["HEALTHY", "HEALTHY", "HEALTHY"])
            elif self.path == "/api/run/contention":
                data = arena.run_batch(["T1", "T2", "T5"])
            elif self.path == "/api/run/sigkill":
                data = arena.run_batch(["T3c"])
            elif self.path == "/api/run/burst":
                data = arena.run_batch(["HEALTHY", "T1", "T2", "T3c", "T5", "T2", "T1", "T3c"])
            elif self.path == "/api/run/reset":
                data = arena.reset()
            else:
                self._send(404, "application/json", b'{"error":"unknown"}')
                return
            self._send(200, "application/json", json.dumps(data).encode("utf-8"))

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Live AI-RAN Agent Arena over real SSH2 NETCONF")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()

    arena = ArenaRunner()
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer((args.host, args.port), make_handler(arena))
    print(f"Live AI-RAN Agent Arena ready -> http://{args.host}:{args.port} (SSH2 o1-netconfd-rs on 127.0.0.1:{arena.port})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        arena.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
