#!/usr/bin/env python3
"""
live_agent_arena.py - Plain-English Visual Live Demo over real SSH2 NETCONF (o1-netconfd-rs).

Runs locally on http://127.0.0.1:8088 with ZERO Wi-Fi dependency.
Every click executes real SSH2 NETCONF sessions (`ncclient`) against a live local O1 server
(`o1-netconfd-rs`) and displays an auditorium-readable 3-step visual storyboard:
  1. What Actually Happened on the Cell Tower (Ground Truth)
  2. What Both Agents See on Reconnect (<get-config> = UNLOCKED)
  3. Side-by-Side Verdict: Standard O-RAN Agent (WRONG CREDIT) vs. Provenance Agent (EXACT)
plus the highlighted real SSH2 wire XML proof.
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
from typing import Any

from ncclient import manager
from ncclient.operations.rpc import RPCError
from ncclient.xml_ import to_ele

HERE = os.path.dirname(os.path.abspath(__file__))
ASSURANCE_DIR = os.environ.get(
    "ASSURANCE_DIR",
    os.path.abspath(os.path.join(HERE, "..", "autonomous-ran-assurance")),
)
if os.path.isdir(ASSURANCE_DIR) and ASSURANCE_DIR not in sys.path:
    sys.path.insert(0, ASSURANCE_DIR)

try:
    from maveric_rf_twin import CellSpec, MavericRfTwin, MavericSouthboundServer, default_cells

    MAVERIC_AVAILABLE = True
except Exception:
    CellSpec = None  # type: ignore[assignment]
    MavericRfTwin = None  # type: ignore[assignment]
    MavericSouthboundServer = None  # type: ignore[assignment]
    default_cells = None  # type: ignore[assignment]
    MAVERIC_AVAILABLE = False

DEMO_NS = "urn:demo:o1:nrcelldu"
NC_NS = "urn:ietf:params:xml:ns:netconf:base:1.0"
NOTIF_NS = "urn:ietf:params:xml:ns:netconf:notification:1.0"

TOWERS = [
    {"id": "cell-1", "label": "Tower 1 · Downtown"},
    {"id": "cell-2", "label": "Tower 2 · Airport"},
    {"id": "cell-3", "label": "Tower 3 · Stadium"},
    {"id": "cell-4", "label": "Tower 4 · Campus"},
]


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
    raise RuntimeError(f"O1 server did not listen on {host}:{port}")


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


def _build_arena_rf_twin():
    if not MAVERIC_AVAILABLE or default_cells is None or CellSpec is None or MavericRfTwin is None:
        return None
    cells = default_cells()
    # Match o1-netconfd-rs initial running state (cell-1 starts LOCKED) so Before->After transitions are real
    c1 = cells["cell-1"]
    cells["cell-1"] = CellSpec(
        cell_id=c1.cell_id,
        x_m=c1.x_m,
        y_m=c1.y_m,
        azimuth_deg=c1.azimuth_deg,
        tx_power_dbm=c1.tx_power_dbm,
        bandwidth_mhz=c1.bandwidth_mhz,
        admin_state="LOCKED",
        rrm_policy_id=c1.rrm_policy_id,
        tilt_deg=c1.tilt_deg,
    )
    if "cell-4" not in cells:
        cells["cell-4"] = CellSpec(
            cell_id="cell-4",
            x_m=320.0,
            y_m=-260.0,
            tx_power_dbm=43.0,
            tilt_deg=6.0,
            azimuth_deg=300.0,
            admin_state="UNLOCKED",
        )
    return MavericRfTwin(cells=cells)


class LiveStoryboardDemo:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.rust_bin = find_rust_binary()
        self.run_dir = tempfile.mkdtemp(prefix="rrsa_storyboard_")
        self.port = pick_free_port()
        self.state_file = os.path.join(self.run_dir, "state.json")
        self.log_file = os.path.join(self.run_dir, "server.log")
        self.southbound_sock = os.path.join(self.run_dir, "maveric.sock")
        self.sb_server = None
        self._start_maveric_southbound()
        self.proc: subprocess.Popen[bytes] | None = None
        self.run_count = 0
        self.restarts = 0
        self.rb_wrong = 0
        self.rb_right = 0
        self.prov_wrong = 0
        self.prov_right = 0
        self.tower_states = {t["id"]: {"state": "LOCKED", "owner": "idle", "highlight": "idle"} for t in TOWERS}
        self.story: dict[str, Any] | None = None
        self.history: list[dict[str, Any]] = []
        self._start_server()

    def _start_maveric_southbound(self) -> None:
        if self.sb_server is not None:
            try:
                self.sb_server.stop()
            except Exception:
                pass
            self.sb_server = None
        twin = _build_arena_rf_twin()
        if twin is not None and MavericSouthboundServer is not None:
            self.sb_server = MavericSouthboundServer(
                self.southbound_sock,
                twin=twin,
                fail_apply_on_sla_breach=False,
            ).start_background()

    def _start_server(self) -> None:
        log_fh = open(self.log_file, "a")
        cmd = [self.rust_bin, "--listen", f"127.0.0.1:{self.port}", "--state-file", self.state_file]
        if self.sb_server is not None:
            cmd.extend(["--southbound-sock", self.southbound_sock])
        self.proc = subprocess.Popen(
            cmd,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        wait_port("127.0.0.1", self.port, timeout_s=5.0)

    def _crash_and_restart(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=3)
        self.restarts += 1
        self._start_server()

    def shutdown(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except Exception:
                self.proc.kill()
        if self.sb_server is not None:
            try:
                self.sb_server.stop()
            except Exception:
                pass
            self.sb_server = None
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
            self._start_maveric_southbound()
            self.run_count = 0
            self.restarts = 0
            self.rb_wrong = 0
            self.rb_right = 0
            self.prov_wrong = 0
            self.prov_right = 0
            self.tower_states = {t["id"]: {"state": "LOCKED", "owner": "idle", "highlight": "idle"} for t in TOWERS}
            self.story = None
            self.history.clear()
            self._start_server()
            return self.snapshot_unlocked()

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return self.snapshot_unlocked()

    def _rf_snapshot(self) -> dict[str, Any] | None:
        if self.sb_server is None:
            return None
        ev = self.sb_server.last_evaluation
        data = ev.to_dict()
        data["southbound_txs"] = len(self.sb_server.tx_log)
        return data

    def snapshot_unlocked(self) -> dict[str, Any]:
        rf = self._rf_snapshot()
        rf_cells = rf.get("cells", {}) if rf else {}
        return {
            "server_port": self.port,
            "server_pid": self.proc.pid if self.proc else None,
            "restarts": self.restarts,
            "run_count": self.run_count,
            "rb_wrong": self.rb_wrong,
            "rb_right": self.rb_right,
            "prov_wrong": self.prov_wrong,
            "prov_right": self.prov_right,
            "rf_twin": rf,
            "towers": [
                {
                    "id": t["id"],
                    "label": t["label"],
                    **self.tower_states[t["id"]],
                    "rf": rf_cells.get(t["id"]),
                }
                for t in TOWERS
            ],
            "story": self.story,
            "history": self.history[:6],
        }

    def run_scenario(self, kind: str) -> dict[str, Any]:
        with self.lock:
            self.run_count += 1
            seq = self.run_count
            tower = TOWERS[(seq - 1) % len(TOWERS)]
            cell_id = tower["id"]
            tower_name = tower["label"]

            # Pre-stage tower to LOCKED (sleeping) over real SSH2 (candidate -> commit so southbound twin syncs)
            with nc_connect(self.port, "smo", "smopass") as pre:
                pre.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "LOCKED"))
                pre.commit()
            rf_before = self._rf_snapshot()

            time.sleep(0.01)
            t0 = utc_now_rfc3339()
            time.sleep(0.01)

            persist_tok = f"confirm-token-{seq}"
            attempted_sid = ""
            ground_truth = "MINE"
            title = ""
            step1_happened = ""

            if kind == "lost_reply":
                title = "Scenario 1: Reply Lost (Agent's Edit Actually Succeeded)"
                with nc_connect(self.port, "smo", "smopass") as m:
                    attempted_sid = str(m.session_id)
                    m.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                    m.commit(confirmed=True, timeout="120", persist=persist_tok)
                ground_truth = "MINE"
                step1_happened = (
                    f"AI Agent (session #{attempted_sid}) sent UNLOCK to {tower_name}. "
                    f"The server applied it cleanly, then the SSH connection dropped before <ok/> came back."
                )

            elif kind == "competing_app":
                title = "Scenario 2: Competing App Acted While Agent Was Disconnected"
                with nc_connect(self.port, "smo", "smopass") as m:
                    attempted_sid = str(m.session_id)
                with nc_connect(self.port, "ops2", "ops2pass") as comp:
                    comp_sid = str(comp.session_id)
                    comp.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                ground_truth = "NOT_MINE"
                step1_happened = (
                    f"AI Agent (session #{attempted_sid}) tried to UNLOCK {tower_name}, but its request dropped before reaching the server. "
                    f"One moment later, a competing controller ('ops2', session #{comp_sid}) unlocked {tower_name} instead!"
                )

            elif kind == "server_crash":
                title = "Scenario 3: O1 Server Crashed & Restarted Mid-Commit, Then Another App Acted"
                with nc_connect(self.port, "smo", "smopass") as m:
                    attempted_sid = str(m.session_id)
                    m.edit_config(target="candidate", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                    m.commit(confirmed=True, timeout="120", persist=persist_tok)
                self._crash_and_restart()
                with nc_connect(self.port, "ops2", "ops2pass") as comp:
                    comp_sid = str(comp.session_id)
                    comp.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                ground_truth = "NOT_MINE"
                step1_happened = (
                    f"AI Agent (session #{attempted_sid}) started a confirmed commit on {tower_name}. "
                    f"The O1 server CRASHED & RESTARTED (rolling back the agent's commit), and competing app 'ops2' (session #{comp_sid}) unlocked {tower_name}!"
                )

            elif kind == "shared_login":
                title = "Scenario 4: Two Different Apps Sharing One 'smo' Login Account"
                with nc_connect(self.port, "smo", "smopass") as m:
                    attempted_sid = str(m.session_id)
                with nc_connect(self.port, "smo", "smopass") as other_smo:
                    other_sid = str(other_smo.session_id)
                    other_smo.edit_config(target="running", config=build_cell_edit_xml(cell_id, "UNLOCKED"))
                ground_truth = "NOT_MINE"
                step1_happened = (
                    f"AI Agent (session #{attempted_sid}) dropped before sending its edit. "
                    f"A DIFFERENT app sharing the exact same 'smo' username (session #{other_sid}) unlocked {tower_name}!"
                )

            # Reconnect over real SSH2 and collect BOTH agents' evidence
            with nc_connect(self.port, "smo", "smopass") as ver:
                cfg_xml = ver.get_config(source="running").data_xml
                readback_state = parse_cell_state(cfg_xml, cell_id)
                try:
                    ver.commit(persist_id=persist_tok)
                    probe_result = "Confirmed (<ok/>)"
                except RPCError as err:
                    probe_result = f"Rejected ({err.tag})"

            replayed = replay_config_changes(self.port, t0)
            needle = f"NRCellDU[id='{cell_id}']"
            matching = [
                e for e in replayed
                if e.get("type") == "config-change"
                and any(needle in t for t in e.get("targets", []))
            ]
            last_ev = matching[-1] if matching else None
            saw_server_rollback = any(e.get("by") == "server" for e in matching)

            # Left Agent (State Read-Back): only sees UNLOCKED
            rb_thinks_mine = (readback_state == "UNLOCKED")
            rb_is_wrong = rb_thinks_mine and (ground_truth != "MINE")
            if rb_is_wrong:
                self.rb_wrong += 1
            else:
                self.rb_right += 1

            # Right Agent (RFC 6470 + 5277 Session-ID Replay): checks real wire session-id
            wire_user = last_ev.get("username", "unknown") if last_ev else "none"
            wire_sid = last_ev.get("session_id", "none") if last_ev else "none"
            prov_thinks_mine = (wire_sid == attempted_sid and readback_state == "UNLOCKED")
            prov_is_wrong = (prov_thinks_mine != (ground_truth == "MINE"))
            if prov_is_wrong:
                self.prov_wrong += 1
            else:
                self.prov_right += 1

            self.tower_states[cell_id] = {
                "state": readback_state,
                "owner": f"{wire_user} (session #{wire_sid})",
                "highlight": "err" if rb_is_wrong else "ok",
            }

            wire_summary_lines = [
                f"<get-config> reply:  {cell_id} administrativeState = {readback_state}",
                f"RFC 6470 session log:  changed-by username='{wire_user}', session-id='{wire_sid}'  (AI Agent was session-id='{attempted_sid}')",
                f"Confirmed-commit probe:  {probe_result}",
            ]
            rf_now = self._rf_snapshot()
            if rf_now is not None:
                sla_str = "PASS" if rf_now["coverage_sla_ok"] else "VIOLATION"
                twin_label = (
                    "LF Connectivity MAVERIC (maveric-radp)"
                    if rf_now["backend"] == "maveric-radp"
                    else "3GPP RF Digital Twin (builtin-3gpp-rf · MAVERIC-compatible)"
                )
                delta_str = ""
                if rf_before is not None:
                    b_sla = "PASS" if rf_before["coverage_sla_ok"] else "BREACH"
                    delta_str = (
                        f"  [Before LOCKED: weak-cov={rf_before['weak_coverage_pct']}%, "
                        f"DL={rf_before['total_dl_thp_mbps']} Mbps ({b_sla}) -> After UNLOCKED: "
                        f"weak-cov={rf_now['weak_coverage_pct']}%, DL={rf_now['total_dl_thp_mbps']} Mbps ({sla_str})]"
                    )
                wire_summary_lines.append(
                    f"{twin_label}:  mean SINR={rf_now['mean_sinr_db']} dB, "
                    f"AF_UNIX txs={rf_now['southbound_txs']}{delta_str}"
                )
            if saw_server_rollback:
                wire_summary_lines.insert(
                    1,
                    "RFC 6470 crash log:    <changed-by><server/></changed-by>  (server rolled back agent's commit on restart)",
                )

            self.story = {
                "seq": seq,
                "tower": tower_name,
                "title": title,
                "ground_truth": "YES — It Was the AI Agent's Change" if ground_truth == "MINE" else "NO — Another App Caused This Change!",
                "ground_truth_is_mine": ground_truth == "MINE",
                "step1_happened": step1_happened,
                "step2_readback": f"Both agents reconnect over SSH2 and read: {tower_name} = {readback_state}.",
                "rb_headline": (
                    "WRONG DECISION: \"My Change Worked!\""
                    if rb_is_wrong
                    else "CORRECT (By Luck): \"My Change Worked!\""
                ),
                "rb_detail": (
                    f"Because {tower_name} reads UNLOCKED, the standard agent falsely credits itself for '{wire_user}'s action—corrupting its AI policy and audit log!"
                    if rb_is_wrong
                    else f"{tower_name} reads UNLOCKED, so read-back guesses 'success'—it cannot actually tell whether it or another app wrote it."
                ),
                "rb_is_wrong": rb_is_wrong,
                "prov_headline": (
                    "EXACT VERDICT: \"Confirmed — My Session Made This Change\""
                    if prov_thinks_mine
                    else f"CAUGHT IT: \"NOT My Change — '{wire_user}' (session #{wire_sid}) Did It!\""
                ),
                "prov_detail": (
                    f"Session log matches AI Agent's exact session #{attempted_sid} and confirmed-commit probe returned <ok/>. Safe to credit AI policy."
                    if prov_thinks_mine
                    else f"Session log shows session #{wire_sid} ('{wire_user}'), NOT agent's session #{attempted_sid}. Raises alert & protects AI policy from false credit!"
                ),
                "wire_proof": "\n".join(wire_summary_lines),
                "raw_notif_xml": last_ev["raw_xml"] if last_ev else "",
                "rf_before": rf_before,
                "rf_after": rf_now,
            }
            self.history.insert(
                0,
                {
                    "seq": seq,
                    "tower": tower_name,
                    "title": title.split(": ", 1)[-1],
                    "author": f"{wire_user} (#{wire_sid})",
                    "rb_wrong": rb_is_wrong,
                },
            )
            return self.snapshot_unlocked()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Live O1 Causal Provenance Demo (Real SSH2 NETCONF)</title>
<style>
  :root {
    --bg: #081020; --panel: #101b33; --panel2: #182747; --border: #283c66;
    --text: #f8fafc; --muted: #94a3b8; --gold: #f09b36; --teal: #2dd4bf; --red: #fb7185; --blue: #38bdf8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; padding: 18px 24px; }
  header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 14px; }
  h1 { font-size: 22px; font-weight: 800; }
  h1 span { color: var(--gold); }
  .sub { font-size: 13px; color: var(--muted); margin-top: 3px; }
  .score-pills { display: flex; gap: 10px; }
  .pill { padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 800; }
  .pill.bad { background: rgba(251,113,133,0.16); border: 1.5px solid var(--red); color: var(--red); }
  .pill.good { background: rgba(45,212,191,0.16); border: 1.5px solid var(--teal); color: var(--teal); }
  .controls { display: grid; grid-template-columns: repeat(4, 1fr) auto; gap: 10px; margin-bottom: 14px; }
  button { background: var(--panel2); color: var(--text); border: 1.5px solid var(--blue); padding: 11px 12px; border-radius: 9px; font-size: 13.5px; font-weight: 700; cursor: pointer; text-align: left; }
  button:hover { filter: brightness(1.16); }
  button:disabled { opacity: 0.45; cursor: wait; }
  button.warn { border-color: var(--gold); }
  button.danger { border-color: var(--red); }
  button.reset { border-color: var(--muted); color: var(--muted); text-align: center; padding: 11px 16px; }
  button small { display: block; font-size: 11px; color: var(--muted); font-weight: 500; margin-top: 2px; }
  .rfbar { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; background: var(--panel); border: 1.5px solid var(--teal); border-radius: 10px; padding: 9px 14px; margin-bottom: 14px; font-size: 13px; }
  .rfbar .rfbadge { font-weight: 800; color: var(--teal); text-transform: uppercase; letter-spacing: 0.4px; }
  .rfbar .rfbad { color: var(--red); font-weight: 800; }
  .rfbar .rfok { color: var(--teal); font-weight: 800; }
  .towers { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
  .tower { background: var(--panel); border: 1.5px solid var(--border); border-radius: 10px; padding: 10px 12px; }
  .tower.err { border-color: var(--red); }
  .tower.ok { border-color: var(--teal); }
  .tower .tname { font-size: 13.5px; font-weight: 800; }
  .tower .tmeta { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .story { background: var(--panel); border: 1.5px solid var(--border); border-radius: 12px; padding: 16px 18px; margin-bottom: 14px; }
  .story-hdr { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
  .story-hdr h2 { font-size: 19px; color: var(--gold); }
  .truth-badge { font-size: 13px; font-weight: 800; padding: 5px 12px; border-radius: 6px; background: var(--panel2); }
  .steps { display: grid; grid-template-columns: 1.35fr 1fr; gap: 12px; margin-bottom: 14px; }
  .step { background: var(--panel2); border-radius: 8px; padding: 12px 14px; }
  .step .k { font-size: 11px; font-weight: 800; color: var(--gold); text-transform: uppercase; letter-spacing: 0.5px; }
  .step p { font-size: 14.5px; line-height: 1.45; margin-top: 5px; }
  .verdicts { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .vcard { border-radius: 10px; padding: 14px 16px; border: 2px solid var(--border); }
  .vcard.wrong { background: rgba(251,113,133,0.12); border-color: var(--red); }
  .vcard.right { background: rgba(45,212,191,0.12); border-color: var(--teal); }
  .vcard.neutral { background: var(--panel2); border-color: var(--gold); }
  .vcard .who { font-size: 12px; text-transform: uppercase; color: var(--muted); font-weight: 800; }
  .vcard .big { font-size: 19px; font-weight: 900; margin: 6px 0; }
  .vcard.wrong .big { color: var(--red); }
  .vcard.right .big { color: var(--teal); }
  .vcard.neutral .big { color: var(--gold); }
  .vcard p { font-size: 14px; line-height: 1.45; color: #e2e8f0; }
  .wire { background: #050a14; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
  .wire h3 { font-size: 12px; color: var(--blue); text-transform: uppercase; margin-bottom: 6px; }
  pre { font-family: Menlo, monospace; font-size: 12.5px; color: #cbd5e1; white-space: pre-wrap; line-height: 1.5; }
  details { margin-top: 8px; }
  summary { font-size: 12px; color: var(--muted); cursor: pointer; }
  .empty { text-align: center; padding: 36px 12px; color: var(--muted); font-size: 16px; }
</style>
</head>
<body>
<header>
  <div>
    <h1><span>Live O1 Provenance Demo</span> · Same Cell State, Opposite Truth</h1>
    <div class="sub" id="srvMeta">Live local O1 NETCONF-over-SSH server ready</div>
  </div>
  <div class="score-pills">
    <div class="pill bad" id="pillRb">Read-Back Errors: 0</div>
    <div class="pill good" id="pillProv">Session-Replay Errors: 0</div>
  </div>
</header>

<section class="controls">
  <button onclick="run('lost_reply')">1. Reply Lost (Agent Succeeded)<small>SSH drops after agent unlocks cell</small></button>
  <button class="warn" onclick="run('competing_app')">2. Competing App Acted<small>Agent drops; 'ops2' unlocks same cell</small></button>
  <button class="danger" onclick="run('server_crash')">3. Server Crash &amp; Restart<small>Kills O1 server mid-commit; 'ops2' acts</small></button>
  <button class="warn" onclick="run('shared_login')">4. Shared 'smo' Account<small>Two apps share one SSH username</small></button>
  <button class="reset" onclick="run('reset')">Reset</button>
</section>

<section class="rfbar" id="rfBar" style="display:none;"></section>

<section class="towers" id="towers"></section>

<section class="story" id="storyBox">
  <div class="empty">Click <b>Button 1</b> then <b>Button 2</b> above to run live SSH2 NETCONF sessions and compare both agents side-by-side.</div>
</section>

<section class="wire">
  <h3>Live SSH2 Wire Evidence (Captured Directly From Local O1 Server)</h3>
  <pre id="wireProof">No SSH2 session run yet. Click any scenario above to inspect live wire output.</pre>
  <details>
    <summary>Show raw RFC 6470 &lt;netconf-config-change&gt; XML packet</summary>
    <pre id="rawXml" style="margin-top:6px;font-size:11px;color:#94a3b8;"></pre>
  </details>
</section>

<script>
function render(d) {
  document.getElementById('srvMeta').textContent =
    `Real SSH2 NETCONF Server on 127.0.0.1:${d.server_port} (PID ${d.server_pid}) · Live Scenarios Run: ${d.run_count} · Live Server Restarts: ${d.restarts}`;
  document.getElementById('pillRb').textContent = `Read-Back Wrong Credits: ${d.rb_wrong}`;
  document.getElementById('pillProv').textContent = `Session-Replay Wrong Credits: ${d.prov_wrong}`;

  const rfBar = document.getElementById('rfBar');
  if (d.rf_twin) {
    const r = d.rf_twin;
    const slaCls = r.coverage_sla_ok ? 'rfok' : 'rfbad';
    const slaTxt = r.coverage_sla_ok ? 'Q3 SLA OK' : 'Q3 SLA BREACH';
    const twinTitle = r.backend === 'maveric-radp'
      ? 'LF Connectivity MAVERIC Digital Twin (maveric-radp)'
      : '3GPP RF Digital Twin (builtin-3gpp-rf · MAVERIC-compatible)';
    const deltaHtml = (d.story && d.story.rf_before && d.story.rf_after)
      ? `<span>Last Transition: <b>${d.story.rf_before.weak_coverage_pct}% → ${d.story.rf_after.weak_coverage_pct}%</b> weak-cov, <b>${d.story.rf_before.total_dl_thp_mbps} → ${d.story.rf_after.total_dl_thp_mbps} Mbps</b></span>`
      : '';
    rfBar.style.display = 'flex';
    rfBar.innerHTML =
      `<span class="rfbadge">${twinTitle}</span>` +
      `<span>Mean SINR: <b>${r.mean_sinr_db} dB</b></span>` +
      `<span>Total DL: <b>${r.total_dl_thp_mbps} Mbps</b></span>` +
      `<span>Weak Coverage: <b>${r.weak_coverage_pct}%</b></span>` +
      `<span class="${slaCls}">${slaTxt}</span>` +
      deltaHtml +
      `<span style="color:var(--muted)">AF_UNIX Southbound Txs: <b>${r.southbound_txs}</b></span>`;
  } else {
    rfBar.style.display = 'none';
  }

  document.getElementById('towers').innerHTML = d.towers.map(t => {
    const rfLine = t.rf
      ? `<div class="tmeta">RF Twin: <b>${t.rf.mean_sinr_db.toFixed(1)} dB</b> SINR · <b>${t.rf.dl_throughput_mbps.toFixed(1)} Mbps</b> · ${t.rf.attached_ues} UEs</div>`
      : '';
    return `<div class="tower ${t.highlight}">
       <div class="tname">${t.label}</div>
       <div class="tmeta">State: <b>${t.state}</b> · Last Writer: <b>${t.owner}</b></div>
       ${rfLine}
     </div>`;
  }).join('');

  if (!d.story) {
    document.getElementById('storyBox').innerHTML =
      `<div class="empty">Click <b>Button 1</b> then <b>Button 2</b> above to run live SSH2 NETCONF sessions and compare both agents side-by-side.</div>`;
    document.getElementById('wireProof').textContent = 'No SSH2 session run yet.';
    document.getElementById('rawXml').textContent = '';
    return;
  }

  const s = d.story;
  const rbClass = s.rb_is_wrong ? 'wrong' : 'neutral';
  document.getElementById('storyBox').innerHTML = `
    <div class="story-hdr">
      <h2>${s.title}</h2>
      <div class="truth-badge">Ground Truth: ${s.ground_truth}</div>
    </div>
    <div class="steps">
      <div class="step">
        <div class="k">Step 1 · What Actually Happened on ${s.tower}</div>
        <p>${s.step1_happened}</p>
      </div>
      <div class="step">
        <div class="k">Step 2 · What Both Agents Read on Reconnect</div>
        <p>${s.step2_readback}</p>
      </div>
    </div>
    <div class="verdicts">
      <div class="vcard ${rbClass}">
        <div class="who">Today's Standard O-RAN Agent (&lt;get-config&gt; Read-Back)</div>
        <div class="big">${s.rb_headline}</div>
        <p>${s.rb_detail}</p>
      </div>
      <div class="vcard right">
        <div class="who">Causal-Provenance Agent (RFC 6470 + 5277 Session Replay)</div>
        <div class="big">${s.prov_headline}</div>
        <p>${s.prov_detail}</p>
      </div>
    </div>`;
  document.getElementById('wireProof').textContent = s.wire_proof;
  document.getElementById('rawXml').textContent = (s.raw_notif_xml || '').replace(/></g, '>\n<');
}

async function refresh() {
  const res = await fetch('/api/state');
  render(await res.json());
}
async function run(kind) {
  const btns = document.querySelectorAll('button');
  btns.forEach(b => b.disabled = true);
  try {
    const res = await fetch('/api/run/' + kind, { method: 'POST' });
    render(await res.json());
  } finally {
    btns.forEach(b => b.disabled = false);
  }
}
refresh();
</script>
</body>
</html>
"""


def make_handler(demo: LiveStoryboardDemo):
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
                self._send(200, "text/html; charset=utf-8", HTML_PAGE.encode("utf-8"))
            elif self.path == "/api/state":
                self._send(200, "application/json", json.dumps(demo.snapshot()).encode("utf-8"))
            else:
                self._send(404, "text/plain", b"Not Found")

        def do_POST(self) -> None:
            if self.path == "/api/run/reset":
                data = demo.reset()
            elif self.path.startswith("/api/run/"):
                kind = self.path.split("/api/run/", 1)[1]
                if kind not in ("lost_reply", "competing_app", "server_crash", "shared_login"):
                    self._send(404, "application/json", b'{"error":"unknown"}')
                    return
                data = demo.run_scenario(kind)
            else:
                self._send(404, "application/json", b'{"error":"unknown"}')
                return
            self._send(200, "application/json", json.dumps(data).encode("utf-8"))

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Live Plain-English O1 Provenance Demo over real SSH2 NETCONF")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()

    demo = LiveStoryboardDemo()
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer((args.host, args.port), make_handler(demo))
    print(f"Live O1 Provenance Demo ready -> http://{args.host}:{args.port} (SSH2 on 127.0.0.1:{demo.port})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        demo.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
