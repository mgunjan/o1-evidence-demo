#!/usr/bin/env python3
"""
demo_two_histories.py - Under-90-second live stage showcase for IEEE RRSA.

Runs the post-commit lost-reply pair side by side against an isolated `o1-netconfd-rs`
instance:
  - Run A (History H1): SMO's confirmed commit unlocked cell-1; reply was lost.
  - Run B (History H2): SMO's request never arrived; competing writer `ops2` unlocked cell-1.

Displays side-by-side:
  1. Independent out-of-band oracle state (`UNLOCKED` in both)
  2. NETCONF `get-config(running)` read-back (`UNLOCKED` in both)
  3. The exact recovered `RFC 6470` + `persist-id` provenance record that flips the verdict
     from `MINE -> CREDIT` to `NOT_MINE -> ALERT`.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def pick_free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main() -> int:
    rust_dir = os.environ.get("RUST_DIR", os.path.abspath(os.path.join(HERE, "..", "o1-netconfd-rs")))
    rust_bin = os.environ.get("RUST_NETCONFD_BIN", os.path.join(rust_dir, "target", "release", "o1-netconfd-rs"))
    if not os.path.exists(rust_bin):
        subprocess.run(["cargo", "build", "--release", "--manifest-path", os.path.join(rust_dir, "Cargo.toml")], check=True)

    run_dir = tempfile.mkdtemp(prefix="rrsa_side_by_side_")
    port = pick_free_port()
    state_file = os.path.join(run_dir, "state.json")
    pid_file = os.path.join(run_dir, "server.pid")
    log_file = os.path.join(run_dir, "server.log")
    out_dir = os.path.join(run_dir, "results")

    proc = subprocess.Popen(
        [rust_bin, "--listen", f"127.0.0.1:{port}", "--state-file", state_file],
        stdout=open(log_file, "w"),
        stderr=subprocess.STDOUT,
    )
    open(pid_file, "w").write(f"{proc.pid}\n")

    try:
        env = dict(
            os.environ,
            TARGET="rust",
            NC_HOST="127.0.0.1",
            NC_PORT=str(port),
            RUST_NETCONFD_BIN=rust_bin,
            RUST_STATE_FILE=state_file,
            RUST_PID_FILE=pid_file,
            RUST_LOG_FILE=log_file,
        )
        subprocess.run(
            [sys.executable, os.path.join(HERE, "o1demo.py"), "--tests", "T1,T2", "--out-dir", out_dir],
            env=env,
            check=True,
        )
        recs = {r["test"]: r for r in json.load(open(os.path.join(out_dir, "evidence.json")))}
        t1, t2 = recs["T1"], recs["T2"]

        def last_change(r: dict) -> str:
            ccs = [e for e in r["replay_events"] if e.get("type") == "config-change"]
            if not ccs:
                return "none"
            c = ccs[-1]
            return f"user={c.get('username')} session-id={c.get('session_id')} target={c.get('targets', [''])[0]}"

        rows = [
            ("Injected Fault History", "H1: SMO commit applied, reply lost", "H2: SMO dropped, ops2 unlocked cell-1"),
            ("Out-of-Band Server Oracle", t1["truth_state"], t2["truth_state"]),
            ("NETCONF get-config Read-Back", t1["readback"], t2["readback"]),
            ("M1 State Read-Back Verdict", f"{t1['verdicts']['M1 read-back']} (score {t1['scores']['M1 read-back']})", f"{t2['verdicts']['M1 read-back']} (score {t2['scores']['M1 read-back']})"),
            ("SMO Session ID Before Drop", str(t1["smo_session"]), str(t2["smo_session"])),
            ("Recovered RFC 6470 Record", last_change(t1), last_change(t2)),
            ("Confirming persist-id Probe", t1["persist_probe"], f"{t2['persist_probe']} ({t2['persist_probe_err'][:32]})"),
            ("M4b / M5b Causal Verdict", f"{t1['verdicts']['M4b RFC6470 replay (session-id)']} -> CREDIT", f"{t2['verdicts']['M4b RFC6470 replay (session-id)']} -> ALERT"),
        ]

        print("\n" + "=" * 108)
        print("  SIDE-BY-SIDE CAUSAL PROVENANCE DEMO (o1-netconfd-rs over SSH2)")
        print("=" * 108)
        print(f"  {'Observation / Layer':30s} | {'Run A (T1 — History H1)':35s} | {'Run B (T2 — History H2)':35s}")
        print("-" * 108)
        for label, col_a, col_b in rows:
            print(f"  {label:30s} | {col_a:35s} | {col_b:35s}")
        print("=" * 108 + "\n")
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            pass
        shutil.rmtree(run_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
