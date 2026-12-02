#!/usr/bin/env python3
"""
Generate the IEEE RRSA 2026 presentation deck:
  - 13 Main Talk slides (Title, Disclaimer, Plain-English Stage-Setting, 4 Competing Writers,
    Operators/Regulators/Outages, Q1/Q2/Q3, 3-Axis Fault Suite, Spec Gap, C Baselines,
    Rust Reference, Live AI-RAN Agent Arena Demo, Scorecard + Regret, Closing Ask)
  - 6 Appendix / Backup slides preserving all detailed clause & D/P/I/X matrices for Q&A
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


def render_slide_ml_chart(metrics_json_path: str, png_path: str):
    """Render a projector-readable large-font regret chart directly from archived metrics.json."""
    import json
    from PIL import Image, ImageDraw, ImageFont

    with open(metrics_json_path, "r") as f:
        data = json.load(f)
    res = data["results"]
    ps = sorted(res.keys(), key=lambda k: res[k]["collision_rate"])
    xs = [res[k]["collision_rate"] * 100.0 for k in ps]

    series = [
        ("S1_readback", "Read-Back (S1)", (166, 28, 28)),
        ("S3_c_baseline", "Persist-ID + Read (C)", (200, 112, 0)),
        ("Rust_provenance", "Session Replay (7/7)", (14, 107, 107)),
    ]

    W, H = 1280, 670
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)

    def load_font(sz, bold=False):
        candidates = (
            ["/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial Bold.ttf"]
            if bold else
            ["/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial.ttf"]
        )
        for p in candidates:
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, sz, index=(1 if bold and p.endswith(".ttc") else 0))
                except Exception:
                    try:
                        return ImageFont.truetype(p, sz)
                    except Exception:
                        pass
        return ImageFont.load_default()

    f_title = load_font(34, bold=True)
    f_axis = load_font(27, bold=True)
    f_tick = load_font(24, bold=False)
    f_leg = load_font(25, bold=True)

    # Outer subtle border
    d.rectangle([2, 2, W - 3, H - 3], outline=(216, 212, 204), width=3)

    # Title
    d.text((120, 22), "Simulated Policy-Learning Regret (Fixed Shock)", fill=(18, 35, 62), font=f_title)

    # Plot box
    L, T, R, B = 130, 88, 1230, 560
    ymax = 100.0
    xmax = max(xs)

    def px(x):
        return int(L + (x / xmax) * (R - L))

    def py(y):
        return int(B - (y / ymax) * (B - T))

    # Horizontal grid + Y ticks
    for yv in [0, 20, 40, 60, 80, 100]:
        yy = py(yv)
        d.line([(L, yy), (R, yy)], fill=(230, 232, 236), width=2)
        d.text((L - 58, yy - 13), f"{yv:3d}", fill=(55, 65, 81), font=f_tick)

    # X ticks
    for xv in xs:
        xx = px(xv)
        d.line([(xx, T), (xx, B)], fill=(240, 242, 245), width=2)
        lbl = f"{int(xv)}%"
        d.text((xx - 22, B + 14), lbl, fill=(55, 65, 81), font=f_tick)

    # Axes
    d.line([(L, T), (L, B), (R, B)], fill=(31, 41, 55), width=3)
    d.text((430, H - 52), "Multi-writer ambiguity rate p (%)", fill=(31, 41, 55), font=f_axis)
    # Rotated Y axis label
    y_txt = Image.new("RGBA", (420, 44), (255, 255, 255, 0))
    yd = ImageDraw.Draw(y_txt)
    yd.text((0, 4), "Arm-selection regret", fill=(31, 41, 55), font=f_axis)
    y_rot = y_txt.rotate(90, expand=True)
    img.paste(y_rot, (18, 125), y_rot)

    # Plot curves
    for key, label, col in series:
        pts = [(px(xv), py(res[k]["regimes"][key]["policy_learning_regret"]["mean"])) for k, xv in zip(ps, xs)]
        d.line(pts, fill=col, width=7)
        for cx, cy in pts:
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=col, outline=(255, 255, 255), width=2)

    # Legend box (top-right inside plot area, clear of the 85.4 peak at p=10%)
    lx, ly = 780, 96
    d.rounded_rectangle([lx, ly, lx + 430, ly + 132], radius=10, fill=(255, 255, 255), outline=(205, 209, 216), width=2)
    for i, (_, label, col) in enumerate(series):
        yy = ly + 22 + i * 38
        d.line([(lx + 18, yy + 10), (lx + 68, yy + 10)], fill=col, width=7)
        d.ellipse([lx + 35, yy + 2, lx + 51, yy + 18], fill=col)
        d.text((lx + 84, yy - 5), label, fill=(18, 35, 62), font=f_leg)

    img.save(png_path, "PNG")


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    ml_png = os.path.join(HERE, "_fig_ml_impact_slide.png")
    render_slide_ml_chart(os.path.join(ROOT, "results", "ml_impact", "metrics.json"), ml_png)

    # =========================================================================
    # MAIN TALK DECK: SLIDES 1 - 13 (20-MINUTE SLOT: ~13m SLIDES + 2.5m DEMO + Q&A)
    # =========================================================================

    # ---------------- Slide 1: Title (0:00 - 0:30) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 1.30, 11.6, 0.4,
             "IEEE OPEN RAN RRSA · 2 DECEMBER 2026 · JHU/APL",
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
             "Open-source benchmarks & reference server: github.com/mgunjan/o1-evidence-demo",
             size=12.5, color=LIGHT_TEXT)
    add_notes(s, """
