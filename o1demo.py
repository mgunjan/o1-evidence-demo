#!/usr/bin/env python3
"""
o1demo.py - "Same state, different history" test pack for O1-style NETCONF management.

Drives an open-source NETCONF server (`netopeer2/sysrepo`, `Clixon`, or `o1-netconfd-rs`)
through paired fault histories where an SMO's cell-unlock reply is lost, then evaluates
which standardized NETCONF mechanisms distinguish "my operation caused UNLOCKED" (`MINE`)
from "another writer caused UNLOCKED" (`NOT_MINE`) or "change not in effect" (`ABSENT`).

See DECISION_RULE.md (v2.0) and scoring.py for the 5-outcome grading contract (D/P/I/X/U).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import signal
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET

from ncclient import manager
from ncclient.operations import RPCError

import agent
import scoring

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("NC_HOST", "127.0.0.1")
PORT = int(os.environ.get("NC_PORT", "830"))
USERS = {"smo": "smopass", "ops2": "ops2pass"}
NS = scoring.DEMO_NS
NOTIF_NS = scoring.NOTIF_NS
CELL = "cell-1"
NOISE_CELL = "cell-2"
CONFIRM_TIMEOUT = "300"

TARGET = os.environ.get("TARGET", "netopeer2")  # netopeer2 | clixon | rust
CLIXON_CFG = os.environ.get("CLIXON_CFG", "/usr/local/etc/clixon/o1demo.xml")
RUST_BIN = os.environ.get(
    "RUST_NETCONFD_BIN",
    os.path.abspath(os.path.join(HERE, "..", "o1-netconfd-rs", "target", "release", "o1-netconfd-rs")),
)
RUST_STATE = os.environ.get("RUST_STATE_FILE", "/tmp/o1-netconfd-rs/state.json")
RUST_PID_FILE = os.environ.get("RUST_PID_FILE", "")
RUST_LOG_FILE = os.environ.get("RUST_LOG_FILE", os.path.join(os.path.dirname(RUST_STATE), "server.log"))


def default_out_dir(target: str) -> str:
    return os.path.join(HERE, "results") if target == "netopeer2" else os.path.join(HERE, "results", target)


def cell_xml(state: str, cell_id: str = CELL) -> str:
    return (
        f'<config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">'
        f'<managed-element xmlns="{NS}"><NRCellDU><id>{cell_id}</id>'
        f"<attributes><administrativeState>{state}</administrativeState></attributes>"
        f"</NRCellDU></managed-element></config>"
    )


def log(msg: str) -> None:
    print(f"  {dt.datetime.now().strftime('%H:%M:%S')} {msg}", flush=True)


def connect(user: str):
    return manager.connect(
        host=HOST,
        port=PORT,
        username=user,
        password=USERS[user],
        hostkey_verify=False,
        look_for_keys=False,
        allow_agent=False,
        timeout=15,
    )


def drop(m) -> None:
    """Abrupt session loss: no <close-session>, transport torn down."""
    try:
        m._session._channel.close()
    except Exception:
        pass
    try:
        m._session._transport.close()
    except Exception:
        pass


def sh(cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def oracle_state(cell_id: str = CELL) -> str:
    """
    Out-of-band ground-truth read on the server, outside NETCONF.
    Returns explicit {'LOCKED', 'UNLOCKED', 'SHUTTINGDOWN'} or 'UNAVAILABLE' on error/missing XML.
    """
    if TARGET == "clixon":
        r = sh("cat /usr/local/var/o1demo/running_db")
    elif TARGET == "rust":
        r = subprocess.run(
            [RUST_BIN, "--state-file", RUST_STATE, "--dump-running"],
            capture_output=True,
            text=True,
        )
    else:
        r = sh("sysrepocfg -X -d running -m demo-nrcelldu -f xml")
    return scoring.parse_oracle_output(r.returncode, r.stdout, cell_id=cell_id)


def wait_port(sec: float = 20.0) -> bool:
    import socket

    end = time.time() + sec
    while time.time() < end:
        try:
            socket.create_connection((HOST, PORT), 1).close()
            return True
        except OSError:
            time.sleep(0.25)
    return False


def _restart_rust_isolated() -> None:
    """Stop only the tracked PID for this invocation (never global pkill) and spawn replacement."""
    if RUST_PID_FILE and os.path.exists(RUST_PID_FILE):
        try:
            old_pid = int(open(RUST_PID_FILE).read().strip())
            os.kill(old_pid, signal.SIGKILL)
        except (ValueError, ProcessLookupError, PermissionError):
            pass
        time.sleep(0.25)
    os.makedirs(os.path.dirname(RUST_LOG_FILE), exist_ok=True)
    log_fh = open(RUST_LOG_FILE, "a")
    proc = subprocess.Popen(
        [RUST_BIN, "--listen", f"{HOST}:{PORT}", "--state-file", RUST_STATE],
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    if RUST_PID_FILE:
        with open(RUST_PID_FILE, "w") as pf:
            pf.write(f"{proc.pid}\n")


def restart_server() -> None:
    log(f"RESTART managed node ({TARGET} server process)")
    override = os.environ.get("RESTART_CMD")
    if override:
        sh(override)
    elif TARGET == "rust":
        _restart_rust_isolated()
    elif TARGET == "clixon":
        sh(f"pkill -x clixon_backend; sleep 1; clixon_backend -f {CLIXON_CFG} -s running -l s")
    else:
        sh("pkill -x netopeer2-server; sleep 1; netopeer2-server -v1")
    if not wait_port():
        sys.exit("server did not come back after restart")
    time.sleep(1.0)


def reset(persist_ids=()) -> None:
    """Return to a clean baseline: no pending confirmed commit, cell-1 and cell-2 LOCKED."""
    try:
        m = connect("smo")
        for p in persist_ids:
            try:
                m.cancel_commit(persist_id=p)
            except Exception:
                pass
        m.close_session()
    except Exception:
        pass
    if TARGET == "clixon":
        body = cell_xml("LOCKED", CELL).split(">", 1)[1].replace("</config>", "")
        script = (
            '<hello xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"><capabilities>'
            "<capability>urn:ietf:params:netconf:base:1.0</capability></capabilities></hello>]]>]]>"
            '<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="1"><discard-changes/></rpc>]]>]]>'
            f'<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="2">'
            f"<edit-config><target><candidate/></target><config>{body}</config></edit-config></rpc>]]>]]>"
            '<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="3"><commit/></rpc>]]>]]>'
        )
        open("/tmp/clixon_reset.xml", "w").write(script)
        sh(f"clixon_netconf -f {CLIXON_CFG} -q < /tmp/clixon_reset.xml")
    elif TARGET == "rust":
        m = connect("smo")
        m.edit_config(target="running", config=cell_xml("LOCKED", CELL))
        m.edit_config(target="running", config=cell_xml("LOCKED", NOISE_CELL))
        m.discard_changes()
        m.close_session()
    else:
        with open("/tmp/locked.xml", "w") as f:
            f.write(cell_xml("LOCKED", CELL).split(">", 1)[1].replace("</config>", ""))
        sh("sysrepocfg --edit=/tmp/locked.xml -d running -m demo-nrcelldu")
        sh("sysrepocfg --copy-from=running -d candidate -m demo-nrcelldu")
    time.sleep(0.8)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- histories
def history_smo_lost_reply(persist: str) -> str:
    """H1: the SMO's request is applied, then its reply is lost."""
    m = connect("smo")
    sid = m.session_id
    log(f"SMO session {sid}: edit-config candidate -> {CELL}=UNLOCKED")
    m.edit_config(target="candidate", config=cell_xml("UNLOCKED", CELL))
    m.async_mode = True
    log(f"SMO: <commit confirmed persist={persist[:8]}…>  [reply will be discarded]")
    m.commit(confirmed=True, timeout=CONFIRM_TIMEOUT, persist=persist)
    time.sleep(1.2)
    drop(m)
    log("SMO session dropped (reply lost)")
    return sid


