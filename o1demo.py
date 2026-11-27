#!/usr/bin/env python3
"""
o1demo.py - "Same state, different history" test pack for O1-style NETCONF management.

What this is: a harness that drives one open-source NETCONF server
(netopeer2 + sysrepo) through test cases where an SMO's cell-unlock reply is
lost, then checks which standardized NETCONF mechanisms can tell
"my request did it" apart from "another authorized writer did it".

What this is NOT: an O-RAN O1 interoperability result, a test of any O-RAN
product, or evidence of a standards gap. See DECISION_RULE.md (rule 4).

Fault injection is emulated at the client: the SMO's reply is discarded and
its session is dropped, or its request is never sent. No network-level loss
is involved.
"""
import argparse, csv, datetime as dt, hashlib, json, os, subprocess, sys, time, uuid
import xml.etree.ElementTree as ET
from ncclient import manager
from ncclient.operations import RPCError

HOST, PORT = os.environ.get("NC_HOST", "127.0.0.1"), int(os.environ.get("NC_PORT", "830"))
USERS = {"smo": "smopass", "ops2": "ops2pass"}
NS = "urn:demo:o1:nrcelldu"
NOTIF_NS = "urn:ietf:params:xml:ns:yang:ietf-netconf-notifications"
CELL = "cell-1"
CONFIRM_TIMEOUT = "300"
TARGET = os.environ.get("TARGET", "netopeer2")   # netopeer2 | clixon | rust
CLIXON_CFG = "/usr/local/etc/clixon/o1demo.xml"
RUST_BIN = os.environ.get("RUST_NETCONFD_BIN", "/Users/milanjali/o1-netconfd-rs/target/release/o1-netconfd-rs")
RUST_STATE = os.environ.get("RUST_STATE_FILE", "/tmp/o1-netconfd-rs/state.json")
_DEFAULT_RESTART = {
    "netopeer2": "pkill -x netopeer2-server; sleep 1; netopeer2-server -v1",
    "clixon": f"pkill -x clixon_backend; sleep 1; clixon_backend -f {CLIXON_CFG} -s running -l s",
    "rust": f"pkill -9 -f o1-netconfd-rs || true; sleep 0.4; nohup {RUST_BIN} --listen {HOST}:{PORT} --state-file {RUST_STATE} >/tmp/o1-netconfd-rs/server.log 2>&1 &",
}
RESTART_CMD = os.environ.get("RESTART_CMD", _DEFAULT_RESTART[TARGET])
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results") if TARGET == "netopeer2" else os.path.join(HERE, "results", TARGET)


def cell_xml(state):
    return f"""<config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"><managed-element xmlns="{NS}"><NRCellDU><id>{CELL}</id>
      <attributes><administrativeState>{state}</administrativeState></attributes>
      </NRCellDU></managed-element></config>"""


def log(msg):
    print(f"  {dt.datetime.now().strftime('%H:%M:%S')} {msg}", flush=True)


def connect(user):
    return manager.connect(host=HOST, port=PORT, username=user, password=USERS[user],
                           hostkey_verify=False, look_for_keys=False, allow_agent=False, timeout=15)


def drop(m):
    """Abrupt session loss: no <close-session>, transport torn down."""
    try:
        m._session._channel.close()
    except Exception:
        pass
    try:
        m._session._transport.close()
    except Exception:
        pass


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def oracle_state():
    """Ground truth read on the server, outside NETCONF (root, datastore file or sysrepocfg)."""
    if TARGET == "clixon":
        r = sh("cat /usr/local/var/o1demo/running_db")
    elif TARGET == "rust":
        r = sh(f"{RUST_BIN} --state-file {RUST_STATE} --dump-running")
    else:
        r = sh("sysrepocfg -X -d running -m demo-nrcelldu -f xml")
    if "UNLOCKED" in r.stdout:
        return "UNLOCKED"
    return "LOCKED"


def wait_port(sec=20):
    import socket
    end = time.time() + sec
    while time.time() < end:
        try:
            socket.create_connection((HOST, PORT), 1).close()
            return True
        except OSError:
            time.sleep(0.5)
    return False


def restart_server():
    log("RESTART managed node (netopeer2-server process)")
    sh(RESTART_CMD)
    if not wait_port():
        sys.exit("server did not come back after restart")
    time.sleep(1.5)