[TIMING: 0:00 - 0:25 | 10-MIN FAST PATH: skip Slides 4-5 in 15s each; in Live Demo run only Steps 1 & 2 (no live server kill)]
Good evening everyone—my name is Milind Gunjan, presenting today strictly as an Independent Researcher.
When an O1 session drops mid-operation, how does an autonomous RAN agent know whether its own configuration change succeeded—or whether another controller or a restart acted on that cell instead?
""")

    # ---------------- Slide 2: Disclaimer & Scope (0:30 - 0:55) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Disclaimer & Research Scope",
               "Independent Personal Research & Methodological Boundaries")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "1 · PERSONAL CAPACITY",
             "Independent Research",
             "• Conducted solely in the author's personal capacity as an Independent Researcher.\n\n• All views, code, findings, and recommendations are strictly the author's own and do not represent the views or positions of any employer or organization.",
             border_color=NAVY, body_size=14.0)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "2 · TESTBED SCOPE",
             "Open-Source vs. Commercial Gear",
             "• Empirical tests evaluate two widely used open-source C NETCONF servers (netopeer2, Clixon) plus an author-built Rust reference server.\n\n• Findings apply strictly to the tested open-source stacks—not to commercial vendor O1 products until tested in a multi-vendor lab.",
             border_color=AMBER, body_size=14.0)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "3 · SIMULATION BOUNDARY",
             "Protocol Evidence vs. RF KPIs",
             "• Wire NETCONF tests measure exact protocol evidence after lost replies and process restarts.\n\n• Downstream AI/ML regret plots are controlled Monte Carlo sensitivity bounds, not live RF field measurements.",
             border_color=TEAL, body_size=14.0)
    add_footer(s, "Main Deck · Slide 2 of 13 · Scope & research boundaries")
    add_notes(s, """
[TIMING: 0:30 - 0:55]
Before diving in, one quick 20-second disclaimer on scope:
First, this is strictly independent personal research—the views and code are solely my own and do not represent any employer.
Second, our wire experiments test two widely used open-source C NETCONF servers—netopeer2 and Clixon—plus an author-built Rust reference server. We make zero claims about commercial vendor O1 equipment from open-source tests alone; inviting commercial vendors to run this same suite is our closing call to action.
Third, we strictly separate live wire protocol measurements from our downstream Monte Carlo ML sensitivity simulation.
""")

    # ---------------- Slide 3: Setting the Stage in Plain English (0:55 - 2:15) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "1 · Setting the Stage",
               "What Happens When an AI Agent Loses Its O1 Reply?")
    add_card(s, 0.75, 1.85, 3.78, 3.65, "STEP 1 · IN-FLIGHT DROP",
             "Agent Sends Edit, Reply Is Lost",
             "An Energy-Saving rApp (an AI app in the SMO, O-RAN's management system) sends \"UNLOCK cell-1\" (turn the cell on) over O-RAN's O1 management interface (NETCONF over SSH).\n\nBefore the <ok/> reply comes back, the SSH session drops.",
             border_color=AMBER, body_size=13.4)
    add_card(s, 4.77, 1.85, 3.78, 3.65, "STEP 2 · SHARED CELL REALITY",
             "Other Writers Touch cell-1 Too",
             "On a real RAN, that agent is not alone.\n\nWhile it reconnects, a Mobility rApp, a Self-Organizing Network (SON) controller, or a pod restart can change cell-1.",
             border_color=TEAL, body_size=14.2)
    add_card(s, 8.79, 1.85, 3.78, 3.65, "STEP 3 · TODAY'S SHORTCUT",
             "Read-Back Takes False Credit",
             "Today's controllers reconnect, run <get-config> (read the cell's current setting), see cell-1 = UNLOCKED (on), and mark the job \"Success\"—falsely claiming credit even when another app made the change!",
             border_color=RED, body_size=13.6)
    add_banner(s, 0.75, 5.80, 11.83, 0.92,
               "Core Problem: Reading current state (<get-config>) tells an agent WHAT the cell looks like right now — never WHO caused the change.",
               fill_color=NAVY, text_color=GOLD, size=15.8)
    add_footer(s, "Main Deck · Slide 3 of 13 · Setting the operational problem in plain English")
    add_notes(s, """
[TIMING: 0:55 - 2:15]
Let's set the stage with a plain-English story—no RFC numbers yet.
Imagine an Energy-Saving AI agent—an rApp in the SMO—wants to wake up a sleeping radio cell, cell-1.
In Step 1, it opens a NETCONF-over-SSH session across O1 and sends "set cell-1 to UNLOCKED." Right at that moment, the TCP or SSH session drops before the <ok/> reply arrives.
In Step 2, remember that on a real radio network, that rApp is not alone: a Mobility rApp, a SON controller, a human engineer, or a pod restart can touch cell-1 during that exact window.
In Step 3, how does almost every SMO script or controller recover today? It reconnects, runs <get-config>, sees cell-1 is UNLOCKED, and says "Great, my change worked!"
That shortcut confuses WHAT the state is right now with WHO caused the transition.
""")

    # ---------------- Slide 4: 4 Competing Writers + O2-vs-O1 Gap (2:15 - 3:35) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "2 · Multi-Controller Reality (From O-RAN to AI-RAN)",
               "Four Competing Actors Touch Shared RAN Cells Over O1")
    cw = 2.82
    gap = 0.18
    x0 = 0.75
    cards = [
        ("1 · O1 MANAGEMENT", "SMO & AI rApps",
         "Provision cell admin state, handover policies, and slice parameters over O1 NETCONF/YANG + 3GPP TS 28.532."),
        ("2 · RADIO CONTROL", "SON & Near-RT RIC",
         "Modify overlapping cell and radio-resource (RRM) parameters concurrently while O1 edits or confirmed commits (changes that auto-roll back unless confirmed) are in flight (TS 28.627)."),
        ("3 · PARALLEL OAM", "EMS & Shared Scripts",
         "Element Management (EMS) and parallel automation workflows acting concurrently—often sharing static service logins or tokens."),
        ("4 · CLOUD PLATFORM", "Pod Restarts & Drops",
         "Managed-node restarts roll back unconfirmed commits and drop in-flight RPC replies before the SMO reconnects."),
    ]
    for i, (k, h, b) in enumerate(cards):
        add_card(s, x0 + i * (cw + gap), 1.88, cw, 3.60, k, h, b,
                 border_color=(TEAL if i in (0, 1) else CARD_BORDER), body_size=13.2)
    add_banner(s, 0.75, 5.75, 11.83, 0.95,
               "Cloud (O2 DMS) vs. Radio (O1): Kubernetes, one O2 DMS profile, records per-field controller ownership (managedFields); O1 has no equivalent, so analytics and ML that learn from change history inherit the ambiguity.",
               fill_color=NAVY, text_color=WHITE, size=13.8)
    add_footer(s, "Main Deck · Slide 4 of 13 · O-RAN WG6 (O2 DMS) vs. WG10 (O1) · 3GPP TS 28.532, TS 28.627 & Rel-20 TR 32.801-01")
    add_notes(s, """