def history_request_never_sent(competitor: str):
    """H2: the SMO's request never arrives; another authorized writer makes the same change."""
    m = connect("smo")
    sid = m.session_id
    log(f"SMO session {sid}: request lost before reaching node (never sent)")
    drop(m)
    c = connect(competitor)
    if TARGET == "clixon":
        log(f"competing writer '{competitor}' session {c.session_id}: edit candidate + commit -> {CELL}=UNLOCKED")
        c.edit_config(target="candidate", config=cell_xml("UNLOCKED", CELL))
        c.commit()
    else:
        log(f"competing writer '{competitor}' session {c.session_id}: edit-config running -> {CELL}=UNLOCKED")
        c.edit_config(target="running", config=cell_xml("UNLOCKED", CELL))
    csid = c.session_id
    c.close_session()
    return sid, csid


# ---------------------------------------------------------------- evidence
def ev_readback(m, cell_id: str = CELL) -> str:
    """Read `NRCellDU[id == cell_id]` via NETCONF `get-config`; returns 'MISSING' or 'PARSE_ERROR' if absent."""
    try:
        resp = m.get_config(source="running", filter=("subtree", f'<managed-element xmlns="{NS}"/>'))
        return scoring.parse_cell_state_xml(resp.data_xml, cell_id=cell_id)
    except Exception:
        return "MISSING"


