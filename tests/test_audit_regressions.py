#!/usr/bin/env python3
"""
Deterministic pull-request regression suite covering audit issues #1 through #10
in `mgunjan/o1-evidence-demo`.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent  # noqa: E402
import ml_impact  # noqa: E402
import recompute_tables  # noqa: E402
import repeat  # noqa: E402
import scoring  # noqa: E402


class TestAuditRegressions(unittest.TestCase):
    # ---------------- Issue #1 ----------------
    def test_issue_1_unobserved_persist_probe_excluded_from_denominator(self) -> None:
        rec = {
            "test": "T0",
            "title": "Control",
            "truth_state": "UNLOCKED",
            "readback": "UNLOCKED",
            "reply_received": True,
            "persist_probe": "ok",
            "persist_probe_observed": False,
            "timing_ms": {"readback": 50.0, "persist_probe": 0.0, "replay_total": 100.0},
            "replay_complete": True,
            "smo_session": "10",
            "replay_events": [
                {
                    "type": "config-change",
                    "datastore": "running",
                    "by": "session",
                    "username": "smo",
                    "session_id": "10",
                    "targets": ["/demo-nrcelldu:managed-element/NRCellDU[id='cell-1']/attributes/administrativeState"],
                }
            ],
        }
        ev = scoring.evaluate_record(rec)
        self.assertEqual(ev["verdicts"]["M5a persist-id probe alone"], "UNMEASURED")
        self.assertEqual(ev["verdicts"]["M5b persist-id probe + read-back"], "UNMEASURED")
        self.assertEqual(ev["scores"]["M5a persist-id probe alone"], "N/A")
        self.assertEqual(ev["scores"]["M5b persist-id probe + read-back"], "N/A")

        counts = scoring.summarize_counts([ev], lost_reply_only=False)
        self.assertEqual(counts["M5a persist-id probe alone"]["D"], 0)
        self.assertEqual(counts["M5a persist-id probe alone"]["N"], 0)
        self.assertEqual(counts["M5a persist-id probe alone"]["N_A"], 1)

    # ---------------- Issue #2 ----------------
    def test_issue_2_unavailable_oracle_and_missing_readback_never_become_locked(self) -> None:
        valid_locked = (
            '<managed-element xmlns="urn:demo:o1:nrcelldu">'
            "<NRCellDU><id>cell-1</id><attributes><administrativeState>LOCKED</administrativeState></attributes></NRCellDU>"
            "</managed-element>"
        )
        valid_unlocked = valid_locked.replace("LOCKED", "UNLOCKED")

        self.assertEqual(scoring.parse_oracle_output(0, valid_locked), "LOCKED")
        self.assertEqual(scoring.parse_oracle_output(0, valid_unlocked), "UNLOCKED")
        self.assertEqual(scoring.parse_oracle_output(1, valid_locked), "UNAVAILABLE")
        self.assertEqual(scoring.parse_oracle_output(0, ""), "UNAVAILABLE")
        self.assertEqual(scoring.parse_oracle_output(0, "<broken-xml"), "UNAVAILABLE")
        self.assertEqual(scoring.parse_oracle_output(0, "<data/>"), "UNAVAILABLE")

        # Empty NETCONF <data/> or wrong cell must return MISSING -> UNKNOWN (I), never LOCKED -> ABSENT (D)
        self.assertEqual(scoring.parse_cell_state_xml("<data/>", "cell-1"), "MISSING")
        self.assertEqual(scoring.parse_cell_state_xml(valid_locked.replace("cell-1", "cell-2"), "cell-1"), "MISSING")
        self.assertEqual(scoring.verdict_readback("MISSING"), "UNKNOWN")
        self.assertEqual(scoring.verdict_persist("MISSING", "error", observed=True), "UNKNOWN")

        # Unavailable oracle marks record U across all mechanisms and excludes it from N
        unscorable_rec = scoring.evaluate_record({
            "test": "T3a",
            "truth_state": "UNAVAILABLE",
            "readback": "MISSING",
            "persist_probe": "error",
            "persist_probe_observed": True,
            "replay_complete": True,
            "replay_events": [],
        })
        self.assertEqual(unscorable_rec["truth"], "UNAVAILABLE")
        for m in scoring.MECHANISMS:
            self.assertEqual(unscorable_rec["scores"][m], "U")
        totals = scoring.summarize_counts([unscorable_rec], lost_reply_only=True)
        self.assertEqual(totals["M1 read-back"]["U"], 1)
        self.assertEqual(totals["M1 read-back"]["N"], 0)

    # ---------------- Issue #3 ----------------
    def test_issue_3_exact_attribution_graded_separately_from_partial_ownership(self) -> None:
        matrix = [
            ("MINE", "MINE", "D"),
            ("MINE", "NOT_MINE", "X"),
            ("MINE", "ABSENT", "X"),
            ("NOT_MINE", "NOT_MINE", "D"),
            ("NOT_MINE", "MINE", "X"),
            ("ABSENT", "ABSENT", "D"),
            ("ABSENT", "NOT_MINE", "X"),
            ("NOT_MINE_OR_ABSENT", "NOT_MINE", "P"),
            ("NOT_MINE_OR_ABSENT", "ABSENT", "P"),
            ("NOT_MINE_OR_ABSENT", "MINE", "X"),
            ("UNKNOWN", "MINE", "I"),
            ("UNKNOWN", "NOT_MINE", "I"),
            ("UNKNOWN", "ABSENT", "I"),
            ("UNMEASURED", "MINE", "N/A"),
            ("MINE", "UNAVAILABLE", "U"),
        ]
        for verdict, truth, expected_grade in matrix:
            with self.subTest(verdict=verdict, truth=truth):
                self.assertEqual(scoring.grade(verdict, truth), expected_grade)

    # ---------------- Issue #4 ----------------
    def test_issue_4_target_specific_replay_and_replay_complete_requirement(self) -> None:
        events_mixed_cell_and_leaf = [
            {
                "type": "config-change",
                "datastore": "running",
                "by": "session",
                "username": "smo",
                "session_id": "11",
                "targets": ["/demo-nrcelldu:managed-element/NRCellDU[id='cell-1']/attributes/administrativeState"],
            },
            {
                "type": "config-change",
                "datastore": "running",
                "by": "session",
                "username": "ops2",
                "session_id": "12",
                "targets": ["/demo-nrcelldu:managed-element/NRCellDU[id='cell-2']/attributes/administrativeState"],
            },
            {
                "type": "config-change",
                "datastore": "running",
                "by": "session",
                "username": "ops2",
                "session_id": "13",
                "targets": ["/demo-nrcelldu:managed-element/NRCellDU[id='cell-1']/attributes/aiRrmPolicyId"],
            },
        ]
        # Complete replay attributes cell-1/administrativeState to smo (session 11), ignoring cell-2 and aiRrmPolicyId
        v_complete = scoring.verdict_replay(
            "UNLOCKED", events_mixed_cell_and_leaf, True, "smo", "11", by_session=True, cell_id="cell-1"
        )
        self.assertEqual(v_complete, "MINE")

        # Incomplete/timed-out replay (missing <replayComplete/>) MUST return UNKNOWN, never MINE/NOT_MINE
        v_incomplete = scoring.verdict_replay(
            "UNLOCKED", events_mixed_cell_and_leaf, False, "smo", "11", by_session=True, cell_id="cell-1"
        )
        self.assertEqual(v_incomplete, "UNKNOWN")

    # ---------------- Issue #5 ----------------
    def test_issue_5_repeat_driver_target_isolation_and_stale_evidence_rejection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="repeat_test_") as tmp:
            # Plant a stale netopeer2 file in top-level tmp/evidence.json
            stale_rec = scoring.evaluate_record({
                "run_id": "stale-old-run",
                "target_stack": "netopeer2",
                "test": "T1",
                "truth_state": "UNLOCKED",
                "readback": "UNLOCKED",
                "persist_probe": "ok",
                "persist_probe_observed": True,
                "timing_ms": {"readback": 10.0, "persist_probe": 20.0, "replay_total": 30.0},
                "replay_complete": True,
                "smo_session": "1",
                "replay_events": [],
            })
            open(os.path.join(tmp, "evidence.json"), "w").write(json.dumps([stale_rec]))

            # 1. Valid target='rust' runner writes to tmp/rust/evidence.json with matching run_id
            def good_runner(target: str, out_dir: str, run_id: str) -> int:
                r = copy.deepcopy(stale_rec)
                r["run_id"] = run_id
                r["target_stack"] = target
                os.makedirs(out_dir, exist_ok=True)
                open(os.path.join(out_dir, "evidence.json"), "w").write(json.dumps([r]))
                return 0

            runs = repeat.execute_repeats(2, "rust", tmp, runner=good_runner)
            self.assertEqual(len(runs), 2)
            self.assertTrue(os.path.exists(os.path.join(tmp, "rust", "repeat_summary.md")))
            summary_txt = open(os.path.join(tmp, "rust", "repeat_summary.md")).read()
            self.assertIn("Target under test: `rust`", summary_txt)

            # 2. Stale evidence (runner forgets to update evidence.json -> old run_id remains) MUST raise
            def stale_runner(_target: str, _out_dir: str, _run_id: str) -> int:
                return 0

            with self.assertRaisesRegex(RuntimeError, "Stale evidence detected"):
                repeat.execute_repeats(1, "netopeer2", tmp, runner=stale_runner)

            # 3. Non-zero exit code MUST raise
            def failing_runner(_target: str, _out_dir: str, _run_id: str) -> int:
                return 2

            with self.assertRaisesRegex(RuntimeError, "non-zero exit code"):
                repeat.execute_repeats(1, "rust", tmp, runner=failing_runner)

    # ---------------- Issue #6 ----------------
    def test_issue_6_concurrent_isolated_rust_instances_survive_cleanup(self) -> None:
        rust_bin = os.path.abspath(os.path.join(ROOT, "..", "o1-netconfd-rs", "target", "release", "o1-netconfd-rs"))
        if not os.path.exists(rust_bin):
            self.skipTest("Sibling o1-netconfd-rs release binary not present in CI fixture environment")

        def free_port() -> int:
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            p = s.getsockname()[1]
            s.close()
            return p

        d1 = tempfile.mkdtemp(prefix="iso_rust_a_")
        d2 = tempfile.mkdtemp(prefix="iso_rust_b_")
        p1, p2 = free_port(), free_port()
        proc1 = subprocess.Popen([rust_bin, "--listen", f"127.0.0.1:{p1}", "--state-file", os.path.join(d1, "state.json")])
        proc2 = subprocess.Popen([rust_bin, "--listen", f"127.0.0.1:{p2}", "--state-file", os.path.join(d2, "state.json")])
        try:
            time.sleep(0.4)
            self.assertIsNone(proc1.poll())
            self.assertIsNone(proc2.poll())

            # Clean up instance 1 by tracked PID + run_dir; confirm instance 2 and its state survive
            os.kill(proc1.pid, signal.SIGTERM)
            proc1.wait(timeout=3)
            shutil.rmtree(d1, ignore_errors=True)

            self.assertIsNone(proc2.poll())
            self.assertTrue(os.path.exists(os.path.join(d2, "state.json")))
        finally:
            for pr in (proc1, proc2):
                if pr.poll() is None:
                    pr.terminate()
                    pr.wait(timeout=3)
            shutil.rmtree(d1, ignore_errors=True)
            shutil.rmtree(d2, ignore_errors=True)

    # ---------------- Issue #8 ----------------
    def test_issue_8_decision_rule_versions_and_digests_tracked(self) -> None:
        v1_path = os.path.join(ROOT, "DECISION_RULE_v1.md")
        v2_path = os.path.join(ROOT, "DECISION_RULE.md")
        self.assertTrue(os.path.exists(v1_path))
        self.assertTrue(os.path.exists(v2_path))
        summary = json.load(open(os.path.join(ROOT, "results", "reproducible_summary.json")))
        self.assertEqual(summary["decision_rule_v1_sha256"], scoring.file_sha256(v1_path))
        self.assertEqual(summary["decision_rule_v2_sha256"], scoring.file_sha256(v2_path))

    # ---------------- Issue #9 ----------------
    def test_issue_9_ml_impact_benchmark_alignment_and_drift_detection(self) -> None:
        results_dir = os.path.join(ROOT, "results")
        truth, actions = ml_impact.load_benchmark_tables(results_dir)
        ml_impact.verify_benchmark_alignment(actions, results_dir)

        drifted = copy.deepcopy(actions)
        drifted["Rust_provenance"]["rust"]["T3c"] = "CREDIT"
        with self.assertRaisesRegex(ValueError, "drift detected"):
            ml_impact.verify_benchmark_alignment(drifted, results_dir)

        exp = ml_impact.run_experiment(results_dir=results_dir, num_seeds=3, episodes=200, collision_rates=[0.20])
        r20 = exp["results"]["0.20"]["regimes"]
        self.assertEqual(r20["Rust_provenance"]["false_credit_rate"]["mean"], 0.0)
        self.assertGreater(r20["S1_readback"]["false_credit_rate"]["mean"], 0.0)
        self.assertGreater(
            r20["S1_readback"]["policy_learning_regret"]["mean"],
            r20["Rust_provenance"]["policy_learning_regret"]["mean"],
        )

    # ---------------- Issue #10 ----------------
    def test_issue_10_recompute_tables_matches_and_detects_tampered_cell(self) -> None:
        results_dir = os.path.join(ROOT, "results")
        self.assertEqual(recompute_tables.check_derived_match(results_dir), [])

        with tempfile.TemporaryDirectory(prefix="tamper_check_") as tmp:
            copied = os.path.join(tmp, "results")
            shutil.copytree(results_dir, copied)
            scores_md = os.path.join(copied, "scores.md")
            txt = open(scores_md, "r", encoding="utf-8").read()
            open(scores_md, "w", encoding="utf-8").write(txt.replace("D (MINE)", "X (TAMPERED)", 1))
            diffs = recompute_tables.check_derived_match(copied)
            self.assertTrue(any("scores.md" in d for d in diffs), f"Expected mismatch on tampered scores.md, got {diffs}")


if __name__ == "__main__":
    unittest.main()
