#!/usr/bin/env python3
"""
Generate the IEEE RRSA 2026 presentation deck with:
  - 12 spacious, plain-English Main Talk slides (including Dedicated Disclaimer & Live Demo slides)
  - 8 Appendix / Backup slides preserving all detailed clause & D/P/I/X matrices for Q&A
  - Embedded Presenter View Speaker Notes on every single slide in Gunjan_RRSA_2026_slides.pptx
  - Gunjan_RRSA_2026_slides.pdf (via LibreOffice /opt/homebrew/bin/soffice)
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

# Executive IEEE RRSA palette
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


def add_notes(slide, notes_text):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = notes_text.strip()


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
    add_text(slide, 0.75, 0.45, 11.8, 0.35, kicker.upper(), size=12,
             color=(GOLD if dark else AMBER), bold=True)
    add_text(slide, 0.75, 0.82, 11.8, 0.78, title, size=27.0,
             color=(WHITE if dark else INK), bold=True)


def add_footer(slide, text, dark=False):
    add_text(slide, 0.75, 6.96, 11.8, 0.35, text, size=10.8,
             color=(LIGHT_TEXT if dark else MUTED))


def add_card(slide, x, y, w, h, kicker, heading, body, border_color=CARD_BORDER, fill_color=CARD_BG,
             kicker_color=AMBER, body_size=14.0, compact_head=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.color.rgb = border_color
    shp.line.width = Pt(1.5)
    shp.adjustments[0] = 0.03

    cy = y + (0.14 if compact_head else 0.18)
    if kicker:
        add_text(slide, x + 0.24, cy, w - 0.48, 0.26, kicker, size=11.0, color=kicker_color, bold=True)
        cy += (0.25 if compact_head else 0.30)
    add_text(slide, x + 0.24, cy, w - 0.48, (0.36 if compact_head else 0.52), heading,
             size=(16.0 if compact_head else 17.2), color=INK, bold=True)
    cy += (0.38 if compact_head else 0.58)
    add_text(slide, x + 0.24, cy, w - 0.48, h - (cy - y) - 0.14, body, size=body_size, color=MUTED)


def add_banner(slide, x, y, w, h, text, fill_color=NAVY, text_color=WHITE, size=15.0, mono=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.fill.background()
    shp.adjustments[0] = 0.04
    tb = slide.shapes.add_textbox(Inches(x + 0.28), Inches(y + 0.08), Inches(w - 0.56), Inches(h - 0.16))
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


def add_styled_table(slide, x, y, w, h, col_widths, headers, rows, font_size=13.0):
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

    # =========================================================================
    # MAIN TALK DECK: SLIDES 1 - 12 (20-MINUTE SLOT: ~13m SLIDES + 2.5m DEMO + Q&A)
    # =========================================================================

    # ---------------- Slide 1: Title (0:00 - 0:30) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.30, 11.6, 0.4,
             "IEEE OPEN RAN, 6G WORKSHOP & RRSA SUMMIT · 2 DECEMBER 2026",
             size=13, color=GOLD, bold=True)
    add_text(s, 0.85, 1.85, 11.6, 1.95,
             "From State Management to Causal Provenance:\nVerifying AI Agent Actions over O1,\nfrom O-RAN to AI-RAN",
             size=35, color=WHITE, bold=True)
    add_text(s, 0.85, 4.15, 11.4, 0.85,
             "When an O1 connection drops, how does an autonomous RAN agent know whether its own change succeeded—or another controller acted?",
             size=19, color=GOLD)
    add_text(s, 0.85, 5.45, 11.4, 0.45,
             "Milind Gunjan · Independent Researcher (milindgunjan@gmail.com)",
             size=17, color=WHITE, bold=True)
    add_text(s, 0.85, 6.00, 11.6, 0.65,
             "Open-source artifacts: github.com/mgunjan/o1-evidence-demo · o1-netconfd-rs (14686f9) · autonomous-ran-assurance (7a9af72)",
             size=12.5, color=LIGHT_TEXT)
    add_notes(s, """
[TIMING: 0:00 - 0:30]
Good evening everyone, and thank you for staying for the closing technical session.
My name is Milind Gunjan. Today I am addressing a very practical question that shows up the moment we put autonomous AI agents on top of the O-RAN O1 management interface:
When an O1 connection drops mid-operation, how does an AI agent know whether its own configuration change succeeded—or whether a competing controller or a server restart acted on that cell instead?
""")

    # ---------------- Slide 2: Disclaimer & Scope (0:30 - 0:55) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Disclaimer & Research Scope",
               "Independent Personal Research & Methodological Boundaries")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "1 · PERSONAL CAPACITY",
             "Independent Research",
             "• Conducted solely in the author's personal capacity as an Independent Researcher.\n\n• All views, code, findings, and recommendations are strictly the author's own and do not represent the views or positions of any employer or organization.",
             border_color=NAVY, body_size=14.0)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "2 · STANDARDS & PRODUCT SCOPE",
             "No Commercial Product Claims",
             "• Empirical tests evaluate pinned open-source C servers (netopeer2, Clixon) plus an author-built Rust reference server (o1-netconfd-rs).\n\n• Per Decision Rule 4, we make zero claims about commercial O1 products prior to multi-vendor lab testing.",
             border_color=AMBER, body_size=14.0)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "3 · SIMULATION BOUNDARY",
             "Protocol Evidence vs. RF KPIs",
             "• Wire NETCONF tests measure exact protocol evidence after lost replies and process restarts.\n\n• Downstream AI/ML regret plots (ml_impact.py) are controlled Monte Carlo sensitivity bounds, not live RF field measurements.",
             border_color=TEAL, body_size=14.0)
    add_footer(s, "Main Deck · Slide 2 of 12 · Full pre-registered rules in DECISION_RULE.md v2.0")
    add_notes(s, """