def reset(persist_ids=()):
    """Return to a clean baseline: no pending confirmed commit, cell LOCKED."""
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
        body = cell_xml("LOCKED").split(">", 1)[1].replace("</config>", "")
        script = ('<hello xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"><capabilities><capability>urn:ietf:params:netconf:base:1.0</capability></capabilities></hello>]]>]]>'
                  '<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="1"><discard-changes/></rpc>]]>]]>'
                  f'<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="2"><edit-config><target><candidate/></target><config>{body}</config></edit-config></rpc>]]>]]>'
                  '<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="3"><commit/></rpc>]]>]]>')
        open("/tmp/clixon_reset.xml", "w").write(script)
        sh(f"clixon_netconf -f {CLIXON_CFG} -q < /tmp/clixon_reset.xml")
    elif TARGET == "rust":
        m = connect("smo")
        m.edit_config(target="running", config=cell_xml("LOCKED"))
        m.discard_changes()
        m.close_session()
    else:
        with open("/tmp/locked.xml", "w") as f:
            f.write(cell_xml("LOCKED").split(">",1)[1].replace("</config>", ""))
        sh("sysrepocfg --edit=/tmp/locked.xml -d running -m demo-nrcelldu")
        sh("sysrepocfg --copy-from=running -d candidate -m demo-nrcelldu")
    time.sleep(1.2)


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- histories
def history_smo_lost_reply(persist):
    """H1: the SMO's request is applied, then its reply is lost."""
    m = connect("smo")
    sid = m.session_id
    log(f"SMO session {sid}: edit-config candidate -> UNLOCKED")
    m.edit_config(target="candidate", config=cell_xml("UNLOCKED"))
    m.async_mode = True
    log(f"SMO: <commit confirmed persist={persist[:8]}…>  [reply will be discarded]")
    m.commit(confirmed=True, timeout=CONFIRM_TIMEOUT, persist=persist)
    time.sleep(1.5)  # server applies the commit and replies; SMO logic never reads the reply
    drop(m)
    log("SMO session dropped (reply lost)")
    return sid


def history_request_never_sent(competitor):
    """H2: the SMO's request never arrives; another authorized writer makes the same change."""
    m = connect("smo")
    sid = m.session_id
    log(f"SMO session {sid}: request lost before reaching node (never sent)")
    drop(m)
    c = connect(competitor)
    if TARGET == "clixon":   # no :writable-running advertised; use candidate + commit
        log(f"competing writer '{competitor}' session {c.session_id}: edit candidate + commit -> UNLOCKED")
        c.edit_config(target="candidate", config=cell_xml("UNLOCKED")); c.commit()
    else:
        log(f"competing writer '{competitor}' session {c.session_id}: edit-config running -> UNLOCKED")
        c.edit_config(target="running", config=cell_xml("UNLOCKED"))
    csid = c.session_id
    c.close_session()
    return sid, csid


# ---------------------------------------------------------------- evidence
def ev_readback(m):
    root = ET.fromstring(m.get_config(source="running", filter=("subtree",
        f'<managed-element xmlns="{NS}"/>')).data_xml)
    v = root.find(f".//{{{NS}}}administrativeState")
    return v.text if v is not None else "LOCKED"


def ev_persist_probe(m, persist):
    """Confirming commit using the SMO's own persist-id (RFC 6241 §8.4)."""
    try:
        m.discard_changes()
        m.commit(persist_id=persist)
        return "ok", ""
    except RPCError as e:
        return "error", (e.message or str(e)).strip()[:120]


def ev_replay(start_iso, wait=4.0):
    """RFC 5277 replay of RFC 6470 netconf-config-change since start_iso."""
    m = connect("smo")
    events = []
    try:
        m.create_subscription(stream_name="NETCONF", start_time=start_iso)
    except Exception as e:
        m.close_session()
        return [], f"subscription failed: {e}"
    end = time.time() + wait
    while time.time() < end:
        n = m.take_notification(block=True, timeout=1)
        if n is None:
            continue
        x = ET.fromstring(n.notification_xml)
        if x.find(".//{urn:ietf:params:xml:ns:netmod:notification}replayComplete") is not None:
            break
        cc = x.find(f".//{{{NOTIF_NS}}}netconf-config-change")
        if cc is not None:
            targets = [t.text for t in cc.findall(f".//{{{NOTIF_NS}}}target")]
            if not any("managed-element" in (t or "") for t in targets):
                continue
            cb = cc.find(f"{{{NOTIF_NS}}}changed-by")
            ev = {"type": "config-change", "datastore": (cc.findtext(f"{{{NOTIF_NS}}}datastore") or "running")}
            if cb is not None and cb.find(f"{{{NOTIF_NS}}}server") is not None:
                ev["by"] = "server"
            elif cb is not None:
                ev.update(by="session", username=cb.findtext(f"{{{NOTIF_NS}}}username"),
                          session_id=cb.findtext(f"{{{NOTIF_NS}}}session-id"),
                          source_host=cb.findtext(f"{{{NOTIF_NS}}}source-host"))
            else:
                ev["by"] = "absent"
            events.append(ev)
        ccm = x.find(f".//{{{NOTIF_NS}}}netconf-confirmed-commit")
        if ccm is not None:
            events.append({"type": "confirmed-commit",
                           "event": ccm.findtext(f"{{{NOTIF_NS}}}confirm-event"),
                           "username": ccm.findtext(f"{{{NOTIF_NS}}}username")})
    m.close_session()
    return events, ""