[TIMING: 2:15 - 3:20]
Four groups touch the same radio cell: SMO rApps, SON/Near-RT RIC controllers, parallel EMS scripts, and cloud restarts.
Contrast the bottom bar: Kubernetes—one O2 DMS profile—stamps per-field controller ownership via managedFields. On O1 (NETCONF/YANG), there is no equivalent, so analytics and ML that learn from change history inherit the ambiguity.
""")

    # ---------------- Slide 5: Operators, Regulators & Outages (3:35 - 4:50) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "3 · Operational, Regulatory & Outage Urgency",
               "Operators, Regulators & Outage Reviews All Ask \"Who Changed It?\"")
    add_styled_table(
        s, 0.75, 1.88, 11.83, 4.68,
        [2.1, 5.33, 4.4],
        ["Driver", "Real-World Operational Evidence", "Current Standards Anchor"],
        [
            ["Operators", "NGMN Phase III (Aug 2026): \"no standardised framework yet to manage agent identity, authorisation, and safe operation across domains\"", "O-RAN WG11 mandates per-user access control (NACM) on O1 (ETSI TS 104 104 V9.1.0)"],
            ["Regulators", "UK Telecom Security Code of Practice (v1.1, Jul 2026): privileged access logged; configs audited \"to detect unexpected changes\"", "O1 V11.0.0 leaves NETCONF notifications & confirmed commit optional, so per-writer change evidence is not guaranteed"],
            ["Outages", "FCC report on AT&T's Feb 2024 nationwide outage (DOC-404150A1): traced to a configuration change with insufficient change-approval controls", "FCC DOC-404150A1 highlights change-approval controls"],
            ["Multi-Writer AI-RAN", "O-RAN WG2 Conflict Management; 3GPP Rel-20 TR 32.801-01 studies AI agents as OAM consumers across O-CU & O-DU", "3GPP TS 28.627 requires reporting \"which SON functions modified parameter(s)\""],
        ],
        font_size=12.6
    )
    add_footer(s, "Main Deck · Slide 5 of 13 · NGMN Phase III v1.0 · UK DSIT CoP v1.1 · FCC DOC-404150A1 · ETSI TS 104 104 · 3GPP TS 28.627")
    add_notes(s, """
[TIMING: 3:35 - 4:50]
This is not an academic edge case—operators, regulators, and outage post-mortems are all demanding the exact same capability:
- Operators: NGMN's August 2026 Phase III paper explicitly warns there is no standardized framework yet to manage agent identity and accountability across domains.
- Regulators: The UK Telecom Security Code of Practice requires logging privileged changes to detect unexpected configuration edits.
- Real Outages: The FCC's report on the February 2024 AT&T nationwide outage traced it to a configuration change with insufficient change-approval controls.
- Yet in O-RAN O1 V11 today, the exact NETCONF mechanisms that record who changed a cell remain optional.
""")

    # ---------------- Slide 6: Architecture & 3 Questions (4:50 - 5:55) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "4 · Separating Three Different Questions",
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
             "Needs live RAN PM counters (throughput, BLER, cell state) after the edit.",
             border_color=TEAL, body_size=13.5, compact_head=True)
    add_footer(s, "Main Deck · Slide 6 of 13 · Key insight: no state-only snapshot (Q1) can ever prove who authored a change (Q2)")
    add_notes(s, """