[TIMING: 0:30 - 0:55]
Before diving in, one quick 20-second disclaimer on scope:
First, this is strictly independent personal research—the views and code are solely my own and do not represent any employer.
Second, our wire experiments test two widely used open-source C NETCONF servers—netopeer2 and Clixon—plus an author-built Rust reference server. Under our pre-registered decision rule, we make no claims about commercial vendor O1 stacks; in fact, testing commercial stacks is our exact invitation to RRSA at the end.
Third, we strictly separate live wire protocol measurements from our downstream Monte Carlo ML sensitivity simulation.
""")

    # ---------------- Slide 3: Setting the Stage in Plain English (0:55 - 2:25) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "1 · Setting the Stage",
               "What Happens When an AI Agent Loses Its O1 Reply?")
    add_card(s, 0.75, 1.85, 3.78, 3.65, "STEP 1 · IN-FLIGHT DROP",
             "Agent Sends Edit, Reply Is Lost",
             "An Energy-Saving rApp sends \"UNLOCK cell-1\" over O1 (NETCONF/SSH).\n\nBefore <ok/> comes back, the SSH session drops or times out.",
             border_color=AMBER, body_size=14.8)
    add_card(s, 4.77, 1.85, 3.78, 3.65, "STEP 2 · SHARED CELL REALITY",
             "Other Writers Touch cell-1 Too",
             "On a real RAN, that agent is not alone.\n\nWhile it reconnects, a Mobility rApp, a SON controller, or a pod restart can change cell-1.",
             border_color=TEAL, body_size=14.8)
    add_card(s, 8.79, 1.85, 3.78, 3.65, "STEP 3 · TODAY'S SHORTCUT",
             "Read-Back Takes False Credit",
             "Today's controllers reconnect, run <get-config>, see cell-1 = UNLOCKED, and mark the job \"Success\"—even when another app made the change!",
             border_color=RED, body_size=14.8)
    add_banner(s, 0.75, 5.80, 11.83, 0.92,
               "Core Problem: Reading current state (<get-config>) tells an agent WHAT the cell looks like right now — never WHO caused the change.",
               fill_color=NAVY, text_color=GOLD, size=15.8)
    add_footer(s, "Main Deck · Slide 3 of 12 · Setting the operational story in plain English")
    add_notes(s, """
[TIMING: 0:55 - 2:25]
Let's set the stage with a plain-English story—no RFC numbers yet.
Imagine an Energy-Saving AI agent—an rApp in the SMO—wants to wake up a sleeping radio cell, cell-1.
In Step 1, it opens a NETCONF-over-SSH session across O1 and sends "set cell-1 to UNLOCKED." Right at that moment, the TCP or SSH session drops before the <ok/> reply arrives.
In Step 2, remember that on a real radio network, that rApp is not alone: a Mobility rApp, a SON controller, a human engineer, or an automated container restart may touch cell-1 during that exact window.
In Step 3, how does almost every SMO script or controller recover today? It reconnects, runs <get-config>, sees cell-1 is UNLOCKED, and says "Great, my change worked!"
That shortcut confuses WHAT the state is right now with WHO caused the transition.
""")

    # ---------------- Slide 4: Cloud (O2) vs Radio (O1) Ownership Gap (2:25 - 3:50) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "2 · Why This Matters From O-RAN to AI-RAN",
               "Cloud (O2) Tracks Field Owners — Radio Config (O1) Does Not")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "CLOUD O2 VS. RADIO O1 GAP",
             "Ownership Vanishes at O1",
             "• Over O2 (Kubernetes), Server-Side Apply stamps which controller owns every field (managedFields).\n\n• Over O1 (NETCONF/YANG), the datastore only stores the current value—writer identity is lost.",
             border_color=TEAL, body_size=14.3)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "AI REWARD POISONING",
             "False Credit Corrupts Learning",
             "• Closed-loop AI/ML (3GPP TS 28.104 / 28.105) updates policies from (state, my_action -> reward).\n\n• Taking credit for another app's edit poisons training (>6x higher regret in simulation).",
             border_color=AMBER, body_size=14.3)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "OPERATOR & SECURITY NEED",
             "\"Which Agent Changed It?\"",
             "• NGMN Phase III (Aug 2026) highlights missing multi-agent accountability.\n\n• UK Telecom Security CoP & FCC outage reviews require attributing every config change.",
             border_color=RED, body_size=14.3)
    add_footer(s, "Main Deck · Slide 4 of 12 · O-RAN WG2/WG10 · 3GPP Rel-20 TR 32.801-01 · NGMN 2026 · UK DSIT CoP")
    add_notes(s, """
[TIMING: 2:25 - 3:50]
Why does this matter right now for O-RAN and AI-RAN? Three reasons.
First, look at the gap between O-RAN's cloud interface, O2, and its radio management interface, O1. On O2, Kubernetes automatically tracks which controller owns every single field using managedFields. The moment you cross into O1 NETCONF/YANG to configure actual radio cells, that per-field writer ownership disappears—YANG only tells you the current value.
Second, closed-loop AI and 3GPP MDA/ML pipelines learn from cause and effect: "I took action A and KPI R improved." If your rApp takes false credit when a competing controller actually unlocked the cell, you poison your own training labels.
Third, operators and regulators—from NGMN's August 2026 paper to the UK Telecom Security Code of Practice—explicitly require knowing which agent changed live configuration.
""")

    # ---------------- Slide 5: Architecture & 3 Questions (3:50 - 5:15) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "3 · Separating Three Different Questions",
               "State (Q1), Change Provenance (Q2), and Radio KPIs (Q3)")
    s.shapes.add_picture(os.path.join(PAPER, "fig_o1_architecture.jpg"),
                         Inches(0.65), Inches(1.75), width=Inches(7.55))
    add_card(s, 8.45, 1.75, 4.15, 1.55, "Q1 · CURRENT STATE",
             "What is cell-1 set to?",
             "<get-config> -> UNLOCKED. Cannot tell who wrote it.",
             body_size=13.5, compact_head=True)
    add_card(s, 8.45, 3.45, 4.15, 1.65, "Q2 · THIS TALK (PROVENANCE)",
             "Did MY write cause it?",
             "Needs durable (principal, session_id, op_ref, target) surviving drops & restarts.",
             border_color=AMBER, body_size=13.5, compact_head=True)
    add_card(s, 8.45, 5.25, 4.15, 1.55, "Q3 · RADIO KPI HEALTH",
             "Did RF / throughput recover?",
             "Needs live RAN PM counters (test T4; paired CQR gate).",
             border_color=TEAL, body_size=13.5, compact_head=True)
    add_footer(s, "Main Deck · Slide 5 of 12 · Proposition 1 in paper: no state-only check (Q1) can answer causal authorship (Q2)")
    add_notes(s, """
