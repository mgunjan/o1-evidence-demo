#!/usr/bin/env python3
"""
Generate the streamlined 11-slide IEEE RRSA 2026 presentation deck (20-min slot):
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
    add_text(slide, 0.75, 0.82, 11.8, 0.75, title, size=27.5,
             color=(WHITE if dark else INK), bold=True)


def add_footer(slide, text, dark=False):
    add_text(slide, 0.75, 6.96, 11.8, 0.35, text, size=10.8,
             color=(LIGHT_TEXT if dark else MUTED))


def add_card(slide, x, y, w, h, kicker, heading, body, border_color=CARD_BORDER, fill_color=CARD_BG, kicker_color=AMBER, body_size=14.0, compact_head=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    shp.line.color.rgb = border_color
    shp.line.width = Pt(1.5)
    shp.adjustments[0] = 0.03

    cy = y + (0.14 if compact_head else 0.18)
    if kicker:
        add_text(slide, x + 0.24, cy, w - 0.48, 0.26, kicker, size=11.2, color=kicker_color, bold=True)
        cy += (0.25 if compact_head else 0.30)
    add_text(slide, x + 0.24, cy, w - 0.48, (0.36 if compact_head else 0.52), heading, size=(16.5 if compact_head else 17.5), color=INK, bold=True)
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


def add_styled_table(slide, x, y, w, h, col_widths, headers, rows, font_size=13.5):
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

    # ---------------- Slide 1: Title (0:00 - 0:45) ----------------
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
    add_text(s, 0.85, 5.40, 11.4, 0.45,
             "Milind Gunjan · Independent Researcher (milindgunjan@gmail.com)",
             size=17, color=WHITE, bold=True)
    add_text(s, 0.85, 5.95, 11.6, 0.7,
             "Independent research; views are solely the author's own and do not represent any employer.\nOpen artifacts: o1-evidence-demo · o1-netconfd-rs (14686f9) · autonomous-ran-assurance (7a9af72)",
             size=12.5, color=LIGHT_TEXT)

    # ---------------- Slide 2: Setting the Stage in Plain English (0:45 - 2:30) ----------------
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
    add_footer(s, "Slide 2 of 11 · Setting the operational problem before any protocol acronyms")

    # ---------------- Slide 3: Why This Matters Now (2:30 - 4:00) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "2 · Why This Matters for O-RAN & AI-RAN",
               "Why Human CLI Shortcuts Break Autonomous Control Loops")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "MULTI-WRITER CONTENTION",
             "Cloud O2 Has It; RAN O1 Does Not",
             "• Kubernetes (O2) tracks field ownership (managedFields) on every write.\n\n• Across O1, YANG only reports the current value—so SMO rApps, SON, and EMS overwrite shared cells blindly.",
             border_color=TEAL, body_size=14.5)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "AI REWARD POISONING",
             "Corrupted Credit Assignment",
             "• Closed-loop AI/ML (3GPP TS 28.104 / 28.105) learns from (state, my_action -> reward).\n\n• Crediting another controller's edit to your own policy poisons training (>6x higher regret in simulation).",
             border_color=AMBER, body_size=14.5)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "OPERATOR & SECURITY MANDATES",
             "\"Which Agent Changed the Network?\"",
             "• NGMN Phase III (Aug 2026): flags missing cross-domain agent accountability.\n\n• UK Telecom Security CoP & FCC outage reviews require exact change attribution.",
             border_color=RED, body_size=14.5)
    add_footer(s, "Slide 3 of 11 · O-RAN WG2/WG10 · 3GPP Rel-20 TR 32.801-01 · NGMN 2026 · UK DSIT CoP")

    # ---------------- Slide 4: Architecture & 3 Questions (4:00 - 5:45) ----------------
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
    add_footer(s, "Slide 4 of 11 · Proposition 1 in paper: no state-only check (Q1) can answer causal authorship (Q2)")

    # ---------------- Slide 5: Where T1-T6 Come From (5:45 - 7:30) ----------------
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
    add_footer(s, "Slide 5 of 11 · Pre-registered scoring rule (DECISION_RULE.md v2.0) hashed before every test run")

    # ---------------- Slide 6: Why Standards Leave This Open (7:30 - 9:00) ----------------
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
    add_footer(s, "Slide 6 of 11 · You do not need a new wire protocol—O1 needs a tight profile of existing IETF capabilities")

    # ---------------- Slide 7: Empirical Results on 2 C Stacks (9:00 - 11:15) ----------------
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
    add_footer(s, "Slide 7 of 11 · Pinned commits: netopeer2 f196f34 / sysrepo 64d9a3a · Clixon 3dba587 · Raw wire logs in results/")

    # ---------------- Slide 8: Rust Reference Server + Live Demo (11:15 - 14:30) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.55, 11.6, 0.35, "7 · REFERENCE IMPLEMENTATION & LIVE STAGE DEMO (127.0.0.1, ZERO WI-FI)", size=12, color=GOLD, bold=True)
    add_text(s, 0.85, 0.95, 11.6, 0.85, "o1-netconfd-rs: Proving Both Bugs Are Fixable Cleanly", size=29, color=WHITE, bold=True)
    add_card(s, 0.85, 1.95, 3.72, 2.55, "ACID redb PERSISTENCE",
             "Write-Before-Notify",
             "Commits state + SHA-256 audit log in one transaction BEFORE updating memory or notifying clients.",
             border_color=TEAL, body_size=13.5)
    add_card(s, 4.80, 1.95, 3.72, 2.55, "RESTART STATE MACHINE",
             "Zero Stale or Fake Tokens",
             "Atomically resets pending commits on restart with RFC 6470 <server/> -> 7/7 exact on both replay & probe.",
             border_color=GOLD, body_size=13.5)
    add_card(s, 8.75, 1.95, 3.72, 2.55, "SELF-CONTAINED RUST",
             "Zero External C Libraries",
             "35/35 CI tests passing; custom extensions isolated in urn:mgunjan:* (excluded from Rule 1 as author ref.).",
             border_color=TEAL, body_size=13.5)
    add_banner(s, 0.85, 4.78, 11.62, 0.78,
               "$ python3 demo_two_histories.py   &&   ./run_rust_demo.sh --tests T1,T2,T3c,T5",
               fill_color=RGBColor(0x1B, 0x31, 0x56), text_color=GOLD, size=16.5, mono=True)
    add_text(s, 0.85, 5.75, 11.6, 0.95,
             "Live Demo (<90s): Runs real SSH2 NETCONF sessions side by side—showing identical UNLOCKED read-back vs. exact session-ID attribution across lost replies, competing ops2 edits, and SIGKILL server restarts.",
             size=15, color=LIGHT_TEXT)
    add_footer(s, "Slide 8 of 11 · github.com/mgunjan/o1-netconfd-rs (14686f9)", dark=True)

    # ---------------- Slide 9: 3-Server Scorecard & AI Regret (14:30 - 16:30) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "8 · Summary Scorecard & Downstream AI Impact",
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
    add_footer(s, "Slide 9 of 11 · All tables auto-verified from archived JSONs via python3 recompute_tables.py --check")

    # ---------------- Slide 10: End-to-End Program & Next Steps (16:30 - 18:00) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "9 · Complete Assurance Picture & Active Roadmap",
               "Pairing O1 Provenance (Q2) with AuthZ & Live RAN KPIs (Q3)")
    add_card(s, 0.75, 1.85, 3.78, 4.80, "1 · SCOPED AGENT IDENTITY",
             "AuthZ (WG11 / SA3)",
             "• Unique per-agent NACM identities prevent T5 shared-login ambiguity.\n\n• Principal-scoped persist-id (--strict-persist-owner) blocks T6 cross-session cancel.",
             body_size=14.0)
    add_card(s, 4.77, 1.85, 3.78, 4.80, "2 · PRE- & POST-WRITE PROVENANCE",
             "Q2 + Conflict Prevention",
             "• Today: Session-bound RFC 6470 + 5277 replay solves post-drop attribution (7/7).\n\n• Next (Issue #27): IETF transaction-id If-Match preconditions to block conflicting rApp edits pre-commit.",
             border_color=AMBER, body_size=14.0)
    add_card(s, 8.79, 1.85, 3.78, 4.80, "3 · LIVE RADIO KPI ROLLBACK",
             "Q3 Closure (OCUDU / OAI)",
             "• Today: 15-case CQR cross-layer assurance suite (autonomous-ran-assurance).\n\n• Next (Issue #28): Live OCUDU/OAI gNB over --southbound-sock to auto-rollback confirmed commits on RF KPI drop (T4).",
             border_color=TEAL, body_size=14.0)
    add_footer(s, "Slide 10 of 11 · Three open-source repos with automated CI: o1-evidence-demo · o1-netconfd-rs · autonomous-ran-assurance")

    # ---------------- Slide 11: The Ask to IEEE RRSA (18:00 - 19:30) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.95, 11.4, 0.4, "10 · CLOSING CALL TO ACTION FOR O-RAN WG10, 3GPP SA5 & IETF NETCONF", size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.48, 11.6, 1.25,
             "\"Will two independent O-RAN O1 implementers run these 7 lost-reply and\nrestart cases, and show what evidence their SMO recovers?\"",
             size=24.5, color=WHITE, bold=True)
    asks = [
        ("1", "Profile Existing RFCs on O1 (Zero New Wire Protocol)",
         "Require session-bound RFC 6470 + RFC 5277 replay and restart-safe persist-id clearing for autonomous O1 nodes."),
        ("2", "Clarify Idle-Phase persist-id in IETF RFC 6241 §8.4.5.1",
         "Close the ambiguity where Clixon accepts never-issued confirmation tokens as plain commits."),
        ("3", "Reproduce Everything in One Command Today",
         "Clone github.com/mgunjan/o1-evidence-demo -> run ./run_rust_demo.sh & python3 recompute_tables.py --check."),
    ]
    for idx, (num, hd, desc) in enumerate(asks):
        yy = 3.20 + idx * 1.05
        add_text(s, 0.85, yy, 0.55, 0.55, num, size=25, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 11.0, 0.42, hd, size=17.5, color=WHITE, bold=True)
        add_text(s, 1.45, yy + 0.40, 11.0, 0.52, desc, size=14.0, color=LIGHT_TEXT)
    add_text(s, 0.85, 6.75, 11.8, 0.4,
             "github.com/mgunjan/o1-evidence-demo  ·  github.com/mgunjan/o1-netconfd-rs (14686f9)  ·  github.com/mgunjan/autonomous-ran-assurance (7a9af72)",
             size=11.2, color=GOLD, bold=True)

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