def ev_persist_probe(m, persist: str):
    """Confirming commit using the SMO's own persist-id (RFC 6241 §8.4)."""
    try:
        m.discard_changes()
        m.commit(persist_id=persist)
        return "ok", ""
    except RPCError as e:
        return "error", (e.message or str(e)).strip()[:120]


def ev_replay(start_iso: str, wait: float = 4.0):
    """
    RFC 5277 replay of RFC 6470 netconf-config-change since `start_iso`.
    Preserves full per-event `targets` paths and explicitly records whether `<replayComplete/>` arrived.
    """
    m = connect("smo")
    events = []
    replay_complete = False
    try:
        m.create_subscription(stream_name="NETCONF", start_time=start_iso)
    except Exception as e:
        m.close_session()
        return [], False, f"subscription failed: {e}"
    end = time.time() + wait
    try:
        while time.time() < end:
            n = m.take_notification(block=True, timeout=1)
            if n is None:
                continue
            x = ET.fromstring(n.notification_xml)
            if x.find(f".//{scoring.REPLAY_COMPLETE_TAG}") is not None:
                replay_complete = True
                break
            cc = x.find(f".//{{{NOTIF_NS}}}netconf-config-change")
            if cc is not None:
                targets = [(t.text or "").strip() for t in cc.findall(f".//{{{NOTIF_NS}}}target") if (t.text or "").strip()]
                cb = cc.find(f"{{{NOTIF_NS}}}changed-by")
                ev = {
                    "type": "config-change",
                    "datastore": (cc.findtext(f"{{{NOTIF_NS}}}datastore") or "running"),
                    "targets": targets,
                }
                if cb is not None and cb.find(f"{{{NOTIF_NS}}}server") is not None:
                    ev["by"] = "server"
                elif cb is not None:
                    ev.update(
                        by="session",
                        username=cb.findtext(f"{{{NOTIF_NS}}}username"),
                        session_id=cb.findtext(f"{{{NOTIF_NS}}}session-id"),
                        source_host=cb.findtext(f"{{{NOTIF_NS}}}source-host"),
                    )
                else:
                    ev["by"] = "absent"
                events.append(ev)
            ccm = x.find(f".//{{{NOTIF_NS}}}netconf-confirmed-commit")
            if ccm is not None:
                events.append({
                    "type": "confirmed-commit",
                    "event": ccm.findtext(f"{{{NOTIF_NS}}}confirm-event"),
                    "username": ccm.findtext(f"{{{NOTIF_NS}}}username"),
                })
    except Exception as e:
        try:
            m.close_session()
        except Exception:
            pass
        return events, False, f"subscription interrupted: {e}"

    try:
        m.close_session()
    except Exception:
        pass
    err = "" if replay_complete else "replayComplete not received before timeout"
    return events, replay_complete, err


