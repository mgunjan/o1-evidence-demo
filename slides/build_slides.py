#!/usr/bin/env python3
"""
Generate the IEEE RRSA 2026 Closing-Anchor presentation deck:
  - slides/Gunjan_RRSA_2026_slides.pptx
  - slides/Gunjan_RRSA_2026_slides.pdf  (via LibreOffice /opt/homebrew/bin/soffice)
"""
import os
import subprocess
import pypdfium2 as pdfium
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAPER = os.path.join(ROOT, "paper")

# Palette matching executive IEEE RRSA aesthetic
NAVY = RGBColor(0x11, 0x21, 0x3D)
CREAM = RGBColor(0xF7, 0xF5, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
CARD_BORDER = RGBColor(0xD8, 0xD4, 0xCA)
AMBER = RGBColor(0xC8, 0x64, 0x19)
GOLD = RGBColor(0xF0, 0x9B, 0x36)
TEAL = RGBColor(0x0E, 0x6B, 0x6B)
RED = RGBColor(0xA8, 0x24, 0x24)
RED_SOFT = RGBColor(0xFA, 0xE6, 0xE6)
TEAL_SOFT = RGBColor(0xE4, 0xF3, 0xF1)
INK = RGBColor(0x14, 0x22, 0x38)
MUTED = RGBColor(0x4E, 0x59, 0x69)
LIGHT_TEXT = RGBColor(0xD6, 0xDF, 0xEC)
HEADER_GRAY = RGBColor(0xE9, 0xE6, 0xDE)

FONT = "Helvetica Neue"
MONO = "Menlo"


def render_pdf_to_png(pdf_path, png_path, scale=3.0):
    doc = pdfium.PdfDocument(pdf_path)
    page = doc[0]
    bmp = page.render(scale=scale)
    pil_img = bmp.to_pil()
    pil_img.save(png_path)
    return png_path


def set_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text(slide, x, y, w, h, text, size=18, color=INK, bold=False, font=FONT, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(2)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_header(slide, kicker, title, dark=False):
    set_bg(slide, NAVY if dark else CREAM)
    add_text(slide, 0.75, 0.50, 11.8, 0.35, kicker.upper(), size=11.5,
             color=(GOLD if dark else AMBER), bold=True)
    add_text(slide, 0.75, 0.85, 11.8, 1.05, title, size=29,
             color=(WHITE if dark else INK), bold=True)


def add_footer(slide, text, dark=False):
    add_text(slide, 0.75, 6.95, 11.8, 0.35, text, size=10.5,
             color=(LIGHT_TEXT if dark else MUTED))


def add_card(slide, x, y, w, h, kicker, heading, body, border_color=CARD_BORDER, fill_color=CARD_BG, kicker_color=AMBER):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.color.rgb = border_color
    shp.line.width = Pt(1.25)
    shp.adjustments[0] = 0.03

    cy = y + 0.16
    if kicker:
        add_text(slide, x + 0.22, cy, w - 0.44, 0.28, kicker, size=11, color=kicker_color, bold=True)
        cy += 0.28
    add_text(slide, x + 0.22, cy, w - 0.44, 0.54, heading, size=15.8, color=INK, bold=True)
    cy += 0.60
    add_text(slide, x + 0.22, cy, w - 0.44, h - (cy - y) - 0.14, body, size=13.0, color=MUTED)


def add_banner(slide, x, y, w, h, text, fill_color=NAVY, text_color=WHITE, size=14.5, mono=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.fill.background()
    shp.adjustments[0] = 0.04
    tb = slide.shapes.add_textbox(Inches(x + 0.25), Inches(y + 0.08), Inches(w - 0.5), Inches(h - 0.16))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.name = MONO if mono else FONT
    r.font.size = Pt(size)
    r.font.bold = not mono
    r.font.color.rgb = text_color


def add_styled_table(slide, x, y, w, h, col_widths, headers, rows, font_size=12.2):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tbl_shape.table
    for idx, cw in enumerate(col_widths):
        tbl.columns[idx].width = Inches(cw)

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = HEADER_GRAY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h_text
        r.font.name = FONT
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = INK

    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if isinstance(val, tuple):
                txt, kind = val
            else:
                txt, kind = val, "normal"

            if kind == "bad":
                cell.fill.fore_color.rgb = RED_SOFT
                fg, bld = RED, True
            elif kind == "good":
                cell.fill.fore_color.rgb = TEAL_SOFT
                fg, bld = TEAL, True
            elif kind == "bold":
                cell.fill.fore_color.rgb = WHITE
                fg, bld = INK, True
            else:
                cell.fill.fore_color.rgb = WHITE
                fg, bld = (INK if c_idx == 0 else MUTED), (c_idx == 0)

            p = cell.text_frame.paragraphs[0]
            if len(headers) >= 6 and c_idx >= 1:
                p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = txt
            r.font.name = FONT
            r.font.size = Pt(font_size)
            r.font.bold = bld
            r.font.color.rgb = fg
    return tbl


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    ml_png = os.path.join(HERE, "_fig_ml_impact_slide.png")
    render_pdf_to_png(os.path.join(PAPER, "fig_ml_impact.pdf"), ml_png, scale=3.2)

    # ---------------- Slide 1: Hero Title ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.35, 11.6, 0.4,
             "IEEE OPEN RAN, 6G WORKSHOP & RRSA SUMMIT · 2 DECEMBER 2026 · CLOSING ANCHOR",
             size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.85, 11.6, 1.9,
             "From State Management to Causal Provenance:\nVerifying AI Agent Actions over O1,\nfrom O-RAN to AI-RAN",
             size=35, color=WHITE, bold=True)
    add_text(s, 0.85, 4.15, 11.4, 0.9,
             "Fault test cases, version-pinned decision rule, and multi-server evidence across SMO rApps, E2 xApps, on-GPU dApps, and pod restarts",
             size=18.5, color=GOLD)
    add_text(s, 0.85, 5.45, 11.4, 0.45,
             "Milind Gunjan · Independent Researcher (milindgunjan@gmail.com)",
             size=16.5, color=WHITE, bold=True)
    add_text(s, 0.85, 5.95, 11.6, 0.7,
             "Independent research; views are solely the author's own and do not represent any employer.\nPinned artifacts: o1-evidence-demo · o1-netconfd-rs (31760cf) · autonomous-ran-assurance (683abc7)",
             size=12.5, color=LIGHT_TEXT)

    # ---------------- Slide 2: Standalone Architectural Thesis ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.65, 11.4, 0.4, "THE O2-TO-O1 PROVENANCE CHASM", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 2.15, 11.5, 2.5,
             "Cloud-native O2 tracks which controller owns every field (managedFields).\n\nAcross O1, YANG datastores only report what the state is right now.",
             size=33, color=WHITE, bold=True)
    add_text(s, 0.85, 5.15, 11.4, 1.0,
             "Autonomous AI-RAN loops and 3GPP analytics/ML pipelines do not learn from static snapshots—they assign credit to causal state transitions.",
             size=18.5, color=LIGHT_TEXT)

    # ---------------- Slide 3: GPU AI-RAN & O-CU / O-DU Multi-Loop Contention ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "GPU-Accelerated AI-RAN (O-CU & O-DU)",
               "Same O1 Boundary, Four Multi-Timescale Loops on GPU RAN Pods")
    cw = 2.82
    gap = 0.18
    x0 = 0.75
    cards = [
        ("1 · O1 (s – min)", "SMO & Non-RT RIC rApps",
         "Manage both NRCellCU (O-CU-CP AI-RRM, GPU/DPU O-CU-UP PDCP/IPsec) and NRCellDU (cuBB L1) over O1 NETCONF/YANG + 3GPP TS 28.541 + VES."),
        ("2 · E2 (10 ms – 1 s)", "Near-RT RIC xApps",
         "Steer handover margins, slice RRM, and QoS parameters on overlapping O-CU and O-DU objects while O1 commits are in flight."),
        ("3 · On-GPU (< 1 ms)", "CUDA dApps & Schedulers",
         "Adapt slot-level MIMO, PRB blanking, and carrier sleep directly inside GPU-accelerated O-DU / O-CU containers."),
        ("4 · O2 (Pod Lifecycle)", "Kubernetes / DMS Restarts",
         "GPU container restarts roll back unconfirmed state (T3a–T3c) and erase volatile session context across reconnections."),
    ]
    for i, (k, h, b) in enumerate(cards):
        add_card(s, x0 + i * (cw + gap), 1.95, cw, 3.55, k, h, b,
                 border_color=(TEAL if i in (0, 2) else CARD_BORDER))
    add_banner(s, 0.75, 5.75, 11.83, 0.92,
               "AI-RAN Consequence: Without O1 causal provenance, 3GPP TS 28.104 (MDA) & TS 28.105 (AI/ML) pipelines mislabel competing writes and GPU pod restarts as outcomes of the agent's own policy — inflating cumulative regret 5.3x–5.9x.",
               fill_color=NAVY, text_color=WHITE, size=14)
    add_footer(s, "3GPP TS 28.541 NRM (NRCellCU / NRCellDU) · AI-RAN Alliance · NVIDIA Aerial / Grace-Hopper / BlueField-3 DPU architectures")

    # ---------------- Slide 4: PaperBanana GPU AI-RAN Architecture Diagram ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "End-to-End Architecture",
               "GPU-Accelerated O-CU & O-DU Causal Provenance Stack")
    s.shapes.add_picture(os.path.join(PAPER, "fig_airan_architecture.png"),
                         Inches(2.22), Inches(1.72), height=Inches(5.00))
    add_footer(s, "Figure 1 in IEEE RRSA paper · Bridges O2 managedFields to O1 NETCONF/YANG and 3GPP TS 28.104 / 28.105 / 23.288 pipelines")

    # ---------------- Slide 5: Problem Formulation (Q1 != Q2 != Q3 + Proposition 1) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Formal Problem Formulation",
               "Three Distinct Questions After a Lost or Asynchronous Reply")
    add_card(s, 0.75, 1.90, 3.78, 2.55, "QUESTION Q1 · STATE",
             "What does the node report?",
             "Answered by get-config read-back.\n\nProposition 1: Mathematically incapable of separating H1 (mine) from H2 (competing writer) whenever both reach s1.")
    add_card(s, 4.77, 1.90, 3.78, 2.55, "QUESTION Q2 · THIS TALK",
             "Did my operation cause it?",
             "Requires persistent, retrievable causal binding:\nτ = (principal, session_id, op_ref, target)\nsurviving session drops and pod restarts.",
             border_color=AMBER, fill_color=WHITE)
    add_card(s, 8.79, 1.90, 3.78, 2.55, "QUESTION Q3 · SERVICE SLA",
             "Did the service recover?",
             "Requires independent cross-layer RAN + 5G Core PM verification (IEEE CQR 2026 gate; test T4 in the RRSA roadmap).",
             border_color=TEAL)
    add_banner(s, 0.75, 4.72, 11.83, 0.75,
               "get-config(running) -> administrativeState = UNLOCKED   [identical in H1 (MINE) and H2 (NOT_MINE)]",
               fill_color=NAVY, text_color=GOLD, size=14.5, mono=True)
    add_text(s, 0.75, 5.68, 11.83, 1.0,
             "Three orthogonal properties often conflated in specifications:\n• Persistence (survives session loss & pod restart)   • Retrievability (pull/replay after reconnect)   • Granularity (principal + session + operation)",
             size=14.5, color=INK)
    add_footer(s, "Proposition 1 & minimal attribution tuple τ formalized in Section III of paper/paper.pdf")

    # ---------------- Slide 6: PaperBanana Paired Histories Diagram ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Observational-Equivalence Litmus Test",
               "Paired Histories (H1 vs. H2) & 7-Scenario Verdict Summary")
    s.shapes.add_picture(os.path.join(PAPER, "fig_paired_histories.png"),
                         Inches(2.90), Inches(1.72), height=Inches(5.00))
    add_footer(s, "Figure 2 in IEEE RRSA paper · Audited strict 4-verdict scoring over the 7 lost-reply fault scenarios (T1–T6)")

    # ---------------- Slide 7: Industry, Regulatory & Outage Drivers ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Operational & Regulatory Drivers",
               "Operators, Regulators, and Outage Reviews All Ask \"Who Changed It?\"")
    add_styled_table(
        s, 0.75, 1.88, 11.83, 4.65,
        [2.1, 5.33, 4.4],
        ["Driver", "Operational Evidence", "Current Standards Anchor"],
        [
            ["Operators", "NGMN Phase III (Aug 2026): \"no standardised framework yet to manage agent identity, authorisation, and safe operation across domains\"", "O-RAN WG11 mandates per-user NACM on O1 (ETSI TS 104 104 V9.1.0)"],
            ["Regulators", "UK Telecom Security Code of Practice (v1.1, Jul 2026): privileged access logged; configs audited \"to detect unexpected changes\"", "3GPP TS 33.117: each security log entry \"shall include user name\""],
            ["Outages", "FCC AT&T Feb 2024 Report: config change blocked 92M+ calls; Rogers 2022 outage: ~14 h root-cause delay without change logs", "O1 V11.0.0: NETCONF notifications & confirmed commit remain optional"],
            ["Multi-Writer AI-RAN", "O-RAN WG2 Conflict Management; 3GPP Rel-20 TR 32.801-01 studies AI agents as OAM consumers across O-CU & O-DU", "3GPP TS 28.627 requires reporting \"which SON functions modified parameter(s)\""],
        ],
        font_size=12.5
    )
    add_footer(s, "NGMN Phase III v1.0 · UK DSIT CoP · FCC DOC-404150A1 · ETSI TS 104 104 · 3GPP TS 28.627 & TR 32.801-01")

    # ---------------- Slide 8: What Specifications Provide Today ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Specification Audit",
               "Why Current O-RAN, 3GPP, and IETF Specifications Leave Q2 Open")
    add_styled_table(
        s, 0.75, 1.85, 11.83, 4.75,
        [3.1, 4.83, 3.9],
        ["Specification", "What It Provides Today", "Gap for Autonomous Attribution"],
        [
            ["O-RAN O1 (ETSI TS 104 043 V11)", "get, get-config, edit-config, lock/unlock mandatory; other capabilities optional", ("Notifications & confirmed commit optional", "bad")],
            ["3GPP TS 28.532 notifyMOIChanges", "Optional sourceIndicator: Resource, Management, SON, Unknown", ("Two rApps both look like Management_operation", "bad")],
            ["YANG NMDA (RFC 8342) vs. O2 SSA", "O2 Kubernetes tracks per-field managedFields; YANG origin only says intended/system", ("Per-leaf writer identity lost at O1 boundary", "bad")],
            ["IETF RFC 6470 + RFC 5277", "netconf-config-change with changed-by (username, session-id) + stream replay", ("Strong candidate, but optional on O1", "good")],
            ["IETF RFC 6241 §8.4 + Erratum 5790", "Confirmed commit with persist-id; §8.4.4.1 specifies mismatch error, §8.4.5.1 omits it", ("Restart optional; §8.4.5.1 allows unissued IDs", "bad")],
            ["ETSI GR ZSM 020 & 3GPP SA3 Rel-20", "Recommends short-lived, purpose-bound agent identities over static shared logins", ("Motivates per-agent NACM & token scoping", "good")],
        ],
        font_size=11.8
    )
    add_footer(s, "Clause audit verified against ETSI TS 104 043 V11.0.0, 3GPP TS 28.532 V18.5.0, RFC 6241, RFC 6470, RFC 8342")

    # ---------------- Slide 9: Pre-Registered Method & Strict 5-Outcome Grading ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Version-Pinned Methodology · recompute_tables.py --check",
               "Observational-Equivalence Suite & Five-Outcome Grading (D / P / I / X / U)")
    add_card(s, 0.75, 1.90, 5.45, 4.75, "THREE-STEP REPRODUCIBLE PROTOCOL",
             "Every Table Generated from Archived JSONs",
             "1. Paired Fault Cases (T1–T6 + T0 Control + T7 Multi-Cell):\nH1 (SMO applied, reply lost) vs. H2 (SMO dropped, ops2 wrote identical UNLOCKED state), process restarts (T3a–T3c), shared account (T5), cross-principal cancel (T6), and cell-2 noise (T7).\n\n2. Strict 5-Outcome Grading (DECISION_RULE.md v2.0):\nD = exact match, P = partial ownership (NOT_MINE_OR_ABSENT without read-back), I = indeterminate, X = misattributed, U = unscorable oracle (never defaults to LOCKED).\n\n3. SHA-256 Rule Digest Stored in Every Run Envelope.")
    add_styled_table(
        s, 6.45, 1.90, 6.13, 4.75,
        [3.93, 2.2],
        ["Multi-Implementation Outcome", "Permitted Action"],
        [
            ["Mechanism scores D with 0 X in ≥ 2 independent implementations", ("Rule 1: Reuse guidance", "good")],
            ["Two implementations diverge where normative clauses leave ambiguity", ("Rule 2: Clarification / Erratum", "bold")],
            ["Open-source baselines expose gaps + operator need documented", ("Rule 3: RRSA O1 experiment", "bad")],
            ["Single implementation, author reference server, or ML simulation", ("Rule 4: No normative claim", "normal")],
        ],
        font_size=12.2
    )
    add_footer(s, "DECISION_RULE_v1.md & DECISION_RULE.md v2.0 tracked in git · Verified by CI (o1-evidence-demo#1–#10)")

    # ---------------- Slide 10: Baseline 1 (netopeer2/sysrepo) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Empirical Baseline 1 · C Stack (netopeer2 f196f34 / sysrepo 64d9a3a)",
               "Session Replay Succeeds (7/7 D), but Restart Leaves a Stale persist-id (T3c = X)")
    add_styled_table(
        s, 0.75, 1.85, 11.83, 3.85,
        [3.43, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2],
        ["Mechanism", "T1", "T2", "T3a", "T3b", "T3c", "T5", "T6"],
        [
            ["M1 Read-back (get-config)", "I", "I", ("D", "good"), "I", "I", "I", ("D", "good")],
            ["M2 In-flight reply / message-id", "I", "I", "I", "I", "I", "I", "I"],
            ["M4a RFC 6470 replay (username)", ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("X", "bad"), ("D", "good")],
            ["M4b RFC 6470 replay (session-id)", ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good")],
            ["M5a Persist-id probe alone (P=partial)", ("D", "good"), "P", ("X", "bad"), "P", ("X", "bad"), "P", "P"],
            ["M5b Persist-id probe + read-back", ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("X", "bad"), ("D", "good"), ("D", "good")],
        ],
        font_size=12.0
    )
    add_banner(s, 0.75, 5.92, 11.83, 0.82,
               "T3c Defect: Restart rolls back SMO's pending commit (reported as root / session-id 0, not <server/>), ops2 re-unlocks cell-1, and netopeer2 still returns <ok/> on SMO's rolled-back persist-id -> false MINE. Identical across 10/10 runs (median latency: 104 ms read-back, 204 ms probe, 317 ms replay).",
               fill_color=NAVY, text_color=WHITE, size=13.2)
    add_footer(s, "netopeer2 f196f34 · sysrepo 64d9a3a · libnetconf2 33056f7 · libyang bb0d55f · results/scores.md & results/repeat_summary.md")

    # ---------------- Slide 11: Baseline 2 (Clixon & RFC 6241 Idle-Phase Token Divergence) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Empirical Baseline 2 · C Stack (Clixon 3dba587)",
               "Idle-Phase Unissued persist-id Divergence Under RFC 6241")
    add_card(s, 0.75, 1.90, 5.75, 4.65, "ACTIVE MISMATCH VS. IDLE UNISSUED TOKEN",
             "RFC 6241 §8.4.1 / App. C vs. §8.4.5.1",
             "• Active Confirmed Commit Mismatch (§8.4.1, §8.4.4.1, Appendix C):\nSpecifies invalid-value when persist-id mismatches an active pending commit.\n\n• Idle / Non-Confirmed Phase (§8.4.5.1 — T2, T3b, T5):\nDoes not specify whether <commit> carrying <persist-id> when NO commit is pending must be rejected or treated as a plain <commit/>.\n\n• Observed Divergence:\nnetopeer2 rejects with invalid-value; Clixon returns <ok/> (6/7 X on M5a, 4/7 X on M5b) and omits optional RFC 6470 notifications.",
             border_color=RED)
    add_card(s, 6.83, 1.90, 5.75, 4.65, "O1 V11 §6.1.1 & TWO-STACK OUTCOME",
             "Persistence Exists; Retrieval Is Open",
             "• O1 V11.0.0 §6.1.1 (REQ-GNC-FUN-8):\nAlready mandates preserving provisioning results across reset—so the open O1 question is post-reconnect retrieval & operation correlation.\n\n• Rule 2 & Rule 3 Outcomes:\nIdle-phase persist-id divergence is an IETF clarification candidate; optional RFC 6470 motivates testing independent O-RAN O1 implementations.\n\n• Agent Policy S1 (Read-Back) = 3/7 Correct (4 Wrong Credits).",
             border_color=AMBER)
    add_footer(s, "Clixon 3dba587 / cligen d0f96b3 · Clause audit in o1-evidence-demo#7 · Raw logs in results/clixon/evidence.json")

    # ---------------- Slide 12: Author-Built Rust Reference Server (o1-netconfd-rs) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Author-Built Rust Reference Server · mgunjan/o1-netconfd-rs (31760cf)",
               "Demonstrating Process-Restart Consistency & GPU AI-RAN Pod Fit")
    add_card(s, 0.75, 1.90, 3.78, 4.70, "1 · AUTHORITATIVE redb COMMIT",
             "Write-Before-Notify Guarantee",
             "Single ACID redb transaction commits state_meta + SHA-256 audit_wal BEFORE swapping in-memory running state or broadcasting live notifications (o1-netconfd-rs#12).\n\nTested across injected snapshot & redb write failures, L4 TCP reply drops, and WAL lag recovery (#13).",
             border_color=TEAL)
    add_card(s, 4.77, 1.90, 3.78, 4.70, "2 · ZERO /dev/shm FOR GPU PODS",
             "~3 MB Native ARM64 / x86_64",
             "Zero C dependencies and zero POSIX /dev/shm locks—avoiding contention with K8s GPU pod /dev/shm budgets (CUDA IPC, NCCL, DPDK).\n\nCompiles natively to aarch64 (NVIDIA Grace CPU & BlueField-3 DPU) and x86_64.",
             border_color=TEAL)
    add_card(s, 8.79, 1.90, 3.78, 4.70, "3 · SESSION-BOUND PROFILE",
             "23/23 Locked CI Tests Passing",
             "• PendingCommitState (Idle | PendingConfirmed): atomic restart reset + <server/> rollback\n• Per-leaf RFC 7952 ownership + IETF tx-id & W3C traceparent\n• 3GPP TS 28.532 VES notifyMOIChanges & NRCellCU/NRCellDU\n• Excluded from Rule 1 (author-built reference)",
             border_color=AMBER)
    add_footer(s, "Tested commit: mgunjan/o1-netconfd-rs@31760cf · Scope: server-process restart & injected I/O/TCP faults (not host power loss)")

    # ---------------- Slide 13: Live Stage Demo Cue ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.15, 11.4, 0.4, "LIVE STAGE DEMO · CLI PROOF + INTERACTIVE 6G MULTI-WRITER VISUALIZER (127.0.0.1)", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.62, 11.6, 0.85, "o1-netconfd-rs --fleet 36 --dashboard 127.0.0.1:8090", size=31, color=WHITE, bold=True, font=MONO)
    steps = [
        ("1", "Paired Histories CLI (<60s)", "python3 demo_two_histories.py — identical UNLOCKED read-back vs. exact RFC 6470 session/token separation."),
        ("2", "Live 36-Node 6G Sandbox", "http://127.0.0.1:8090 — 36 isolated O1 SSH servers in 1 Rust process (measured live RSS · zero /dev/shm)."),
        ("3", "AI-RAN, LEO NTN & ISAC Contention", "Interactive H1 vs. H2 storm, LEO NTN sat-obc eclipse pass (urn:o1-6g-sandbox:*), and T4 NMDA <operational> fault."),
        ("4", "Independent Table Verification", "python3 recompute_tables.py --check regenerates every paper & slide score directly from archived JSONs."),
    ]
    for idx, (num, hd, desc) in enumerate(steps):
        yy = 2.95 + idx * 0.92
        add_text(s, 0.85, yy, 0.55, 0.6, num, size=24, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 3.85, 0.45, hd, size=16.5, color=WHITE, bold=True)
        add_text(s, 5.40, yy, 7.05, 0.65, desc, size=14.0, color=LIGHT_TEXT)

    # ---------------- Slide 14: Visual 6G Rel-20/21 Sandbox & Mission-Control Architecture ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "From O-RAN to 6G Rel-20/21 Candidate Sandbox · Live Multi-Node Visualizer",
               "Why 6G (AI-RAN, Regenerative NTN & ISAC) Amplifies Q2 Across 36 Live O1 Nodes")
    fleet_viz_jpg = os.path.join(PAPER, "fig_6g_fleet_visualizer.jpg")
    s.shapes.add_picture(fleet_viz_jpg, Inches(2.31), Inches(1.92), height=Inches(4.90))
    add_footer(s, "NTN & ISAC schemas (urn:o1-6g-sandbox:*) are Rel-20/21 research sandboxes (not normative 3GPP SA5 modules); core 7-case table uses audited T1–T6 runs")

    # ---------------- Slide 14: 3-Server Comparison Table ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Three-Implementation Synthesis · Generated by recompute_tables.py",
               "Cross-Server Comparison Over Seven Lost-Reply Fault Scenarios (T1–T6)")
    add_styled_table(
        s, 0.75, 1.82, 11.83, 4.85,
        [2.83, 3.0, 3.0, 3.0],
        ["Criterion (N=7, U=0)", "netopeer2 f196f34 (C)", "Clixon 3dba587 (C)", "o1-netconfd-rs 31760cf (Ref.)"],
        [
            ["M1 Read-back (get-config)", "2 D (T3a, T6), 5 I, 0 X", "2 D (T3a, T6), 5 I, 0 X", "2 D (T3a, T6), 5 I, 0 X"],
            ["M4a RFC 6470 (username)", ("6 D, 0 I, 1 X (T5)", "bad"), "Unsupported (2 D, 5 I)", ("6 D, 0 I, 1 X (T5)", "bad")],
            ["M4b RFC 6470 (session-id)", ("7/7 D, 0 I, 0 X", "good"), "Unsupported (2 D, 5 I)", ("7/7 D, 0 I, 0 X (<server/>)", "good")],
            ["M5a Persist-id alone (P=partial)", ("1 D, 4 P, 2 X (T3a, T3c)", "bad"), ("Accepts unissued: 1 D, 6 X", "bad"), ("1 D, 6 P, 0 X (partial)", "bold")],
            ["M5b Persist-id + read-back", ("6 D, 0 I, 1 X (T3c)", "bad"), ("3 D, 0 I, 4 X", "bad"), ("7/7 D, 0 I, 0 X (atomic reset)", "good")],
            ["Agent S1 (read-back policy)", ("3/7 correct, 4 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad")],
            ["Agent S3 (persist + read-back)", ("6/7 correct, 1 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad"), ("7/7 correct, 0 wrong, 0 esc.", "good")],
            ["Agent S4 (S2 & S3 agree)", "6/7 correct, 0 wrong, 1 esc.", "2/7 correct, 0 wrong, 5 esc.", ("7/7 correct, 0 wrong, 0 esc.", "good")],
        ],
        font_size=11.5
    )
    add_footer(s, "D = exact attribution, P = partial ownership (NOT_MINE_OR_ABSENT), I = indeterminate, X = misattributed · Rule 4 excludes author ref.")

    # ---------------- Slide 15: Simulated AI-RAN & MDA Sensitivity (ml_impact.py) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Controlled Monte Carlo Simulation · ml_impact.py (o1-evidence-demo#9)",
               "False-Credit Label Noise Raises Simulated Policy-Learning Regret >6x")
    s.shapes.add_picture(ml_png, Inches(0.75), Inches(1.88), width=Inches(7.55))
    add_card(s, 8.50, 1.88, 4.08, 4.80, "PURE LEARNING ISOLATION (FIXED SHOCK)",
             "1,000 Episodes × 20 Seeds",
             "• Pure Arm-Selection Regret (shocks held identical):\n  - p = 10%: S1 = 85.4 ± 97.7 (22.8% wrong-arm) vs. Rust = 7.2 ± 1.1 (2.7% wrong-arm)\n  - p = 30%: S1 = 70.9 ± 90.1 (F1 = 0.749) vs. Rust = 9.1 ± 1.9 (F1 = 1.000)\n\n• Companion Joint Remediation Ablation:\n  - p = 10%: 238.8 vs. 32.6 (7.3x)\n  - p = 30%: 527.2 vs. 83.8 (6.3x)",
             border_color=TEAL)
    add_footer(s, "Simulation inputs verified directly from archived evidence JSONs (drift-checked in CI) · Bounds sensitivity; not live RF data")

    # ---------------- Slide 16: 3-Repo Open-Source Program & 6G Rel-20 -> Rel-21 ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "End-to-End Autonomous RAN Assurance Program",
               "Separating Scoped Authority (AuthZ), State (Q1), Provenance (Q2), and SLA (Q3)")
    add_card(s, 0.75, 1.95, 3.78, 4.65, "AUTHZ · SCOPED AGENT AUTHORITY",
             "Target, Epoch & Token Pinning",
             "• Separates target-version replacement from service-epoch advance (autonomous-ran-assurance#1)\n• Mitigates T5 shared logins & T6 token hijack (--strict-persist-owner)\n\nSDO Context:\n• 3GPP SA3 TR 33.801-01 · WG11 · ZSM 020")
    add_card(s, 4.77, 1.95, 3.78, 4.65, "Q2 · O1 CHANGE PROVENANCE",
             "o1-evidence-demo & o1-netconfd-rs",
             "• 7 lost-reply/restart fault cases + version-pinned DECISION_RULE.md v2.0\n• Author-built zero-/dev/shm Rust reference server (31760cf, 23/23 tests)\n\nSDO Context:\n• O-RAN WG10 · 3GPP SA5 TR 32.801-01 · IETF NETCONF",
             border_color=AMBER)
    add_card(s, 8.79, 1.95, 3.78, 4.65, "Q3 · SERVICE SLA VERIFICATION",
             "autonomous-ran-assurance (683abc7)",
             "• IEEE CQR (RTC 2026, Chicago)\n• 15 scenarios across 5G Core & O1 with cryptographic verification-policy digest binding (#2, #4)\n\nSDO Context:\n• 3GPP TS 28.100 & SA5 · ETSI ZSM",
             border_color=TEAL)
    add_footer(s, "All three repositories run automated pull-request CI checks on GitHub Actions")

    # ---------------- Slide 17: Closing RRSA Interoperability Request ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.15, 11.4, 0.4, "THE REQUEST TO IEEE RRSA · MULTI-VENDOR O1 INTEROPERABILITY EXPERIMENT", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.65, 11.6, 1.45,
             "\"Will two independent O-RAN O1 implementers run these same lost-reply\nand restart cases, and show what evidence their SMO can recover?\"",
             size=28.5, color=WHITE, bold=True)
    asks = [
        ("1", "Same Scenarios, Version-Pinned Rule, Existing Mechanisms", "O1 V11 (§6.1.1 REQ-GNC-FUN-8) already requires persistence across reset; test post-reconnect retrieval & correlation across T1–T7."),
        ("2", "Valuable Whichever Way the Evidence Goes", "If both O1 products succeed -> publish operator deployment guidance (Rule 1). If they diverge -> concrete case for clarification (Rule 2/3)."),
        ("3", "Independent One-Command Reproducibility Today", "Clone o1-evidence-demo, run python3 recompute_tables.py --check or ./run_rust_demo.sh—every table and trace is regenerable."),
    ]
    for idx, (num, hd, desc) in enumerate(asks):
        yy = 3.45 + idx * 1.02
        add_text(s, 0.85, yy, 0.55, 0.55, num, size=24, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 11.0, 0.40, hd, size=17, color=WHITE, bold=True)
        add_text(s, 1.45, yy + 0.38, 11.0, 0.50, desc, size=13.5, color=LIGHT_TEXT)
    add_text(s, 0.85, 6.78, 11.6, 0.4,
             "github.com/mgunjan/o1-evidence-demo  ·  github.com/mgunjan/o1-netconfd-rs (31760cf)  ·  github.com/mgunjan/autonomous-ran-assurance (683abc7)",
             size=11.8, color=GOLD, bold=True)

    # ---------------- Slide 18: Backup (Scope, Audit Hygiene & Limits) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Backup · Methodological & Audit Hygiene",
               "Scope Boundaries, Audit Fixes, and Threat Model")
    add_card(s, 0.75, 1.90, 5.75, 4.70, "PROTOCOL & BENCHMARK BOUNDARIES",
             "What Is Tested vs. Excluded",
             "• Two third-party C NETCONF baselines (netopeer2, Clixon) + one author Rust sidecar (o1-netconfd-rs); commercial O1 products are the RRSA ask (Rule 4).\n• Strict 4-verdict scoring: M5a without get-config read-back scores I on rejected probes (cannot separate NOT_MINE vs. ABSENT); headline totals strictly report the 7 lost-reply cases (T1–T6).\n• Updated o1demo.py executes wire persist-id probes on T0 as well.")
    add_card(s, 6.83, 1.90, 5.75, 4.70, "SYSTEMS & SECURITY VERIFICATION",
             "Closing Emulation Residuals",
             "• Client-emulated drops in Python harness complemented by L4 TCP SSH byte-stream drop proxy (fault_proxy.rs) in o1-netconfd-rs.\n• T6 cross-principal cancel mitigated and verified via --strict-persist-owner (returns access-denied).\n• Closed-loop regret curves (ml_impact.py) use empirical Table VI verdict rates in controlled Monte Carlo simulation to bound TS 28.104/28.105 sensitivity.")
    add_footer(s, "Full raw evidence, SHA-256 decision rule, Rust source, and IEEE paper in github.com/mgunjan/o1-evidence-demo")

    pptx_path = os.path.join(HERE, "Gunjan_RRSA_2026_slides.pptx")
    prs.save(pptx_path)
    print("Saved PPTX:", pptx_path)

    if os.path.exists(ml_png):
        os.remove(ml_png)

    subprocess.run([
        "/opt/homebrew/bin/soffice", "--headless", "--convert-to", "pdf",
        "--outdir", HERE, pptx_path
    ], check=True)
    pdf_path = os.path.join(HERE, "Gunjan_RRSA_2026_slides.pdf")
    print("Saved PDF:", pdf_path, os.path.getsize(pdf_path))


if __name__ == "__main__":
    build()