[TIMING: 3:50 - 5:15]
To make this crisp for standardization, our paper separates post-reconnect verification into three distinct questions:
Q1 is Current State: "What is cell-1 set to right now?" <get-config> answers Q1, and Proposition 1 in the paper proves formally that Q1 alone can never distinguish your write from a competing write to the same target value.
Q2—the focus of this talk—is Change Provenance: "Did MY specific session and operation cause that transition?" Answering Q2 requires a durable, retrievable tuple binding principal, session-id, operation reference, and target leaf across session drops and process restarts.
And Q3 is Radio KPI Health: "Even if my config landed, did RF and user throughput actually recover?" Config logs cannot see RF hardware faults—so Q2 must ultimately pair with Q3 PM monitoring, which we track as boundary case T4.
""")

    # ---------------- Slide 6: Where T1-T6 Come From (5:15 - 6:45) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "4 · Our Fault Test Suite (o1demo.py)",
               "Where T1–T6 Come From: 7 Real-World Lost-Reply Faults")
    s.shapes.add_picture(os.path.join(PAPER, "fig_paired_histories.png"),
                         Inches(0.65), Inches(1.82), width=Inches(6.25))
    add_card(s, 7.10, 1.82, 5.48, 4.92, "PLAIN-ENGLISH GUIDE TO OUR TEST IDs",
             "7 Fault Cases + 2 Boundary Controls",
             "• T1 (Reply Lost — MINE): Agent's edit applied; SSH reply dropped.\n"
             "• T2 (Competing App — NOT MINE): Agent's edit lost; ops2 unlocked cell-1.\n"
             "• T3a / T3b / T3c (Node Crash & Restart — 3 cases): Server restarts during a confirmed commit (rolls back alone, or ops2 unlocks right after).\n"
             "• T5 (Shared Login — NOT MINE): Two apps share the same \"smo\" account.\n"
             "• T6 (Cross-Agent Cancel — ABSENT): Another session cancels the commit.\n\n"
             "Why no T0 or T4 in the 7 fault totals?\n"
             "• T0 = healthy no-fault baseline; T4 = RF KPI failure (Q3); T7 = cell-2 noise.",
             border_color=AMBER, body_size=13.2)
    add_footer(s, "Main Deck · Slide 6 of 12 · Pre-registered scoring rule (DECISION_RULE.md v2.0) hashed before every run")
    add_notes(s, """
[TIMING: 5:15 - 6:45]
How do we test this reproducibly? In o1demo.py, we built an automated fault-injection harness with 7 lost-reply fault scenarios, labeled T1 through T6:
Look at the diagram on the left: in T1 (History H1), our SMO agent unlocks cell-1 and only the reply drops—so the truth is MINE. In T2 (History H2), our request drops before reaching the server, and a competing operator ops2 unlocks cell-1—so the truth is NOT MINE, yet <get-config> returns the exact same UNLOCKED XML!
T3a, T3b, and T3c add a server process crash and restart right in the middle of a confirmed commit—either rolling back alone (T3a) or followed by ops2 re-unlocking cell-1 (T3b and T3c).
T5 tests two different apps sharing the same "smo" SSH username, and T6 tests cross-session cancel-commit.
And why aren't T0 and T4 in the 7 fault totals? T0 is our healthy no-fault baseline check, and T4 is the RF KPI boundary control where config succeeds but radio hardware fails.
""")

    # ---------------- Slide 7: Specification Gap (6:45 - 8:00) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "5 · Specification Gap",
               "Why Current O-RAN, 3GPP & IETF Specs Leave Attribution Open")
    add_styled_table(
        s, 0.75, 1.88, 11.83, 4.75,
        [3.1, 4.63, 4.1],
        ["Standard", "What Exists Today", "Why Agents Still Misattribute Writes"],
        [
            ["O-RAN O1 (ETSI TS 104 043 V11)", "Mandates basic get-config & edit-config; requires state persistence across reset", ("Event replay & confirmed commit are OPTIONAL", "bad")],
            ["3GPP TS 28.532 (notifyMOIChanges)", "Optional coarse sourceIndicator (Management vs. SON vs. Resource)", ("Two rApps both appear as 'Management_operation'", "bad")],
            ["IETF RFC 6241 (Confirmed Commit)", "persist-id token lets a reconnecting client confirm or probe its commit", ("§8.4.5.1 omits idle-phase mismatch error; restart optional", "bad")],
            ["IETF RFC 6470 + 5277 (Session Replay)", "Records (username, session-id, target) on every edit + stream replay", ("Solves attribution — IF profiled as mandatory on O1", "good")],
        ],
        font_size=13.5
    )
    add_footer(s, "Main Deck · Slide 7 of 12 · Full 6-row clause audit preserved in Appendix Slide 16")
    add_notes(s, """