[TIMING: 4:50 - 5:55]
To make this crisp for standardization, we separate post-reconnect verification into three distinct questions:
Q1 is Current State: "What is cell-1 set to right now?" <get-config> answers Q1, and Q1 alone can never distinguish your write from a competing write to the same target value.
Q2—the focus of this talk—is Change Provenance: "Did MY specific session and operation cause that transition?" Answering Q2 requires a durable, retrievable record binding principal, session-id, operation reference, and target leaf across drops and restarts.
And Q3 is Radio KPI Health: "Even if my config landed, did RF and user throughput actually recover?" Config logs cannot see RF hardware faults—so Q2 must ultimately pair with Q3 live KPI monitoring.
""")

    # ---------------- Slide 7: How We Derived Our 7 Fault Cases (5:55 - 7:10) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "5 · Our Test Scenarios (Author-Defined, Not From a Standard)",
               "Seven Lost-Reply Scenarios Modelled on Common Failure Situations")
    s.shapes.add_picture(os.path.join(PAPER, "fig_paired_histories.png"),
                         Inches(0.65), Inches(1.82), width=Inches(6.25))
    add_banner(s, 0.65, 6.12, 6.25, 0.78,
               "Diagram key: H1 / H2 = the two possible histories · MINE = the agent's own change · NOT MINE = another app's change · S1 = today's read-back recovery",
               fill_color=NAVY, text_color=WHITE, size=11.0)
    add_card(s, 7.10, 1.82, 5.48, 4.92, "TEST IDs ARE THE AUTHOR'S OWN LABELS",
             "7 Scenarios Grouped Into 3 Situations",
             "1. Network Drop & Contention (2 cases):\n"
             "   • T1 (Reply Lost — MINE): Edit applied; SSH reply dropped.\n"
             "   • T2 (Competing App — NOT MINE): Request lost; ops2 unlocked cell-1.\n\n"
             "2. Cloud Pod Crash & Restart Mid-Commit (3 cases):\n"
             "   • T3a / T3b / T3c: Server restarts during a confirmed commit—rolling back alone, or followed by ops2 unlocking cell-1.\n\n"
             "3. Shared Credentials & Session Hijack (2 cases):\n"
             "   • T5 (Shared Login): Two apps share one \"smo\" SSH username.\n"
             "   • T6 (Cross-Session Cancel): Another session cancels the commit.",
             border_color=AMBER, body_size=13.0)
    add_footer(s, "Main Deck · Slide 7 of 13 · Plus baseline sanity control (T0), multi-cell noise (T7), and Q3 RF KPI boundary (T4)")
    add_notes(s, """
[TIMING: 5:55 - 7:10]
Where do our 7 fault test cases come from? To be clear: the T-numbers and groupings are my own labels, not from O-RAN, 3GPP, or IETF. I chose these scenarios because they are situations operators actually hit on a cloud-native O1 cell, and I grouped them into three for readability:
Group 1 — Network Drop & Contention (2 cases): T1 where our edit succeeded and only the reply dropped (truth = MINE), paired with T2 where our request never arrived and a competing writer ops2 unlocked cell-1 (truth = NOT MINE). Notice on the left diagram that both produce identical UNLOCKED XML!
Group 2 — Cloud Pod Crash & Restart (3 cases: T3a, T3b, T3c): Server restarts right in the middle of a confirmed commit—either rolling back cleanly alone, or followed immediately by ops2 unlocking cell-1.
Group 3 — Shared Credentials & Session Isolation (2 cases): T5 where two different apps share the same "smo" login, and T6 where another session cancels a pending commit.
""")

    # ---------------- Slide 8: Specification Gap (7:10 - 8:20) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "6 · Specification Gap",
               "Why Current O-RAN, 3GPP & IETF Specs Leave Attribution Open")
    add_styled_table(
        s, 0.75, 1.88, 11.83, 4.75,
        [3.1, 4.63, 4.1],
        ["Standard", "What Exists Today", "Why Agents Still Misattribute Writes"],
        [
            ["O-RAN O1 (ETSI TS 104 043 V11)", "Mandates basic get-config & edit-config; requires state persistence across reset", ("Event replay & confirmed commit are OPTIONAL", "bad")],
            ["3GPP TS 28.532 (notifyMOIChanges)", "Optional coarse sourceIndicator (Management vs. SON vs. Resource)", ("Two rApps both appear as 'Management_operation'", "bad")],
            ["IETF RFC 6241 (Confirmed Commit)", "persist-id token lets a reconnecting client confirm or probe its commit", ("§8.4.5.1 omits idle-phase mismatch error; restart optional", "bad")],
            ["IETF RFC 6470 + 5277 (Session Replay)", "Records (username, session-id, target) on every edit + stream replay", ("Session-ID replay resolved 7/7 on netopeer2; username replay fails on shared logins", "good")],
        ],
        font_size=13.5
    )
    add_footer(s, "Main Deck · Slide 8 of 13 · Audited against O1 V11.0.0 & TS 28.532 V18.5.0 · Full 6-row clause audit in Appendix Slide 15")
    add_notes(s, """
[TIMING: 7:10 - 8:20]
Why do current standards leave this open? Four crisp facts:
In O-RAN O1 V11, basic get-config and edit-config are mandatory, and provisioning state must survive reset—but NETCONF notifications and confirmed commit are optional.
In 3GPP TS 28.532, notifyMOIChanges only offers a coarse sourceIndicator where two different rApps both look like "Management_operation."
In IETF RFC 6241 confirmed commit, Section 8.4.4.1 requires an invalid-value error on a mismatched persist-id during cancel-commit, but Section 8.4.5.1 omits what happens when a persist-id is sent on <commit> while no commit is pending!
Meanwhile, row 4 is the good news: IETF RFC 6470 plus RFC 5277 replay already records username, session-id, and target XPath—so O1 doesn't need a new protocol, it needs a mandatory profile.
""")

    # ---------------- Slide 9: Empirical Results on 2 C Stacks (8:20 - 9:50) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "7 · Testing Two Open-Source C NETCONF Servers",
               "netopeer2 and Clixon Diverged in Different Cases")
    add_card(s, 0.75, 1.85, 5.75, 3.80, "C BASELINE 1 · netopeer2 + sysrepo",
             "Stale Token Accepted After Restart (T3c)",
             "• Observed (T3c): Server restarted, rolled back our agent's commit (logged as session-id=0), and ops2 unlocked cell-1—yet netopeer2 still returned <ok/> for our stale persist-id (false credit).\n\n"
             "• What Worked (7/7 Exact): RFC 6470 + 5277 Session-ID Replay resolved all 7/7 cases (0 wrong credits) across 10/10 repeat runs.",
             border_color=TEAL, body_size=13.8)
    add_card(s, 6.83, 1.85, 5.75, 3.80, "C BASELINE 2 · Clixon (2ND INDEPENDENT STACK)",
             "Accepts Never-Issued Tokens (T2, T3b, T5)",
             "• Observed (Idle Phase): Whenever no confirmed commit was active, Clixon accepted an unissued persist-id as a plain <commit/> -> 4/7 wrong credits.\n\n"
             "• Missing Replay: Does not implement optional RFC 6470 config-change notifications in the tested build.",
             border_color=RED, body_size=13.8)
    add_banner(s, 0.75, 5.88, 11.83, 0.86,
               "Bottom Line: Plain <get-config> read-back made 4 of 7 WRONG-CREDIT decisions (claiming another app's change as its own) on every server. Session-ID Replay (RFC 6470 + 5277) was exact in 7 of 7 on netopeer2.",
               fill_color=NAVY, text_color=WHITE, size=14.5)
    add_footer(s, "Main Deck · Slide 9 of 13 · Full per-scenario matrices preserved in Appendix Slides 17 & 18")
    add_notes(s, """