# ---------------------------------------------------------------- tests
def run_test(tid: str, title: str, run_id: str, rule_sha: str) -> dict:
    print(f"\n=== {tid}: {title}")
    caption(tid)
    t_start = now_iso()
    time.sleep(0.25)
    persist = uuid.uuid4().hex
    rec = {
        "run_id": run_id,
        "target_stack": TARGET,
        "capture_rule_file": "DECISION_RULE.md",
        "capture_rule_sha256": rule_sha,
        "grading_rule_version": "2.0",
        "grading_rule_sha256": rule_sha,
        "test": tid,
        "title": title,
        "injected_history": scoring.INJECTED_HISTORIES.get(tid, title),
        "start": t_start,
        "persist_id": persist,
    }
    reply_received = False
    smo_sid, comp_sid = None, None
    extra = {}

    if tid == "T0":
        m = connect("smo")
        smo_sid = m.session_id
        log(f"SMO session {smo_sid}: lock, edit, confirmed commit (persist) — reply received")
        m.lock(target="candidate")
        m.edit_config(target="candidate", config=cell_xml("UNLOCKED", CELL))
        m.commit(confirmed=True, timeout=CONFIRM_TIMEOUT, persist=persist)
        m.unlock(target="candidate")
        reply_received = True
        m.close_session()
    elif tid == "T1":
        smo_sid = history_smo_lost_reply(persist)
    elif tid == "T2":
        smo_sid, comp_sid = history_request_never_sent("ops2")
    elif tid == "T3a":
        smo_sid = history_smo_lost_reply(persist)
        restart_server()
    elif tid == "T3c":
        smo_sid = history_smo_lost_reply(persist)
        restart_server()
        c = connect("ops2")
        comp_sid = c.session_id
        log(f"ops2 session {comp_sid}: re-applies {CELL}=UNLOCKED after restart")
        if TARGET == "clixon":
            c.edit_config(target="candidate", config=cell_xml("UNLOCKED", CELL))
            c.commit()
        else:
            c.edit_config(target="running", config=cell_xml("UNLOCKED", CELL))
        c.close_session()
    elif tid == "T3b":
        smo_sid, comp_sid = history_request_never_sent("ops2")
        restart_server()
    elif tid == "T5":
        smo_sid, comp_sid = history_request_never_sent("smo")
    elif tid == "T6":
        smo_sid = history_smo_lost_reply(persist)
        o = connect("ops2")
        log(f"ops2 session {o.session_id}: <cancel-commit persist-id=SMO's token>")
        try:
            o.cancel_commit(persist_id=persist)
            extra["T6_cancel_by_other_principal"] = "ACCEPTED"
        except RPCError as e:
            extra["T6_cancel_by_other_principal"] = f"REJECTED: {(e.message or '').strip()[:80]}"
        log(f"  -> {extra['T6_cancel_by_other_principal']}")
        o.close_session()
    elif tid == "T7":
        smo_sid = history_smo_lost_reply(persist)
        c = connect("ops2")
        comp_sid = c.session_id
        log(f"ops2 session {comp_sid}: edits unrelated {NOISE_CELL}=UNLOCKED before SMO reconnects")
        if TARGET == "clixon":
            c.edit_config(target="candidate", config=cell_xml("UNLOCKED", NOISE_CELL))
            c.commit()
        else:
            c.edit_config(target="running", config=cell_xml("UNLOCKED", NOISE_CELL))
        c.close_session()

    truth_state = oracle_state(CELL)
    truth = scoring.derive_ground_truth(tid, truth_state)
    rec.update(smo_session=smo_sid, competitor_session=comp_sid, truth_state=truth_state, truth=truth, reply_received=reply_received)

    # SMO reconnects and gathers evidence
    m = connect("smo")
    rec["smo_reconnect_session"] = m.session_id
    log(f"SMO reconnects as session {m.session_id}; collecting evidence")
    t0 = time.perf_counter()
    state = ev_readback(m, CELL)
    t_rb = time.perf_counter() - t0

    t0 = time.perf_counter()
    probe, probe_err = ev_persist_probe(m, persist)
    t_pp = time.perf_counter() - t0
    m.close_session()

    t0 = time.perf_counter()
    events, replay_complete, rerr = ev_replay(t_start)
    t_rp = time.perf_counter() - t0

    rec["timing_ms"] = {
        "readback": round(t_rb * 1000, 1),
        "persist_probe": round(t_pp * 1000, 1),
        "replay_total": round(t_rp * 1000, 1),
    }
    rec.update(
        readback=state,
        persist_probe=probe,
        persist_probe_observed=True,
        persist_probe_err=probe_err,
        replay_complete=replay_complete,
        replay_events=events,
        replay_error=rerr,
        **extra,
    )
    sid_reuse = any(
        e.get("session_id") == str(rec["smo_reconnect_session"])
        and e.get("session_id") != str(smo_sid)
        for e in events
        if e.get("type") == "config-change"
    )
    rec["session_id_collision_in_replay"] = sid_reuse

    rec = scoring.evaluate_record(rec, cell_id=CELL)
    log(f"truth={rec['truth']} (oracle={truth_state}); read-back={state}; persist-probe={probe} {probe_err}; replay_complete={replay_complete}")
    for e in events:
        log(f"  replay: {e}")
    for k, v_val in rec["verdicts"].items():
        log(f"  {k:34s} verdict={v_val:18s} score={rec['scores'][k]}")
    reset([persist])
    return rec