# ---------------------------------------------------------------- verdicts
def verdict_readback(state):
    return "ABSENT" if state != "UNLOCKED" else "UNKNOWN"


def verdict_msgid(reply_received):
    return "MINE" if reply_received else "UNKNOWN"


def verdict_persist(state, probe):
    if state != "UNLOCKED":
        return "ABSENT"
    return "MINE" if probe == "ok" else "NOT_MINE"


def verdict_replay(state, events, smo_user, smo_sid, by_session):
    if state != "UNLOCKED":
        return "ABSENT"
    changes = [e for e in events if e["type"] == "config-change" and e.get("datastore") == "running"]
    if not changes:
        return "UNKNOWN"
    last = changes[-1]
    if last["by"] != "session":
        return "UNKNOWN"
    if by_session:
        return "MINE" if last.get("session_id") == str(smo_sid) else "NOT_MINE"
    return "MINE" if last.get("username") == smo_user else "NOT_MINE"


def verdict_probe_raw(probe):
    """Persist-id probe used alone, without read-back: 'ok' claims my commit was still pending."""
    return "MINE" if probe == "ok" else "NOT_MINE_OR_ABSENT"


def score(v, truth):
    if v == "NOT_MINE_OR_ABSENT":
        return "D" if truth in ("NOT_MINE", "ABSENT") else "X"
    if v == "UNKNOWN":
        return "I"
    return "D" if v == truth else "X"


# ---------------------------------------------------------------- tests
def run_test(tid, title):
    print(f"\n=== {tid}: {title}")
    caption(tid)
    t_start = now_iso()
    time.sleep(0.3)
    persist = uuid.uuid4().hex
    rec = {"test": tid, "title": title, "start": t_start, "persist_id": persist}
    reply_received = False
    smo_sid, comp_sid = None, None
    extra = {}

    if tid == "T0":
        m = connect("smo"); smo_sid = m.session_id
        log(f"SMO session {smo_sid}: lock, edit, confirmed commit (persist) — reply received")
        m.lock(target="candidate")
        m.edit_config(target="candidate", config=cell_xml("UNLOCKED"))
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
        c = connect("ops2"); comp_sid = c.session_id
        log(f"ops2 session {comp_sid}: re-applies UNLOCKED after restart")
        if TARGET == "clixon":
            c.edit_config(target="candidate", config=cell_xml("UNLOCKED")); c.commit()
        else:
            c.edit_config(target="running", config=cell_xml("UNLOCKED"))
        c.close_session()
    elif tid == "T3b":
        smo_sid, comp_sid = history_request_never_sent("ops2")
        restart_server()
    elif tid == "T5":
        smo_sid, comp_sid = history_request_never_sent("smo")  # shared account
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

    truth_state = oracle_state()
    if truth_state != "UNLOCKED":
        truth = "ABSENT"
    elif tid in ("T2", "T3b", "T3c", "T5"):
        truth = "NOT_MINE"
    else:
        truth = "MINE"
    rec.update(smo_session=smo_sid, competitor_session=comp_sid, truth_state=truth_state, truth=truth)

    # SMO reconnects and gathers evidence
    m = connect("smo")
    rec["smo_reconnect_session"] = m.session_id
    log(f"SMO reconnects as session {m.session_id}; collecting evidence")
    t0 = time.perf_counter(); state = ev_readback(m); t_rb = time.perf_counter() - t0
    t0 = time.perf_counter()
    probe, probe_err = ev_persist_probe(m, persist) if tid != "T0" else ("ok", "")
    t_pp = time.perf_counter() - t0
    m.close_session()
    t0 = time.perf_counter(); events, rerr = ev_replay(t_start); t_rp = time.perf_counter() - t0
    rec["timing_ms"] = {"readback": round(t_rb * 1000, 1), "persist_probe": round(t_pp * 1000, 1),
                        "replay_total": round(t_rp * 1000, 1)}

    rec.update(readback=state, persist_probe=probe, persist_probe_err=probe_err,
               replay_events=events, replay_error=rerr, **extra)
    sid_reuse = any(e.get("session_id") == str(rec["smo_reconnect_session"]) and e.get("session_id") != str(smo_sid)
                    for e in events if e["type"] == "config-change")
    rec["session_id_collision_in_replay"] = sid_reuse

    v = {
        "M1 read-back": verdict_readback(state),
        "M2 message-id/reply": verdict_msgid(reply_received),
        "M4a RFC6470 replay (username)": verdict_replay(state, events, "smo", smo_sid, by_session=False),
        "M4b RFC6470 replay (session-id)": verdict_replay(state, events, "smo", smo_sid, by_session=True),
        "M5a persist-id probe alone": verdict_probe_raw(probe),
        "M5b persist-id probe + read-back": verdict_persist(state, probe),
    }
    rec["verdicts"] = v
    rec["scores"] = {k: score(x, truth) for k, x in v.items()}
    log(f"truth={truth} (oracle running={truth_state}); read-back={state}; persist-probe={probe} {probe_err}")
    for e in events:
        log(f"  replay: {e}")
    for k in v:
        log(f"  {k:34s} verdict={v[k]:9s} score={rec['scores'][k]}")
    reset([persist])
    return rec