[TIMING: 8:20 - 9:30]
Running our 7 cases against two independent open-source C NETCONF servers—netopeer2 and Clixon—showed divergences in different cases:
On netopeer2 (T3c), after a restart rollback and an ops2 unlock, probing the stale persist-id still returned <ok/>; however, RFC 6470 + 5277 session-ID replay resolved 7/7 across 10 repeat runs.
On Clixon, when no confirmed commit was active (T2, T3b, T5), an unissued persist-id was accepted as a plain commit—yielding 4/7 wrong credits—and RFC 6470 notifications were not supported in the tested build.
""")

    # ---------------- Slide 10: Rust Reference Server (9:50 - 10:50) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "8 · Constructive Reference Implementation",
               "Showing Both Divergences Are Avoidable")
    add_card(s, 0.75, 1.85, 3.78, 4.75, "1 · ATOMIC PERSISTENCE",
             "Write-Before-Notify",
             "• Commits configuration state and tamper-evident audit log in one atomic transaction BEFORE updating memory or notifying subscribers.\n\n• Reconnecting clients never miss an edit during replay.",
             border_color=TEAL, body_size=14.0)
    add_card(s, 4.77, 1.85, 3.78, 4.75, "2 · RESTART STATE MACHINE",
             "Zero Stale or Unissued IDs",
             "• Explicit confirmed-commit state machine: on server restart, recovery restores pre-commit config and clears pending tokens atomically.\n\n• Logs RFC 6470 <server/> on rollback and achieves 7/7 exact on both replay & probe.",
             border_color=AMBER, body_size=14.0)
    add_card(s, 8.79, 1.85, 3.78, 4.75, "3 · SELF-CONTAINED REFERENCE",
             "Open-Source Reference Server",
             "• Lightweight single-binary Rust NETCONF server with zero external C library dependencies.\n\n• Built solely to demonstrate that the session-bound profile is cleanly implementable (not counted as an independent vendor stack).",
             border_color=NAVY, body_size=14.0)
    add_footer(s, "Main Deck · Slide 10 of 13 · Verified across live server restarts, write failures, and transport drops")
    add_notes(s, """
[TIMING: 9:50 - 10:50]
To prove constructively that both C failure modes can be eliminated cleanly, I built a lightweight open-source Rust reference O1 server.
First, every mutation commits configuration state and a hash-chained audit record atomically BEFORE updating in-memory state or emitting live notifications.
Second, confirmed commit uses an explicit restart-safe state machine: on server restart, recovery restores the pre-commit config, clears dead confirmation tokens, and logs RFC 6470 <changed-by><server/></changed-by>—achieving 7 out of 7 exact on both session replay and token probing.
Now let's switch to a live demonstration and watch both agents face these exact failures over real SSH2 NETCONF!
""")

    # ---------------- Slide 11: DEDICATED LIVE STAGE DEMO SLIDE (10:50 - 13:20) ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.50, 11.6, 0.35,
             "9 · LIVE STAGE DEMONSTRATION · REAL SSH2 NETCONF (LOCAL LOOPBACK · ZERO WI-FI)",
             size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 0.90, 11.6, 0.72,
             "Live Demo: Same Cell State, Opposite Ground Truth",
             size=28, color=WHITE, bold=True)
    add_card(s, 0.85, 1.85, 3.72, 3.35, "STEP 1 · TWO HISTORIES",
             "Identical UNLOCKED State",
             "We run two live SSH2 scenarios back-to-back:\n• Agent unlocks cell, reply drops\n• Agent drops; competing app unlocks cell\n\nBoth agents read the exact same UNLOCKED state.",
             border_color=GOLD, body_size=13.5)
    add_card(s, 4.80, 1.85, 3.72, 3.35, "STEP 2 · LIVE SERVER CRASH",
             "Restart Mid-Commit",
             "We kill and restart the live O1 server mid-commit, then a competing app unlocks the cell.\n\nWatch Today's Agent take false credit while Session Replay catches the rollback & override.",
             border_color=RED, body_size=13.5)
    add_card(s, 8.75, 1.85, 3.72, 3.35, "STEP 3 · LIVE WIRE PROOF",
             "Real NETCONF Packets",
             "Every verdict is computed live from real SSH2 NETCONF replies:\n• <get-config> read-back\n• RFC 6470 session-ID log\n• Confirmed-commit probe",
             border_color=TEAL, body_size=13.5)
    add_banner(s, 0.85, 5.55, 11.62, 0.92,
               "Switching to Live Local Demo -> Watch Today's Read-Back Agent (Red: Wrong Credit) vs. Causal-Provenance Agent (Green: Exact Attribution)",
               fill_color=TEAL, text_color=WHITE, size=15.0)
    add_footer(s, "Main Deck · Slide 11 of 13 · 100% live local SSH2 NETCONF sessions (zero pre-recorded outputs)", dark=True)
    add_notes(s, """