[TIMING: 6:45 - 8:00]
Before running code, we audited the specifications to see why this gap exists today.
In O-RAN O1 (ETSI TS 104 043 V11), basic get-config and edit-config are mandatory, and provisioning state must survive a reset—but NETCONF event notifications and confirmed commit are left optional.
In 3GPP TS 28.532, notifyMOIChanges has an optional sourceIndicator, but it's coarse: two different SMO rApps both show up identically as "Management_operation."
In IETF RFC 6241 confirmed commit, a subtle clause asymmetry exists: Section 8.4.4.1 requires an invalid-value error if persist-id mismatches on cancel-commit, but Section 8.4.5.1 omits what happens when a persist-id is sent on <commit> while no confirmed commit is pending!
Meanwhile, the good news is right on row 4: IETF RFC 6470 plus RFC 5277 replay already records username, session-id, and target XPath—so O1 doesn't need a new protocol, it needs a mandatory profile.
""")

    # ---------------- Slide 8: Empirical Results on 2 C Stacks (8:00 - 9:45) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "6 · Testing Two Production C NETCONF Servers",
               "netopeer2 and Clixon Failed in Opposite Ways")
    add_card(s, 0.75, 1.85, 5.75, 3.80, "C BASELINE 1 · netopeer2 + sysrepo (USED IN O-RAN SC)",
             "Stale Token Bug After Restart (T3c)",
             "• Restart Bug: Server restarted, rolled back our agent's commit (logged as session-id=0), and ops2 unlocked cell-1—yet netopeer2 STILL returned <ok/> for our dead persist-id (false credit!).\n\n"
             "• What Worked (7/7 Exact): RFC 6470 + 5277 Session-ID Replay got all 7/7 cases right (0 wrong credits) across 10/10 repeat runs.",
             border_color=TEAL, body_size=13.8)
    add_card(s, 6.83, 1.85, 5.75, 3.80, "C BASELINE 2 · Clixon (2ND INDEPENDENT STACK)",
             "Accepts Never-Issued Tokens (T2, T3b, T5)",
             "• Idle-Phase Bug: Whenever no confirmed commit was active, Clixon accepted a persist-id that was NEVER ISSUED as a plain <commit/> -> 4/7 wrong credits!\n\n"
             "• Missing Replay: Does not implement optional RFC 6470 config-change notifications, leaving reconnecting agents blind.",
             border_color=RED, body_size=13.8)
    add_banner(s, 0.75, 5.88, 11.83, 0.86,
               "Bottom Line Across Both C Stacks: Plain <get-config> read-back caused 4/7 WRONG CREDITS on every server. Session-ID Replay (RFC 6470 + 5277) achieved 7/7 EXACT on netopeer2.",
               fill_color=NAVY, text_color=WHITE, size=14.5)
    add_footer(s, "Main Deck · Slide 8 of 12 · Full per-scenario matrices preserved in Appendix Slides 18 & 19")
    add_notes(s, """
