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
             "From State Management to Causal Provenance:\nOpen Benchmarks and a Crash-Safe Rust Sidecar\nfor Autonomous O-RAN and GPU AI-RAN",
             size=34, color=WHITE, bold=True)
    add_text(s, 0.85, 4.15, 11.4, 0.9,
             "Attributing O1 configuration transitions across SMO rApps, E2 xApps, on-GPU dApps, and O2 pod restarts",
             size=19, color=GOLD)
    add_text(s, 0.85, 5.45, 11.4, 0.45,
             "Milind Gunjan · Independent Researcher (milindgunjan@gmail.com)",
             size=16.5, color=WHITE, bold=True)
    add_text(s, 0.85, 5.95, 11.6, 0.7,
             "Independent research; views are solely the author's own and do not represent any employer.\nOpen-source Apache-2.0 suite: github.com/mgunjan/{autonomous-ran-assurance, o1-evidence-demo, o1-netconfd-rs}",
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

    # ---------------- Slide 9: Pre-Registered Method & Strict 4-Verdict Audit ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Pre-Registered Methodology",
               "Observational-Equivalence Suite & SHA-256 Frozen Decision Rule")
    add_card(s, 0.75, 1.90, 5.45, 4.75, "THREE-STEP TEST PROTOCOL",
             "State Checks Cannot Pass by Accident",
             "1. Paired Histories (T1–T6 + T0 Control):\nConstruct H1 (SMO applied, reply lost) vs. H2 (SMO dropped, ops2 wrote identical UNLOCKED state), plus SIGKILL restarts (T3a–T3c), shared credentials (T5), and cross-principal cancel (T6).\n\n2. Strict 4-Verdict Contract (MINE, NOT_MINE, ABSENT, UNKNOWN):\nD = exact match, I = UNKNOWN, X = misattribution (worst). Audited hygiene: M5a without read-back scores I when rejected (cannot separate NOT_MINE vs. ABSENT); headline totals strictly cover the 7 lost-reply fault cases.\n\n3. SHA-256 Decision Rule Printed Before Every Run.")
    add_styled_table(
        s, 6.45, 1.90, 6.13, 4.75,
        [3.93, 2.2],
        ["Multi-Implementation Outcome", "Permitted Action"],
        [
            ["Mechanism scores D with 0 X in ≥ 2 independent implementations", ("Rule 1: Reuse guidance", "good")],
            ["Two conformant servers diverge because spec text permits both readings", ("Rule 2: Clarification / Erratum", "bold")],
            ["Zero mechanisms score D with 0 X across ≥ 2 servers + documented operator need", ("Rule 3: Candidate requirement", "bad")],
            ["Single implementation, author reference server, or ML simulation", ("Rule 4: No normative claim", "normal")],
        ],
        font_size=12.2
    )
    add_footer(s, "DECISION_RULE.md SHA-256 verified before execution · Prevents post-hoc adjustment of standards claims")

    # ---------------- Slide 10: Baseline 1 (netopeer2/sysrepo) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Empirical Baseline 1 · C Stack (netopeer2 / sysrepo)",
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
            ["M5a Persist-id probe alone (no state)", ("D", "good"), "I", ("X", "bad"), "I", ("X", "bad"), "I", "I"],
            ["M5b Persist-id probe + read-back", ("D", "good"), ("D", "good"), ("D", "good"), ("D", "good"), ("X", "bad"), ("D", "good"), ("D", "good")],
        ],
        font_size=12.0
    )
    add_banner(s, 0.75, 5.92, 11.83, 0.82,
               "T3c Defect: Restart rolls back SMO's pending commit (reported as root / session-id 0, not <server/>), ops2 re-unlocks cell-1, and netopeer2 still returns <ok/> on SMO's rolled-back persist-id -> false MINE. Identical across 10/10 runs (median latency: 104 ms read-back, 204 ms probe, 317 ms replay).",
               fill_color=NAVY, text_color=WHITE, size=13.2)
    add_footer(s, "netopeer2 f196f34 · sysrepo 64d9a3a · libnetconf2 33056f7 · libyang bb0d55f · results/scores.md & results/repeat_summary.md")

    # ---------------- Slide 11: Baseline 2 (Clixon & RFC 6241 §8.4.5.1) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Empirical Baseline 2 · C Stack (Clixon 3dba587)",
               "RFC 6241 §8.4.5.1 Permits Accepting Never-Issued persist-id Tokens")
    add_card(s, 0.75, 1.90, 5.75, 4.65, "NORMATIVE ASYMMETRY IN RFC 6241",
             "§8.4.4.1 vs. §8.4.5.1 Divergence",
             "• RFC 6241 §8.4.4.1 (<cancel-commit>):\nExplicitly mandates an invalid-value error if persist-id does not match a pending confirmed commit.\n\n• RFC 6241 §8.4.5.1 (<commit>):\nOmits the mismatch error rule for confirming commits.\n\n• Observed Wire Behavior:\nnetopeer2 rejects unknown persist-id with invalid-value; Clixon returns <ok/> on never-issued tokens (6/7 X on M5a, 4/7 X on M5b) and omits optional RFC 6470 notifications.",
             border_color=RED)
    add_card(s, 6.83, 1.90, 5.75, 4.65, "DECISION RULE APPLIED TO 2 C SERVERS",
             "Zero Mechanisms Pass Both Baselines",
             "• Rule 2 Triggered (IETF Clarification Candidate):\nTwo independent servers diverge on unmatched persist-id because RFC 6241 §8.4.5.1 leaves the error unstated.\n\n• Rule 3 Condition 1 Met (O1 Candidate Requirement):\nM4b worked on netopeer2 (7/7 D) but is absent on Clixon because O1 leaves RFC 6470 optional; M5b failed on both (1 X on netopeer2, 4 X on Clixon).\n\n• Agent S1 (Read-Back) = 3/7 Correct (4 Wrong Credits) on Both.",
             border_color=AMBER)
    add_footer(s, "Clixon 3dba587 / cligen d0f96b3 · Raw wire logs in results/clixon/evidence.json")

    # ---------------- Slide 12: Constructive Rust Sidecar (o1-netconfd-rs) for GPU O-CU/O-DU ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Constructive Rust Sidecar · mgunjan/o1-netconfd-rs",
               "Purpose-Built for GPU-Accelerated O-CU & O-DU Pods")
    add_card(s, 0.75, 1.90, 3.78, 4.70, "1 · ZERO /dev/shm CONTENTION",
             "Safe Inside CUDA & DPDK Pods",
             "Legacy sysrepo relies on POSIX /dev/shm shared-memory locks across processes—colliding with K8s GPU pod /dev/shm budgets (CUDA IPC, NCCL, DPDK) and corrupting state on container restart.\n\no1-netconfd-rs is pure async Rust (tokio + russh + quick-xml) with an atomic fsync + SHA-256 hash-chained WAL.",
             border_color=TEAL)
    add_card(s, 4.77, 1.90, 3.78, 4.70, "2 · GRACE & BLUEFIELD-3 READY",
             "~3 MB Native ARM64 / x86_64",
             "Zero C dependencies (no libyang, libssh, or OpenSSL).\n\nCompiles natively to static aarch64 (NVIDIA Grace CPU & BlueField-3 DPU) and x86_64 binaries—capable of running offloaded on the DPU with zero host CPU/GPU jitter.",
             border_color=TEAL)
    add_card(s, 8.79, 1.90, 3.78, 4.70, "3 · CAUSAL PROVENANCE + O-CU",
             "Algebraic State & Standards Hooks",
             "• PendingCommitState (Idle | PendingConfirmed): atomic crash reset + <server/> rollback\n• Per-leaf RFC 7952 ownership + IETF tx-id & W3C traceparent\n• 3GPP TS 28.532 notifyMOIChanges VES webhook\n• NRCellCU (GPU O-CU) + NRCellDU & --strict-persist-owner (T6)",
             border_color=AMBER)
    add_footer(s, "Apache-2.0 open source: github.com/mgunjan/o1-netconfd-rs · Includes L4 TCP SSH stream-drop fault_proxy.rs")

    # ---------------- Slide 13: Live Stage Demo Cue ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.25, 11.4, 0.4, "LIVE STAGE DEMO · ZERO DOCKER · NATIVE ARM64 LOOPBACK", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.75, 11.5, 0.9, "./run_rust_demo.sh --narrate 3", size=38, color=WHITE, bold=True, font=MONO)
    steps = [
        ("1", "Pre-Registered SHA-256 Hash", "Prints frozen DECISION_RULE.md digest before opening SSH2 NETCONF sessions to o1-netconfd-rs."),
        ("2", "T1 vs. T2 Paired Histories", "get-config reads identical UNLOCKED in both; M4b & M5b separate MINE from ops2 NOT_MINE."),
        ("3", "T3c SIGKILL Crash Rollback", "Server killed mid-commit -> atomic rollback attributed to <server/> -> stale persist-id rejected (D)."),
        ("4", "Autonomous Agent Ledger", "S1 read-back takes 4 wrong credits; S2, S3, and S4 all achieve 7/7 correct (0 wrong credit, 0 escalations)."),
    ]
    for idx, (num, hd, desc) in enumerate(steps):
        yy = 3.05 + idx * 0.90
        add_text(s, 0.85, yy, 0.55, 0.6, num, size=24, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 3.6, 0.45, hd, size=17, color=WHITE, bold=True)
        add_text(s, 5.15, yy, 7.3, 0.65, desc, size=14.5, color=LIGHT_TEXT)

    # ---------------- Slide 14: 3-Server Comparison Table ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Three-Implementation Synthesis",
               "Cross-Server Comparison Over Seven Lost-Reply Fault Scenarios (T1–T6)")
    add_styled_table(
        s, 0.75, 1.82, 11.83, 4.85,
        [2.83, 3.0, 3.0, 3.0],
        ["Criterion (7 Lost-Reply Cases)", "netopeer2 / sysrepo (C)", "Clixon 3dba587 (C)", "o1-netconfd-rs (Rust Sidecar)"],
        [
            ["M1 Read-back (get-config)", "2 D (T3a, T6), 5 I, 0 X", "2 D (T3a, T6), 5 I, 0 X", "2 D (T3a, T6), 5 I, 0 X"],
            ["M4a RFC 6470 (username)", ("6 D, 0 I, 1 X (T5)", "bad"), "Unsupported (2 D, 5 I)", ("6 D, 0 I, 1 X (T5)", "bad")],
            ["M4b RFC 6470 (session-id)", ("7/7 D, 0 I, 0 X", "good"), "Unsupported (2 D, 5 I)", ("7/7 D, 0 I, 0 X (<server/>)", "good")],
            ["M5a Persist-id alone (no state)", ("1 D, 4 I, 2 X (T3a, T3c)", "bad"), ("Accepts unknown: 1 D, 6 X", "bad"), ("1 D, 6 I, 0 X (honest I)", "good")],
            ["M5b Persist-id + read-back", ("6 D, 0 I, 1 X (T3c)", "bad"), ("3 D, 0 I, 4 X", "bad"), ("7/7 D, 0 I, 0 X (atomic reset)", "good")],
            ["Agent S1 (read-back only)", ("3/7 correct, 4 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad")],
            ["Agent S3 (persist + read-back)", ("6/7 correct, 1 wrong credit", "bad"), ("3/7 correct, 4 wrong credit", "bad"), ("7/7 correct, 0 wrong, 0 esc.", "good")],
            ["Agent S4 (S2 & S3 agree)", "6/7 correct, 0 wrong, 1 esc.", "2/7 correct, 0 wrong, 5 esc.", ("7/7 correct, 0 wrong, 0 esc.", "good")],
        ],
        font_size=11.5
    )
    add_footer(s, "Table VI in paper/paper.pdf · o1-netconfd-rs excluded from Rule 1 (author reference), constructively proving fixability")

    # ---------------- Slide 15: Measured AI-RAN & MDA Impact (ml_impact.py) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Measured Downstream Impact · ml_impact.py",
               "Causal O1 Provenance Cuts Closed-Loop Policy Regret 5.3x–5.9x")
    s.shapes.add_picture(ml_png, Inches(0.75), Inches(1.88), width=Inches(7.55))
    add_card(s, 8.50, 1.88, 4.08, 4.80, "1,000 EPISODES × 20 SEEDS",
             "3GPP TS 28.104 & TS 28.105 Sensitivity",
             "• At p = 10% multi-writer ambiguity:\n  - S1 Read-Back: 176.4 ± 47.8 regret (F1 = 0.913)\n  - o1-netconfd-rs: 33.0 ± 3.1 regret (5.3x lower, F1 = 1.000)\n\n• At p = 30% (dense AI-RAN contention):\n  - S1 Read-Back: 471.6 ± 75.2 regret (F1 = 0.749)\n  - C Persist-ID (S3): 302.8 ± 54.3 regret\n  - o1-netconfd-rs: 79.8 ± 6.4 regret (5.9x lower, 0% false credit, F1 = 1.000)",
             border_color=TEAL)
    add_footer(s, "Controlled Monte Carlo simulation over empirical Table VI verdict rates (Rule 4: bounds ML sensitivity, not a conformance claim)")

    # ---------------- Slide 16: 3-Repo Open-Source Program & 6G Rel-20 -> Rel-21 ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "End-to-End Autonomous RAN Assurance Program",
               "Three Open-Source Pillars Aligned to the 3GPP Rel-20 → Rel-21 Window")
    add_card(s, 0.75, 1.95, 3.78, 4.65, "PILLAR 1 · ZERO-TRUST IDENTITY",
             "Scoped Agent Authority",
             "• Eliminates shared-login collapse (T5) & bearer-token hijack (T6)\n• Verified via o1-netconfd-rs --strict-persist-owner\n\nSDO Targets:\n• 3GPP SA3 TR 33.801-01\n• O-RAN WG11 TS 104 104\n• ETSI GR ZSM 020")
    add_card(s, 4.77, 1.95, 3.78, 4.65, "PILLAR 2 · O1 CAUSAL PROVENANCE",
             "o1-evidence-demo & o1-netconfd-rs",
             "• 7-scenario lost-reply fault benchmark + SHA-256 rule\n• Zero-/dev/shm Rust O1 sidecar for GPU O-CU & O-DU pods\n\nSDO Targets:\n• O-RAN WG10 O1 Profile\n• 3GPP SA5 TR 32.801-01 & SA2 TR 23.801-01\n• IETF NETCONF / NMOP",
             border_color=AMBER)
    add_card(s, 8.79, 1.95, 3.78, 4.65, "PILLAR 3 · SERVICE SLA GATE",
             "autonomous-ran-assurance",
             "• Accepted IEEE CQR (RTC 2026, Chicago)\n• 11 cross-layer 5G Core + O1 scenarios separating Q1, Q2, and Q3 (closes T4)\n\nSDO Targets:\n• 3GPP TS 28.100 & SA5\n• ETSI ZSM 022 / 009-1",
             border_color=TEAL)
    add_footer(s, "3GPP Release 20 6G studies run now ahead of Release 21 normative work in 2027 · Ideal window for IEEE RRSA input")

    # ---------------- Slide 17: Closing RRSA Call to Action ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.15, 11.4, 0.4, "PROPOSAL FOR IEEE RRSA · 2026–2027 ACTION PLAN", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.60, 11.5, 0.85, "Four Concrete Steps: Test Before We Standardize", size=32, color=WHITE, bold=True)
    asks = [
        ("1", "Adopt the Observational-Equivalence Suite", "Extend O1 testing from static access control (\"who may write\") to post-fault causal provenance (\"who did write\") across T1–T6 + live-RAN T4."),
        ("2", "Validate Across ≥ 2 O-CU / O-DU Implementations", "Run against open GPU AI-RAN / vRAN stacks and commercial O1 nodes (ConfD / YumaPro) with operator participation, reported RFC 7942-style."),
        ("3", "Publish Positive and Negative Results Under the Frozen Rule", "Apply Rules 1–3 only after multi-vendor O1 evidence is public, reproducible, and audited."),
        ("4", "Send Targeted Multi-SDO Liaisons in the Rel-20 Window", "O-RAN WG10/WG11 (mandatory session provenance + token scoping) · 3GPP SA5/SA2 (notifyMOIChanges & MDA/AIML writer lineage) · IETF NETCONF (RFC 6241 §8.4.5.1 erratum + txid)."),
    ]
    for idx, (num, hd, desc) in enumerate(asks):
        yy = 2.68 + idx * 0.98
        add_text(s, 0.85, yy, 0.55, 0.55, num, size=24, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 11.0, 0.40, hd, size=17, color=WHITE, bold=True)
        add_text(s, 1.45, yy + 0.38, 11.0, 0.50, desc, size=13.5, color=LIGHT_TEXT)
    add_text(s, 0.85, 6.78, 11.6, 0.4,
             "Repositories: github.com/mgunjan/autonomous-ran-assurance  ·  github.com/mgunjan/o1-evidence-demo  ·  github.com/mgunjan/o1-netconfd-rs",
             size=12, color=GOLD, bold=True)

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