CAPTIONS = {
    "T0": "Control. The SMO's reply arrives, so every mechanism should know the change is the SMO's.",
    "T1": "History 1. The SMO's change is applied, then its reply is lost.",
    "T2": "History 2. The SMO's request never arrives; another authorized writer makes the SAME change. Watch read-back: identical to T1.",
    "T3a": "History 1, then the managed node restarts before the SMO can collect evidence.",
    "T3b": "History 2, then the node restarts.",
    "T3c": "History 1, the restart rolls the change back, then the other writer re-applies it. Watch the persist-id probe.",
    "T5": "History 2, but both writers share one account. Watch username-based identification.",
    "T6": "History 1, then a different principal cancels the SMO's pending commit using the SMO's persist-id.",
}
PAUSE = 0.0


def caption(tid):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default=",".join(t for t, _ in TESTS))
    ap.add_argument("--narrate", type=float, default=0.0, metavar="SECONDS",
                    help="print a plain-language caption before each test and pause this many seconds")
    a = ap.parse_args()
    global PAUSE
    PAUSE = a.narrate
    want = a.tests.split(",")
    rule = open(os.path.join(HERE, "DECISION_RULE.md"), "rb").read()
    print("Decision rule frozen before run, sha256 =", hashlib.sha256(rule).hexdigest())
    print(f"Implementation under test: {TARGET}")
    os.makedirs(OUT, exist_ok=True)
    if not wait_port():
        sys.exit("NETCONF server not reachable")
    reset()
    recs = [run_test(t, title) for t, title in TESTS if t in want]
    json.dump(recs, open(os.path.join(OUT, "evidence.json"), "w"), indent=2)
    mechs = list(recs[0]["scores"].keys())
    with open(os.path.join(OUT, "scores.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["test", "truth"] + mechs)
        for r in recs:
            w.writerow([r["test"], r["truth"]] + [f'{r["verdicts"][k]}/{r["scores"][k]}' for k in mechs])
    md = ["| Test | Truth | " + " | ".join(mechs) + " |", "|---|---|" + "---|" * len(mechs)]
    for r in recs:
        md.append(f'| {r["test"]} | {r["truth"]} | ' + " | ".join(f'{r["scores"][k]} ({r["verdicts"][k]})' for k in mechs) + " |")
    md.append("| T4 | service objective | NOT DEMONSTRATED: needs RAN + PM; part of the RRSA ask |" + " |" * (len(mechs) - 1))
    open(os.path.join(OUT, "scores.md"), "w").write("\n".join(md) + "\n")
    print("\n" + "\n".join(md))
    print("\nD = discriminated, I = indeterminate, X = misattributed. Single implementation: no standards claim (rule 4).")
    import agent
    am = agent.render(recs)
    open(os.path.join(OUT, "agent_ledger.md"), "w").write(am + "\n")
    print("\n" + am)


if __name__ == "__main__":
    main()