[TIMING: 8:00 - 9:45]
When we ran our 7 fault cases against two independent open-source C NETCONF servers—netopeer2 (which powers O-RAN SC's O-DU O1 stack) and Clixon—both failed on confirmed-commit tokens in opposite ways!
On netopeer2, look at T3c: our agent started a confirmed commit, the server crashed and rolled it back, and ops2 unlocked cell-1. When our agent reconnected and probed its old, rolled-back persist-id, netopeer2 still returned <ok/>—causing a silent false credit! However, netopeer2's RFC 6470 + 5277 session-ID replay got 7 out of 7 exact with zero errors.
On Clixon, whenever no confirmed commit was pending (T2, T3b, T5), sending a persist-id that had NEVER been issued was accepted with <ok/> because of that RFC 6241 Section 8.4.5.1 gap—giving 4 out of 7 wrong credits!
And across every single server, plain <get-config> read-back caused 4 out of 7 wrong credits.
""")

    # ---------------- Slide 9: Rust Reference Server (9:45 - 11:00) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "7 · Constructive Reference Server · mgunjan/o1-netconfd-rs (14686f9)",
               "Proving Both C Bugs Are Fixable Cleanly in One Binary")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "1 · SINGLE ACID redb COMMIT",
             "Write-Before-Notify",
             "• Commits datastore state + SHA-256 hash-chained audit WAL in one ACID redb transaction BEFORE updating memory or notifying subscribers.\n\n• Lagging RFC 5277 clients recover missed events from the WAL.",
             border_color=TEAL, body_size=14.0)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "2 · RESTART STATE MACHINE",
             "Zero Stale or Unissued IDs",
             "• Algebraic state (Idle | PendingConfirmed): startup recovery restores pre-commit state and resets to Idle in one transaction.\n\n• Emits RFC 6470 <server/> on rollback and rejects both unissued & rolled-back tokens (7/7 exact).",
             border_color=AMBER, body_size=14.0)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "3 · SELF-CONTAINED RUST",
             "Zero External C Libraries",
             "• Pure async Rust (tokio, russh, quick-xml, redb) with 35/35 CI tests passing.\n\n• Non-standard provenance extensions isolated in urn:mgunjan:*; excluded from Rule 1 because it is author-built.",
             border_color=NAVY, body_size=14.0)
    add_footer(s, "Main Deck · Slide 9 of 12 · Tested across SIGKILL process restarts, injected I/O faults & L4 TCP drops")
    add_notes(s, """
[TIMING: 9:45 - 11:00]
To prove constructively that both C failure modes can be eliminated cleanly without external C dependencies, I built o1-netconfd-rs in Rust.
First, every mutation commits datastore state and a SHA-256 hash-chained notification record in a single ACID redb transaction BEFORE updating in-memory state or emitting live notifications.
Second, confirmed commit is modeled as an explicit Idle-or-Pending state machine: on process restart, recovery restores the pre-commit config, clears the dead persist-id back to Idle, and logs RFC 6470 <changed-by><server/></changed-by>—rejecting both unissued and rolled-back tokens and scoring 7 out of 7 exact on both session replay and persist-id probing.
Now let's switch to the terminal and watch this happen live over real SSH2 NETCONF sessions.
""")

    # ---------------- Slide 10: DEDICATED LIVE STAGE DEMO SLIDE (11:00 - 13:30) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.50, 11.6, 0.35,
             "8 · LIVE STAGE DEMO · REAL SSH2 NETCONF ON LOOPBACK (127.0.0.1 · ZERO WI-FI REQUIRED)",
             size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 0.90, 11.6, 0.72,
             "Live Demo: Read-Back Fails, Session Replay Succeeds",
             size=27, color=WHITE, bold=True)
    add_banner(s, 0.85, 1.82, 11.62, 0.72,
               "Demo 1 (~15s):  .venv/bin/python demo_two_histories.py",
               fill_color=RGBColor(0x1B, 0x31, 0x56), text_color=GOLD, size=16.5, mono=True)
    add_text(s, 0.95, 2.62, 11.4, 0.78,
             "Runs H1 (our edit applied, reply dropped) and H2 (our edit lost, ops2 unlocked cell-1) side-by-side over SSH2:\n"
             "-> Watch <get-config> return identical UNLOCKED in both, while RFC 6470 session-id flips MINE (CREDIT) vs. NOT_MINE (ALERT).",
             size=14.0, color=LIGHT_TEXT)
    add_banner(s, 0.85, 3.60, 11.62, 0.72,
               "Demo 2 (~35s):  ./run_rust_demo.sh --tests T1,T2,T3c,T5 --narrate 3",
               fill_color=RGBColor(0x1B, 0x31, 0x56), text_color=GOLD, size=16.5, mono=True)
    add_text(s, 0.95, 4.40, 11.4, 1.05,
             "Executes live fault injection including SIGKILL server crash/restart (T3c) and shared-account contention (T5):\n"
             "-> Hashes DECISION_RULE.md upfront, prints live wire verdicts, and outputs the agent decision ledger (S1 = wrong credit vs. S2/S3/S4 = 100% exact).",
             size=14.0, color=LIGHT_TEXT)
    add_banner(s, 0.85, 5.65, 11.62, 0.88,
               "What to Watch For on Screen:  T2 & T3c both show read-back = UNLOCKED, yet session-keyed replay & atomic persist-id reset catch ops2's write with 0 wrong credits.",
               fill_color=TEAL, text_color=WHITE, size=14.5)
    add_footer(s, "Main Deck · Slide 10 of 12 · 100% local loopback execution on macOS/Linux · Verify tables anytime with python3 recompute_tables.py --check", dark=True)
    add_notes(s, """
[TIMING: 11:00 - 13:30 — SWITCH TO TERMINAL WINDOW]
Let's run this live right now—everything runs over real SSH2 NETCONF on localhost 127.0.0.1, zero conference Wi-Fi needed.
First, I'll run `demo_two_histories.py` (~15 seconds):
- Point at the side-by-side table at the bottom: in Run A (T1) and Run B (T2), NETCONF `<get-config>` read-back is `UNLOCKED` in both! A state-only agent is completely blind.
- Now point one line down at the recovered RFC 6470 record: Run A matches SMO's session-id 3 (`MINE -> CREDIT`), whereas Run B shows `user=ops2, session-id=9` (`NOT_MINE -> ALERT`).

Second (if on 20-min or 30-min track with time), run `./run_rust_demo.sh --tests T1,T2,T3c,T5 --narrate 3` (~35 seconds):
- Point out `T3c`: `SIGKILL` restarts the server, rollback is recorded as `by: 'server'`, `ops2` unlocks `cell-1`, and the dead `persist-id` is cleanly rejected (`0` wrong credits).
- Switch back to Slide 11.
""")

    # ---------------- Slide 11: 3-Server Scorecard & AI Regret (13:30 - 14:45) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "9 · Summary Scorecard & Downstream AI Impact",
               "Eliminating False Credits Cuts Simulated Policy Regret >6x")
    add_styled_table(
        s, 0.75, 1.82, 6.55, 4.85,
        [2.35, 1.4, 1.4, 1.4],
        ["Recovery Method (7 Cases)", "netopeer2", "Clixon", "Rust Ref."],
        [
            ["Plain Read-Back (<get-config>)", ("4 wrong", "bad"), ("4 wrong", "bad"), ("4 wrong", "bad")],
            ["Replay by Username (RFC 6470)", ("1 wrong (T5)", "bad"), "Unsupported", ("1 wrong (T5)", "bad")],
            ["Persist-ID Probe + Read-Back", ("1 wrong (T3c)", "bad"), ("4 wrong", "bad"), ("7/7 exact", "good")],
            ["Session-ID Replay (RFC 6470+5277)", ("7/7 exact", "good"), "Unsupported", ("7/7 exact", "good")],
        ],
        font_size=12.8
    )
    s.shapes.add_picture(ml_png, Inches(7.50), Inches(1.82), width=Inches(5.08))
    add_card(s, 7.50, 4.38, 5.08, 2.29, "MONTE CARLO BANDIT SIMULATION",
             "ml_impact.py (1,000 Episodes × 20 Seeds)",
             "• At 10% fault rate, read-back's 4/7 false credits raise pure arm-selection regret from 7.2 to 85.4 (>6x in joint ablation).\n• Synthetic sensitivity bound (not live RF data).",
             border_color=TEAL, body_size=13.0, compact_head=True)
    add_footer(s, "Main Deck · Slide 11 of 12 · All tables auto-verified from archived JSONs via python3 recompute_tables.py --check")
    add_notes(s, """
[TIMING: 13:30 - 14:45]
Stepping back, this single table summarizes all 3 servers in plain English:
Row 1: Plain <get-config> read-back makes 4 wrong credit decisions out of 7 on every server.
Row 2: Replay by username fails T5 whenever two apps share a service login.
Row 3: Persist-id probing plus read-back fails T3c after restart on netopeer2, and fails 4 cases on Clixon, while our atomic restart state machine in Rust gets 7 out of 7.
Row 4: Session-ID replay (RFC 6470 + 5277) gets 7 out of 7 exact on both netopeer2 and Rust!
And on the right, feeding those exact empirical false-credit rates into a 1,000-episode contextual bandit controller shows why this matters for 3GPP TS 28.104 and 28.105: false credits raise policy-learning regret more than sixfold.
""")

    # ---------------- Slide 12: Closing Ask & Active Roadmap (14:45 - 16:00) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.80, 11.4, 0.38,
             "10 · CLOSING CALL TO ACTION FOR O-RAN WG10, 3GPP SA5 & IETF NETCONF",
             size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.28, 11.8, 1.15,
             "\"Will two independent O-RAN O1 implementers run these 7 lost-reply and\nrestart cases, and show what evidence their SMO recovers?\"",
             size=22.5, color=WHITE, bold=True)
    asks = [
        ("1", "Profile Existing RFCs on O1 (Zero New Wire Protocol)",
         "Require session-bound RFC 6470 + RFC 5277 replay, per-agent NACM identity, and restart-safe persist-id clearing on autonomous O1 nodes."),
        ("2", "Clarify Idle-Phase persist-id in IETF RFC 6241 §8.4.5.1",
         "Close the clause gap where Clixon accepts never-issued confirmation tokens as plain commits."),
        ("3", "Active Follow-Ups in Our Open Repos (#27 & #28)",
         "Pre-commit rApp conflict prevention via IETF transaction-id If-Match (#27) + live OCUDU/OAI gNB southbound KPI rollback closing T4 (#28)."),
    ]
    for idx, (num, hd, desc) in enumerate(asks):
        yy = 2.95 + idx * 1.12
        add_text(s, 0.85, yy, 0.55, 0.55, num, size=25, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 11.0, 0.40, hd, size=17.2, color=WHITE, bold=True)
        add_text(s, 1.45, yy + 0.39, 11.0, 0.56, desc, size=13.8, color=LIGHT_TEXT)
    add_text(s, 0.85, 6.72, 11.8, 0.4,
             "github.com/mgunjan/o1-evidence-demo  ·  github.com/mgunjan/o1-netconfd-rs (14686f9)  ·  github.com/mgunjan/autonomous-ran-assurance (7a9af72)",
             size=11.2, color=GOLD, bold=True)
    add_notes(s, """
[TIMING: 14:45 - 16:00 — STOP HERE FOR Q&A (APPENDIX SLIDES 13-20 FOLLOW FOR DEEP-DIVE QUESTIONS)]
So I want to leave the O-RAN, 3GPP, and IETF leaders in this room with one concrete, actionable request during the Release 20 study window before Release 21 freezes schemas in 2027:
Will two independent O-RAN O1 implementers run these same 7 lost-reply and process-restart cases under the version-pinned decision rule, and show what evidence their SMO can recover?
1. We don't need a 4-year new protocol—WG10 can profile existing RFC 6470 + 5277 session-ID replay and per-agent NACM identities as mandatory for autonomous O1 nodes.
2. IETF NETCONF can clarify the 1-sentence idle-phase persist-id omission in RFC 6241 Section 8.4.5.1.
3. And in our open-source repos, we are already building the next two steps: pre-commit If-Match rApp conflict prevention (Issue #27) and live OCUDU/OAI gNB KPI rollback to close T4 in hardware-in-the-loop (Issue #28).
Everything is open source and one command to reproduce—thank you, and I welcome your questions!
""")

    # =========================================================================
    # APPENDIX / BACKUP SLIDES: SLIDES 13 - 20 (ALL ORIGINAL DETAILED TABLES PRESERVED)
    # =========================================================================

    # ---------------- Slide 13: Appendix Divider ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 2.25, 11.6, 0.45,
             "APPENDIX · DETAILED REFERENCE TABLES & MATRICES FOR Q&A",
             size=14, color=GOLD, bold=True)
    add_text(s, 0.85, 2.85, 11.6, 1.5,
             "Backup Slides: Full Clause Audits, Per-Scenario D/P/I/X Matrices & Assurance Architecture",
             size=31, color=WHITE, bold=True)
    add_text(s, 0.85, 4.65, 11.4, 1.2,
             "A1 (Slide 14): Multi-Controller AI-RAN Contention Pillars\n"
             "A2 (Slide 15): Operator, Regulatory & Outage Drivers (NGMN, UK CoP, FCC)\n"
             "A3 (Slide 16): Full 6-Row Clause-by-Clause Specification Audit\n"
             "A4–A7 (Slides 17–20): Decision Rules 1–4, Full netopeer2 & Clixon Matrices, 3-Repo Program & Hygiene",
             size=15, color=LIGHT_TEXT)
    add_notes(s, """
[APPENDIX DIVIDER — DO NOT PRESENT UNLESS ASKED IN Q&A]
Use Slides 14–20 during Q&A whenever a chair or delegate asks for exact clause numbers, regulatory citations, or the full per-scenario D/P/I/X scoring matrices.
""")

    # ---------------- Slide 14 (Appendix A1): Multi-Controller AI-RAN Contention ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A1 · Multi-Controller Contention Detail",
               "Competing Writers & Restarts on Shared RAN Cells")
    cw = 2.82
    gap = 0.18
    x0 = 0.75
    cards = [
        ("1 · O1 Management", "SMO & Management Apps (rApps)",
         "Provision cell administrative state, handover policies, and slice parameters over O1 NETCONF/YANG + 3GPP TS 28.532 / TS 28.541."),
        ("2 · Radio Control", "SON & Near-RT RIC Controllers",
         "Modify overlapping cell and RRM parameters concurrently while O1 provisioning operations or confirmed commits are in flight (TS 28.627)."),
        ("3 · Parallel OAM", "EMS & Shared-Account Sessions",
         "Multiple management workflows or automation scripts acting concurrently—sometimes sharing static credentials (T5) or tokens (T6)."),
        ("4 · Cloud Platform", "Process Restarts & Session Drops",
         "Managed-node restarts roll back unconfirmed commits (T3a–T3c) and drop in-flight RPC replies before the SMO reconnects."),
    ]
    for i, (k, h, b) in enumerate(cards):
        add_card(s, x0 + i * (cw + gap), 1.90, cw, 3.60, k, h, b,
                 border_color=(TEAL if i in (0, 1) else CARD_BORDER), body_size=13.0)
    add_banner(s, 0.75, 5.75, 11.83, 0.92,
               "AI-RAN Consequence: Without O1 change provenance, 3GPP TS 28.104 (MDA) & TS 28.105 (AI/ML) pipelines mislabel competing writes and restart rollbacks as outcomes of the agent's own action.",
               fill_color=NAVY, text_color=WHITE, size=14)
    add_footer(s, "Appendix A1 (Slide 14) · O-RAN O1 (ETSI TS 104 043 V11.0.0) · 3GPP TS 28.532, TS 28.627 & Rel-20 TR 32.801-01")
    add_notes(s, """
[APPENDIX A1 — Q&A BACKUP FOR MULTI-CONTROLLER CONTENTION]
Walk through the four concrete writer classes that touch overlapping RAN cell attributes: SMO rApps on O1, SON/Near-RT RIC loops (3GPP TS 28.627), legacy EMS scripts sharing service accounts (T5/T6), and cloud process restarts rolling back unconfirmed commits (T3a-T3c).
""")

    # ---------------- Slide 15 (Appendix A2): Industry, Regulatory & Outage Drivers ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A2 · Operational & Regulatory Drivers",
               "Operators, Regulators, and Outage Reviews Ask \"Who Changed It?\"")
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
    add_footer(s, "Appendix A2 (Slide 15) · NGMN Phase III v1.0 · UK DSIT CoP · FCC DOC-404150A1 · ETSI TS 104 104 · 3GPP TS 28.627")
    add_notes(s, """
[APPENDIX A2 — Q&A BACKUP FOR OPERATOR & REGULATORY MOTIVATION]
Cite exact operator and government reports: NGMN Phase III (August 2026), UK DSIT Telecom Security Code of Practice v1.1 (July 2026), FCC's report on the Feb 2024 AT&T outage (92M+ blocked calls from a network configuration change), and the Rogers 2022 outage (~14 hours root-cause delay).
""")

    # ---------------- Slide 16 (Appendix A3): Full 6-Row Specification Audit ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A3 · Complete Clause Audit",
               "Detailed O-RAN, 3GPP, IETF & ETSI Specification Comparison")
    add_styled_table(
        s, 0.75, 1.85, 11.83, 4.75,
        [3.1, 4.83, 3.9],
        ["Specification", "What It Provides Today", "Gap for Autonomous Attribution"],
        [
            ["O-RAN O1 (ETSI TS 104 043 V11)", "get, get-config, edit-config, lock/unlock mandatory; REQ-GNC-FUN-8 reset persistence", ("Notifications & confirmed commit optional", "bad")],
            ["3GPP TS 28.532 notifyMOIChanges", "Optional sourceIndicator: Resource, Management, SON, Unknown", ("Two rApps both look like Management_operation", "bad")],
            ["YANG NMDA (RFC 8342) vs. O2 SSA", "O2 Kubernetes tracks per-field managedFields; YANG origin only says intended/system", ("Per-leaf writer identity lost at O1 boundary", "bad")],
            ["IETF RFC 6470 + RFC 5277", "netconf-config-change with changed-by (username, session-id) + stream replay", ("Strong candidate, but optional on O1", "good")],
            ["IETF RFC 6241 §8.4 + Erratum 5790", "Confirmed commit with persist-id; §8.4.4.1 specifies mismatch error, §8.4.5.1 omits it", ("Restart optional; §8.4.5.1 allows unissued IDs", "bad")],
            ["ETSI GR ZSM 020 & 3GPP SA3 Rel-20", "Recommends short-lived, purpose-bound agent identities over static shared logins", ("Motivates per-agent NACM & token scoping", "good")],
        ],
        font_size=11.8
    )
    add_footer(s, "Appendix A3 (Slide 16) · Verified against ETSI TS 104 043 V11.0.0, 3GPP TS 28.532 V18.5.0, RFC 6241, RFC 6470, RFC 8342")
    add_notes(s, """
[APPENDIX A3 — Q&A BACKUP FOR CLAUSE-BY-CLAUSE STANDARDS AUDIT]
Use this slide if a 3GPP SA5, O-RAN WG10, or IETF delegate asks about RFC 8342 NMDA origin, RFC 6241 Erratum 5790, or ETSI GR ZSM 020 workload identities.
""")

    # ---------------- Slide 17 (Appendix A4): Pre-Registered Methodology & Decision Rules ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A4 · Pre-Registered Methodology",
               "Five-Outcome Grading (D / P / I / X / U) & Decision Rules 1–4")
    add_card(s, 0.75, 1.90, 5.45, 4.75, "THREE-STEP REPRODUCIBLE PROTOCOL",
             "Every Table Generated from Archived JSONs",
             "1. Paired Fault Cases (T1–T6 + T0 Control + T7 Multi-Cell):\nH1 (SMO applied, reply lost) vs. H2 (SMO dropped, ops2 wrote identical UNLOCKED state), process restarts (T3a–T3c), shared account (T5), cross-principal cancel (T6), and cell-2 noise (T7).\n\n2. Strict 5-Outcome Grading (DECISION_RULE.md v2.0):\nD = exact match, P = partial ownership (NOT_MINE_OR_ABSENT without read-back), I = indeterminate, X = misattributed, U = unscorable oracle.\n\n3. SHA-256 Rule Digest Stored in Every Run Envelope.",
             body_size=13.0)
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
    add_footer(s, "Appendix A4 (Slide 17) · DECISION_RULE_v1.md & DECISION_RULE.md v2.0 tracked in git · Verified by CI")
    add_notes(s, """
[APPENDIX A4 — Q&A BACKUP FOR SCORING FORMALISM & ANTI-CHERRY-PICKING RULES]
Explain the 5-outcome grading scale (D, P, I, X, U) and why M5a (persist-id probe alone without read-back) is graded P (partial ownership: NOT_MINE_OR_ABSENT) rather than D when rejected, because rejecting a token proves the pending commit isn't yours, not whether cell-1 is LOCKED or UNLOCKED.
""")

    # ---------------- Slide 18 (Appendix A5): Full netopeer2 Matrix ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A5 · Full netopeer2 Matrix (f196f34)",
               "Per-Scenario D / P / I / X Scores & 10-Run Retrieval Latency")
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
               "10/10 Repeat Runs Identical: Median loopback retrieval latency = 104 ms (read-back), 204 ms (persist-id probe), 317 ms (RFC 5277 replay); 0 session-ID collisions.",
               fill_color=NAVY, text_color=WHITE, size=13.5)
    add_footer(s, "Appendix A5 (Slide 18) · netopeer2 f196f34 · sysrepo 64d9a3a · libnetconf2 33056f7 · libyang bb0d55f")
    add_notes(s, """
[APPENDIX A5 — Q&A BACKUP FOR EXACT NETOPEER2 SCORES & LATENCY]
Full cell-by-cell breakdown on netopeer2/sysrepo. Highlight M4b = 7/7 D, M5a = 2 X (T3a, T3c), M5b = 1 X (T3c), and the 317 ms vs 104 ms loopback replay overhead across 10 repeat runs.
""")

    # ---------------- Slide 19 (Appendix A6): Full 3-Server D/P/I/X Synthesis Table ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A6 · Complete Three-Server Synthesis",
               "Full D / P / I / X & Agent Strategy S1–S4 Comparison (Table VI)")
    add_styled_table(
        s, 0.75, 1.82, 11.83, 4.85,
        [2.83, 3.0, 3.0, 3.0],
        ["Criterion (N=7, U=0)", "netopeer2 f196f34 (C)", "Clixon 3dba587 (C)", "o1-netconfd-rs 14686f9 (Ref.)"],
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
    add_footer(s, "Appendix A6 (Slide 19) · Exact match to Table VI in paper/paper.pdf · Verified by python3 recompute_tables.py --check")
    add_notes(s, """
[APPENDIX A6 — Q&A BACKUP FOR TABLE VI IN THE PAPER]
This is the exact Table VI from the IEEE paper, including S4 (dual-agreement strategy requiring both replay S2 and persist-id S3 to agree, escalating otherwise: 1 escalation on netopeer2, 5 escalations on Clixon, 0 escalations on o1-netconfd-rs).
""")

    # ---------------- Slide 20 (Appendix A7): 3-Repo Assurance Program & Hygiene ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A7 · Cross-Layer Program & Test Hygiene",
               "AuthZ + Q1 + Q2 + Q3 Architecture & Threat-Model Boundaries")
    add_card(s, 0.75, 1.88, 5.75, 4.72, "THREE-REPOSITORY OPEN-SOURCE PROGRAM",
             "End-to-End Autonomous Assurance",
             "• AuthZ (Scoped Authority): Target-version vs. service-epoch separation (autonomous-ran-assurance#1) + --strict-persist-owner mitigating T6 token hijack.\n\n"
             "• Q2 (O1 Provenance): o1-evidence-demo + o1-netconfd-rs (14686f9, 35/35 tests).\n\n"
             "• Q3 (Service SLA Gate): autonomous-ran-assurance (7a9af72, IEEE CQR 2026) — 15 cross-layer 5G Core + O1 scenarios with SHA-256 policy digest binding.",
             border_color=TEAL, body_size=13.0)
    add_card(s, 6.83, 1.88, 5.75, 4.72, "SYSTEMS & PROTOCOL AUDIT HYGIENE",
             "Closing Emulation Residuals",
             "• Wire Transport Drops: Python harness complemented by L4 TCP SSH byte-stream FaultProxy (src/fault_proxy.rs) dropping packets mid-RPC.\n\n"
             "• Namespace Isolation: All non-standard capabilities & schemas isolated in urn:mgunjan:* (zero unapproved 3GPP/O-RAN/IETF URNs).\n\n"
             "• Persistence Scope: Tested across SIGKILL process restarts and injected snapshot/redb write failures (host power-loss out of scope).",
             border_color=AMBER, body_size=13.0)
    add_footer(s, "Appendix A7 (Slide 20) · All three repositories run automated CI checks on GitHub Actions")
    add_notes(s, """
[APPENDIX A7 — Q&A BACKUP FOR SECURITY, CQR Q3 TIE-IN & SYSTEMS HYGIENE]
Use this slide if asked about Nokia Bell Labs EvidenceNet, IEEE CQR Q3 cross-layer assurance, L4 TCP fault injection vs client-side drop emulation, or T6 cross-principal persist-id hijacking.
""")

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