CAPTIONS = {
    "T0": "Control. The SMO's reply arrives, and every probe is genuinely measured on the wire.",
    "T1": "History 1. The SMO's change is applied, then its reply is lost.",
    "T2": "History 2. The SMO's request never arrives; another authorized writer makes the SAME change.",
    "T3a": "History 1, then the managed node restarts before the SMO can collect evidence.",
    "T3b": "History 2, then the node restarts.",
    "T3c": "History 1, the restart rolls the change back, then the other writer re-applies it.",
    "T5": "History 2, but both writers share one account.",
    "T6": "History 1, then a different principal cancels the SMO's pending commit using the SMO's persist-id.",
    "T7": "History 1 on cell-1, then ops2 modifies unrelated cell-2 before SMO reconnects.",
}
PAUSE = 0.0


def caption(tid: str) -> None:
    if tid in CAPTIONS and PAUSE:
        bar = "-" * 78
        print(f"\n{bar}\n  {CAPTIONS[tid]}\n{bar}", flush=True)
        time.sleep(PAUSE)


TESTS = [
    ("T0", "Control: acknowledged success"),
    ("T1", "Lost reply after commit (H1)"),
    ("T2", "Request never applied + competing writer ops2 (H2)"),
    ("T3a", "H1, then managed-node restart before evidence retrieval"),
    ("T3b", "H2, then managed-node restart before evidence retrieval"),
    ("T3c", "H1, restart rolls it back, then ops2 re-applies the same change"),
    ("T5", "H2 with shared credentials (competitor also logs in as smo)"),
    ("T6", "H1, then another principal (ops2) cancels using SMO's persist-id"),
]

OPTIONAL_TESTS = [
    ("T7", "H1 on cell-1, then ops2 unlocks unrelated cell-2 before SMO reconnects"),
]


def main() -> None:
    all_defs = TESTS + OPTIONAL_TESTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default=",".join(t for t, _ in TESTS), help="Comma-separated test IDs (add T7 for multi-cell)")
    ap.add_argument("--narrate", type=float, default=0.0, metavar="SECONDS")
    ap.add_argument("--run-id", default="", help="Optional invocation UUID verified by repeat.py")
    ap.add_argument("--out-dir", default="", help="Optional output directory override")
    a = ap.parse_args()

    global PAUSE
    PAUSE = a.narrate
    run_id = a.run_id or uuid.uuid4().hex
    out_dir = a.out_dir or default_out_dir(TARGET)
    want = [x.strip() for x in a.tests.split(",") if x.strip()]

    rule_sha = scoring.file_sha256(os.path.join(HERE, "DECISION_RULE.md"))
    print("Decision rule v2.0 sha256 =", rule_sha)
    print(f"Implementation under test: {TARGET} (run_id={run_id})")
    os.makedirs(out_dir, exist_ok=True)
    if not wait_port():
        sys.exit("NETCONF server not reachable")
    reset()
    recs = [run_test(t, title, run_id, rule_sha) for t, title in all_defs if t in want]
    with open(os.path.join(out_dir, "evidence.json"), "w") as f:
        json.dump(recs, f, indent=2)
        f.write("\n")
    _, md_path = scoring.write_score_artifacts(out_dir, recs)
    print("\n" + open(md_path).read())
    am = agent.render(recs)
    with open(os.path.join(out_dir, "agent_ledger.md"), "w") as f:
        f.write(am + "\n")
    print("\n" + am)


if __name__ == "__main__":
    main()