[TIMING: 10:50 - 13:20 — SWITCH TO BROWSER AT http://127.0.0.1:8088]
Let's run this live over real SSH2 NETCONF right here on my laptop—zero Wi-Fi, nothing pre-recorded.
1. Click "1. Reply Lost (Agent Succeeded)": Tower 1 is UNLOCKED. Both agents say success—but read-back is only right by luck.
2. Click "2. Competing App Acted": Tower 2 is ALSO UNLOCKED! Point at the giant RED card on the left: Today's Read-Back Agent says "My Change Worked!" (WRONG CREDIT). Point at the giant GREEN card on the right: Session Replay catches that 'ops2' made the edit!
3. Click "3. Server Crash & Restart": Notice the live server PID changes in the top bar. Read-Back gets fooled again; Session Replay catches both the server rollback and 'ops2' override, with the live SSH2 wire evidence right below.
Switch back to Slide 12.
""")

    # ---------------- Slide 12: 3-Server Scorecard & AI Regret (13:20 - 14:40) ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "10 · Summary Scorecard & Downstream Sensitivity",
               "Wire Results: Only Session-ID Replay Achieved 7/7 Exact")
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
    add_card(s, 7.50, 4.62, 5.08, 2.05, "MONTE CARLO SENSITIVITY (SYNTHETIC)",
             "1,000 Episodes × 20 Seeds",
             "• Pure learning regret at p=10%: 85.4 ± 97.7 (S1 read-back) vs. 7.2 ± 1.1 (Session Replay).\n• Wide cross-seed variance; synthetic bound, not live RF.",
             border_color=TEAL, body_size=12.4, compact_head=True)
    add_footer(s, "Main Deck · Slide 12 of 13 · Read-back is indeterminate (I) in 5/7 cases; defaulting state-matches -> credit yields 4 wrong (escalating all 5 defeats Level 4 autonomy)")
    add_notes(s, """
[TIMING: 13:20 - 14:20]
Here is the wire summary across all 3 servers:
Plain read-back yields 4 wrong credits out of 7 on every server. Username replay fails T5 (shared login). Persist-id probing fails T3c on netopeer2 and 4 cases on Clixon. Only Session-ID replay achieved 7/7 exact on both netopeer2 and the Rust reference.
On the right, our synthetic 20-seed bandit simulation shows read-back's false credits raise mean pure learning regret from 7.2 ± 1.1 to 85.4 ± 97.7 at p=10%—note the wide cross-seed variance; this is a synthetic sensitivity bound, not live RF data.
""")

    # ---------------- Slide 13: Closing Ask & Candidate IEEE Recommended Practice ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 0.68, 11.4, 0.35,
             "11 · PROPOSED IEEE RRSA ACTION · O-RAN WG10/WG11 · 3GPP SA5 · IETF NETCONF",
             size=12.5, color=GOLD, bold=True)
    add_text(s, 0.85, 1.12, 11.8, 1.08,
             "Candidate IEEE Recommended Practice: Testing Change\nAttribution by Autonomous Agents After Drops & Restarts",
             size=23.5, color=WHITE, bold=True)
    asks = [
        ("1", "Scope & Zero New Protocols (Complements Evaluation PAR)",
         "Reference fault scenarios (7 cases), 5-outcome scoring rule (including UNKNOWN), and O1 reporting format. Profile inputs route to O-RAN WG10/WG11 by liaison; zero new wire protocols."),
        ("2", "Ask IETF NETCONF on Idle-Phase persist-id (RFC 6241 §8.4.5.1)",
         "Clarify whether an unissued persist-id sent when no confirmed commit is active must be rejected or treated as a plain commit."),
        ("3", "Timeline & Partners Needed (Dec 2026 -> Q2 2027)",
         "Dec 2026 RRSA discussion · Q1 2027 pre-PAR gap analysis · Q2 2027 first multi-vendor runs. Seeking operators (failure cases), O1 vendors (runs), and testbeds (hosting)."),
    ]
    for idx, (num, hd, desc) in enumerate(asks):
        yy = 2.68 + idx * 1.24
        add_text(s, 0.85, yy, 0.55, 0.55, num, size=25, color=GOLD, bold=True)
        add_text(s, 1.45, yy, 11.0, 0.38, hd, size=16.8, color=WHITE, bold=True)
        add_text(s, 1.45, yy + 0.38, 11.0, 0.68, desc, size=13.5, color=LIGHT_TEXT)
    add_text(s, 0.85, 6.72, 11.8, 0.4,
             "Open-Source Code:  github.com/mgunjan/ { o1-evidence-demo · o1-netconfd-rs · autonomous-ran-assurance · continuum-6g }",
             size=11.5, color=GOLD, bold=True)
    add_notes(s, """
[TIMING: 14:20 - 15:30 — STOP HERE FOR Q&A (APPENDIX SLIDES 14-20 FOLLOW)]
I'm proposing a candidate IEEE Recommended Practice for testing change attribution by autonomous management agents after lost replies and restarts:
1. Scope: our 7 reference scenarios, the scoring rule including UNKNOWN, and a reporting format for O1 implementations—zero new wire protocols. Profile requirements go to O-RAN WG10/WG11 by liaison. This does not compete with Gattupalli's evaluation PAR and can share its evaluation methods.
2. We ask IETF NETCONF whether idle-phase persist-id handling in RFC 6241 §8.4.5.1 needs clarifying.
3. Timeline: discuss here in Dec 2026, pre-PAR gap analysis in Q1 2027, first multi-vendor runs in Q2 2027. We need operators for failure cases, O1 vendors to run the tests, and testbeds to host them.

[Q&A CHEAT SHEET]
- "Why not just make RFC 6470 mandatory?" -> That's half the ask: replay must be keyed by session-id (not username), and persist-id must be cleared across restarts.
- "Isn't this O-RAN WG10's job, not IEEE's?" -> The O1 profile is WG10's; a vendor-neutral test method and scoring rule across SDOs fits an IEEE Recommended Practice.
- "What about commercial O1 stacks?" -> We haven't tested any—that's exactly why we're inviting O1 vendors to run the suite.
- "How is this different from Chinta's guardrails?" -> Guardrails decide whether to act or roll back; causal provenance tells the agent whether the observed change was its own—both are needed.
- "Your Rust server got 7/7—isn't that self-serving?" -> It's author-built and explicitly excluded from the decision rule; it only demonstrates the profile can be built cleanly.
- "Why not NETCONF <lock> or txid (If-Match)?" -> <lock> releases on disconnect/restart; If-Match prevents silent pre-commit overwrites (and we now ship it + WG2 priority leases in o1-netconfd-rs, see Slide 20), but it doesn't tell a reconnecting client if an in-flight edit landed.
- "What about dApps / E3 / AI-native 6G agents?" -> See Slide 20: faster sub-10ms E3 dApps make O1 evidence even more urgent—we now ship a libe3-compatible O1+E3 bridge, MAVERIC RF twin, and continuum-6g spec-to-evidence orchestrator.
- "What about O1 V12+ or TS 28.532 Rel-19?" -> Audited O1 V11.0.0 & TS 28.532 V18.5.0; if a newer release tightens replay, running this suite on two commercial stacks confirms it and yields reuse guidance.
""")

    # =========================================================================
    # APPENDIX / BACKUP SLIDES: SLIDES 14 - 20 (ALL DETAILED TABLES PRESERVED)
    # =========================================================================

    # ---------------- Slide 14: Appendix Divider ----------------
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    add_text(s, 0.85, 2.15, 11.6, 0.45,
             "APPENDIX · DETAILED REFERENCE TABLES & EXTENSIONS FOR Q&A",
             size=14, color=GOLD, bold=True)
    add_text(s, 0.85, 2.75, 11.6, 1.5,
             "Backup Slides: Full Clause Audits, Per-Scenario D/P/I/X Matrices & 6G Extensions",
             size=31, color=WHITE, bold=True)
    add_text(s, 0.85, 4.50, 11.4, 1.6,
             "A1 (Slide 15): Full 6-Row Clause-by-Clause Specification Audit\n"
             "A2 (Slide 16): Author's Self-Imposed Evaluation Rubric (D/P/I/X/U & Claim Rules)\n"
             "A3 (Slide 17): Full netopeer2 Per-Scenario Matrix & 10-Run Latency\n"
             "A4–A5 (Slides 18–19): Complete Table VI 3-Server Synthesis & Assurance Hygiene\n"
             "A6 (Slide 20): Extending O1 Evidence to E3 dApps, RF Twins & AI-Native 6G",
             size=14.5, color=LIGHT_TEXT)
    add_notes(s, """
[APPENDIX DIVIDER — DO NOT PRESENT UNLESS ASKED IN Q&A]
Use Slides 15–20 during Q&A whenever a chair or delegate asks for exact clause numbers, the paper's scoring rubric, per-scenario D/P/I/X matrices, or our latest E3 dApp / RF twin / 6G extensions.
""")

    # ---------------- Slide 15 (Appendix A1): Full 6-Row Specification Audit ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A1 · Complete Clause Audit",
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
    add_footer(s, "Appendix A1 (Slide 15) · Verified against ETSI TS 104 043 V11.0.0, 3GPP TS 28.532 V18.5.0, RFC 6241, RFC 6470, RFC 8342")
    add_notes(s, """
[APPENDIX A1 — Q&A BACKUP FOR CLAUSE-BY-CLAUSE STANDARDS AUDIT]
Use this slide if a 3GPP SA5, O-RAN WG10, or IETF delegate asks about RFC 8342 NMDA origin, RFC 6241 Erratum 5790, or ETSI GR ZSM 020 workload identities.
""")

    # ---------------- Slide 16 (Appendix A2): Author's Evaluation Rubric in Paper ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A2 · Author's Evaluation Rubric (Defined in Our Paper)",
               "Five-Outcome Grading (D / P / I / X / U) & Self-Imposed Claim Rules")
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
    add_footer(s, "Appendix A2 (Slide 16) · Author's self-imposed anti-overclaiming rubric in paper Section IV (not an external SDO rule)")
    add_notes(s, """
[APPENDIX A2 — Q&A BACKUP FOR SCORING FORMALISM & ANTI-CHERRY-PICKING RUBRIC]
Explain our self-imposed 5-outcome grading scale (D, P, I, X, U) and why M5a (persist-id probe alone without read-back) is graded P (partial ownership) rather than D when rejected.
""")

    # ---------------- Slide 17 (Appendix A3): Full netopeer2 Matrix ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A3 · Full netopeer2 Matrix (f196f34)",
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
    add_footer(s, "Key: M1 read-back · M4a/b replay by username / session-id · M5a/b token probe alone / + read-back · D exact · P partial · I indeterminate · X wrong")
    add_notes(s, """
[APPENDIX A3 — Q&A BACKUP FOR EXACT NETOPEER2 SCORES & LATENCY]
Full cell-by-cell breakdown on netopeer2/sysrepo. Highlight M4b = 7/7 D, M5a = 2 X (T3a, T3c), M5b = 1 X (T3c), and the 317 ms vs 104 ms loopback replay overhead across 10 repeat runs.
""")

    # ---------------- Slide 18 (Appendix A4): Full 3-Server D/P/I/X Synthesis Table ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A4 · Complete Three-Server Synthesis",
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
    add_footer(s, "Key: M-rows as in Slide 17 · S1 read-back agent · S3 token probe + read-back · S4 requires S2 (replay) and S3 to agree, else escalates to a human · esc. = escalation")
    add_notes(s, """
[APPENDIX A4 — Q&A BACKUP FOR TABLE VI IN THE PAPER]
This is the exact Table VI from the IEEE paper, including S4 (dual-agreement strategy requiring both replay S2 and persist-id S3 to agree, escalating otherwise: 1 escalation on netopeer2, 5 escalations on Clixon, 0 escalations on o1-netconfd-rs).
""")

    # ---------------- Slide 19 (Appendix A5): 4-Repo Assurance Program & Hygiene ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A5 · Cross-Layer Program & Test Hygiene",
               "AuthZ + Q1 + Q2 + Q3 Architecture & Threat-Model Boundaries")
    add_card(s, 0.75, 1.88, 5.75, 4.72, "OPEN-SOURCE ASSURANCE PROGRAM",
             "End-to-End Autonomous Assurance",
             "• AuthZ (Scoped Authority): Target-version vs. service-epoch separation + --strict-persist-owner mitigating T6 token hijack.\n\n"
             "• Q1/Q2 (O1 Provenance & Prevention): o1-evidence-demo + o1-netconfd-rs (41/41 tests; if-match CAS & WG2 priority leases).\n\n"
             "• Q3 (RF Twin & SLA Gate): autonomous-ran-assurance — 5G Core/O1 SLA gate + MAVERIC RF digital twin + libe3 O1/E3 bridge.",
             border_color=TEAL, body_size=12.8)
    add_card(s, 6.83, 1.88, 5.75, 4.72, "SYSTEMS & PROTOCOL AUDIT HYGIENE",
             "Closing Emulation Residuals",
             "• Wire Transport Drops: Python harness complemented by L4 TCP SSH byte-stream FaultProxy (src/fault_proxy.rs) dropping packets mid-RPC.\n\n"
             "• Namespace Isolation: All non-standard capabilities & schemas isolated in urn:mgunjan:* (zero unapproved 3GPP/O-RAN/IETF URNs).\n\n"
             "• Persistence Scope: Tested across SIGKILL process restarts and injected snapshot/redb write failures (host power-loss out of scope).",
             border_color=AMBER, body_size=12.8)
    add_footer(s, "Appendix A5 (Slide 19) · All repositories run automated CI checks on GitHub Actions")
    add_notes(s, """
[APPENDIX A5 — Q&A BACKUP FOR SECURITY, CQR Q3 TIE-IN & SYSTEMS HYGIENE]
Use this slide if asked about Nokia Bell Labs EvidenceNet, IEEE CQR Q3 cross-layer assurance, L4 TCP fault injection vs client-side drop emulation, or T6 cross-principal persist-id hijacking.
""")

    # ---------------- Slide 20 (Appendix A6): E3 dApps, RF Twins & AI-Native 6G ----------------
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix A6 · Ongoing Extensions (Q&A Backup)",
               "Extending O1 Evidence: E3 dApps, RF Twins & 6G Agents")
    add_card(s, 0.75, 1.88, 3.72, 4.15, "PRE-COMMIT PREVENTION",
             "o1-netconfd-rs (Rust)",
             "• Conditional if-match=\"<tx-id>\" CAS rejects stale writers pre-commit (txid-mismatch).\n\n"
             "• O-RAN WG2 priority leases (<acquire-lease>) block lower-priority overrides (lease-priority-conflict).\n\n"
             "• Monotonic widening-only PRB blanking mask protection for local dApp safety.",
             border_color=NAVY, body_size=12.2)
    add_card(s, 4.80, 1.88, 3.72, 4.15, "O1 + E3 + RF DIGITAL TWIN",
             "autonomous-ran-assurance",
             "• Zero-Docker LF Connectivity MAVERIC RF twin wired over AF_UNIX to live SSH2 o1-netconfd-rs (Q3 + if-match rollback).\n\n"
             "• libe3-compatible E3AP JSON-over-POSIX bridge testing O1 rApp vs. sub-10ms E3 dApp backhaul-stall H2, priority leases & PRB union.",
             border_color=TEAL, body_size=12.2)
    add_card(s, 8.85, 1.88, 3.72, 4.15, "SPEC-TO-EVIDENCE 6G",
             "continuum-6g (52/52 CI)",
             "• Open, laptop-runnable 6-stage Spec -> Code -> Twin -> Evidence -> KB loop with SHA-256 provenance.\n\n"
             "• Non-bypassable PolicyGateEngine + offline SQLite FTS5/vector 3GPP/O-RAN KB + JSON-RPC MCP server.\n\n"
             "• TS 38.331 CHO 3–200 km/h anti-ping-pong sweep + HIL/OTA calibration.",
             border_color=AMBER, body_size=12.2)
    add_banner(s, 0.75, 6.20, 11.82, 0.58,
               "Takeaway: Faster E3 dApps & AI-native 6G agents make southbound O1/E3 provenance & policy gates more essential.",
               fill_color=NAVY, text_color=WHITE, size=13.0)
    add_footer(s, "Appendix A6 (Slide 20) · Open-source extensions under github.com/mgunjan (o1-netconfd-rs · autonomous-ran-assurance · continuum-6g)")
    add_notes(s, """
[APPENDIX A6 — Q&A BACKUP FOR dApps / E3 / RF DIGITAL TWINS / AI-NATIVE 6G AGENTS]
Use this slide if asked about Northeastern/WiNES dApps & E3AP, LF Connectivity MAVERIC RF digital twins, or Genesis/Colosseum-style AI agent frameworks.
Key point: Agent frameworks orchestrate build/test workflows, but runtime safety requires enforceable provenance (tx-id, if-match, priority leases, widening-only masks) at the southbound boundary itself.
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
