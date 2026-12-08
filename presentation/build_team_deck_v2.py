"""
Team presentation v2 — infographic style (gradient pills, ring hub, process circles, hexagons,
tall cards, pros/cons rows) on dark backgrounds, with a transition matched to each slide's layout.

Builds  handwriting_biometric/Team_Presentation_Handwriting_Biometrics_v2.pptx
Speeches (speaker notes) are taken from build_team_deck.py and lightly adapted to the new visuals.

Run:  python presentation\\build_team_deck_v2.py
"""
import math
import re
from pathlib import Path
from lxml import etree
from PIL import Image, ImageDraw, ImageFilter
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FIG = HERE / "figures"
OUT = PROJ / "Team_Presentation_Handwriting_Biometrics_v2.pptx"

def C(h): return RGBColor.from_string(h)
# gradient pairs (light, dark) — the reference palette, tuned for a dark background
BLUE, SKY, AMBER = ("6A86FF", "3552D8"), ("3FCBFA", "0B92D6"), ("FFC94F", "E8940A")
ORANGE, PINK, PURPLE = ("FF9466", "E8521F"), ("FF5BA3", "CF1366"), ("C597EC", "8A48C2")
GRAY = ("4A5470", "1E2438")
TEXT, MUTED, PANEL, PANEL2, EDGE, LINE, WHITE = "EEF2FA", "9AA6BF", "121A2D", "18213A", "2C3756", "7D8BAA", "FFFFFF"
FONT, SEMI, MONO = "Segoe UI", "Segoe UI Semibold", "Consolas"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
I = Inches

# ───────────────────────── helpers ─────────────────────────
def make_bg(path):
    W, H = 1920, 1080
    img = Image.new("RGB", (W, H), (9, 13, 26))
    px = img.load()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            t = (x / W) * 0.5 + (y / H) * 0.5
            c = (int(9 + 6 * t), int(13 + 8 * t), int(26 + 16 * t))
            px[x, y] = c
            if x + 1 < W: px[x + 1, y] = c
            if y + 1 < H: px[x, y + 1] = c; px[x + 1 if x + 1 < W else x, y + 1] = c
    glow = Image.new("RGB", (W, H), (0, 0, 0)); g = ImageDraw.Draw(glow)
    g.ellipse([1500, -400, 2400, 500], fill=(30, 60, 140))
    g.ellipse([-500, 700, 500, 1500], fill=(90, 40, 130))
    glow = glow.filter(ImageFilter.GaussianBlur(200))
    img = Image.blend(img, Image.composite(glow, img, Image.new("L", (W, H), 255)), 0.35)
    img.save(path, quality=92)

def fill_of(s, fill, alpha=None, angle=0):
    if fill is None:
        s.fill.background()
    elif isinstance(fill, tuple):
        s.fill.gradient(); s.fill.gradient_angle = angle
        st = s.fill.gradient_stops
        st[0].color.rgb = C(fill[0]); st[0].position = 0.0
        st[1].color.rgb = C(fill[1]); st[1].position = 1.0
    else:
        s.fill.solid(); s.fill.fore_color.rgb = C(fill)
        if alpha is not None:
            clr = s.fill._xPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
            etree.SubElement(clr, qn("a:alpha"), val=str(int(alpha * 100000)))

def shp(slide, kind, x, y, w, h, fill=None, line=None, lw=1.0, alpha=None, angle=0, adj=None, dash=False, rot=0):
    s = slide.shapes.add_shape(kind, I(x), I(y), I(w), I(h))
    fill_of(s, fill, alpha, angle)
    if line is None: s.line.fill.background()
    else:
        s.line.color.rgb = C(line); s.line.width = Pt(lw)
        if dash: s.line.dash_style = MSO_LINE.DASH
    if adj:
        for i, v in enumerate(adj):
            if v is not None: s.adjustments[i] = v
    if rot: s.rotation = rot
    s.shadow.inherit = False
    return s

def rrect(slide, x, y, w, h, fill=None, line=None, r=0.1, **k):
    return shp(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, adj=[r], **k)

def text(slide, x, y, w, h, runs, size=14, color=TEXT, bold=False, font=FONT, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=None, after=0):
    tb = slide.shapes.add_textbox(I(x), I(y), I(w), I(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing: p.line_spacing = spacing
        p.space_after = Pt(after)
        for (t, o) in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run(); r.text = t
            f = r.font; f.size = Pt(o.get("size", size)); f.bold = o.get("bold", bold)
            f.name = o.get("font", font); f.color.rgb = C(o.get("color", color))
    return tb

def line(slide, x1, y1, x2, y2, color=LINE, lw=1.25, dash=False, arrow=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
    c.line.color.rgb = C(color); c.line.width = Pt(lw)
    if dash: c.line.dash_style = MSO_LINE.DASH
    if arrow:
        ln = c.line._get_or_add_ln()
        etree.SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")
    return c

def path(slide, pts, arrow=False, **k):
    for i in range(len(pts) - 1):
        line(slide, *pts[i], *pts[i + 1], arrow=arrow and i == len(pts) - 2, **k)

def dot(slide, x, y, d=0.13, color=TEXT):
    shp(slide, MSO_SHAPE.OVAL, x - d / 2, y - d / 2, d, d, color)

def num_circle(slide, cx, cy, d, label, col, size=16):
    shp(slide, MSO_SHAPE.OVAL, cx - d / 2, cy - d / 2, d, d, col[1], WHITE, lw=1.75)
    text(slide, cx - d / 2, cy - d / 2, d, d, label, size=size, bold=True, color=WHITE, font=SEMI,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

def pill(slide, x, y, w, h, col, num, title, lines=(), tsize=17, bsize=13, bullet=True):
    rrect(slide, x, y, w, h, col, r=0.5)
    d = min(h - 0.24, 0.95)
    num_circle(slide, x + 0.12 + d / 2, y + h / 2, d, num, col, size=16 if d > 0.6 else 13)
    paras = [[(title, {"bold": True, "size": tsize, "font": SEMI})]] if isinstance(title, str) else [title]
    paras += [([("•  ", {})] if bullet else []) + [(l, {})] for l in lines]
    text(slide, x + d + 0.42, y + 0.08, w - d - 0.7, h - 0.16, paras, size=bsize, color=WHITE,
         anchor=MSO_ANCHOR.MIDDLE, after=2)

def hub(slide, cx, cy, R, label, segs, lsize=18, outline=(-85, 85)):
    """Grey donut + coloured arc segments + thin outline arc with end dots (reference 'Elements' hub)."""
    Ro = R + 0.55
    a = shp(slide, MSO_SHAPE.ARC, cx - Ro, cy - Ro, 2 * Ro, 2 * Ro, None, LINE, lw=1.25)
    a.adjustments[0] = (outline[0] % 360) * 0.6; a.adjustments[1] = (outline[1] % 360) * 0.6
    for ang in outline:
        dot(slide, cx + Ro * math.cos(math.radians(ang)), cy + Ro * math.sin(math.radians(ang)), 0.14)
    Ra = R + 0.27
    for (s0, s1, col) in segs:
        b = shp(slide, MSO_SHAPE.BLOCK_ARC, cx - Ra, cy - Ra, 2 * Ra, 2 * Ra, col, angle=45)
        b.adjustments[0] = (s0 % 360) * 0.6; b.adjustments[1] = (s1 % 360) * 0.6; b.adjustments[2] = 0.05
    shp(slide, MSO_SHAPE.DONUT, cx - R, cy - R, 2 * R, 2 * R, GRAY, angle=45, adj=[0.13])
    ri = R * 0.74
    shp(slide, MSO_SHAPE.OVAL, cx - ri, cy - ri, 2 * ri, 2 * ri, PANEL, EDGE, lw=1.0)
    text(slide, cx - ri, cy - ri, 2 * ri, 2 * ri, label, size=lsize, bold=True, font=SEMI,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=1.0)
    return Ro

def header(slide, num, section, title, sub):
    text(slide, 0.6, 0.36, 9.5, 0.7, title, size=32, color=TEXT, font=FONT)
    text(slide, 0.62, 1.0, 9.5, 0.35, sub, size=14, color=MUTED)
    text(slide, 8.7, 0.48, 4.05, 0.3, f"{num:02d}  ·  {section.upper()}", size=12, color=SKY[0], font=MONO,
         bold=True, align=PP_ALIGN.RIGHT)
    text(slide, 12.05, 7.02, 0.7, 0.3, f"{num + 1}", size=11, color=MUTED, font=MONO, align=PP_ALIGN.RIGHT)

def bg(slide):
    slide.shapes.add_picture(str(FIG / "team_bg_dark_v2.jpg"), 0, 0, prs.slide_width, prs.slide_height)

def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s.strip()

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
P14_NS = "http://schemas.microsoft.com/office/powerpoint/2010/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"

def transition(slide, kind, attrs="", p14=False, dur=1000):
    """Slide transition. p14 kinds (honeycomb, conveyor, doors, vortex …) get a fade fallback for old viewers."""
    if p14:
        xml = (f'<mc:AlternateContent xmlns:mc="{MC_NS}"><mc:Choice xmlns:p14="{P14_NS}" Requires="p14">'
               f'<p:transition xmlns:p="{P_NS}" spd="slow" p14:dur="{dur}"><p14:{kind} {attrs}/></p:transition>'
               f'</mc:Choice><mc:Fallback><p:transition xmlns:p="{P_NS}" spd="slow"><p:fade/></p:transition>'
               f'</mc:Fallback></mc:AlternateContent>')
    else:
        xml = f'<p:transition xmlns:p="{P_NS}" spd="slow"><p:{kind} {attrs}/></p:transition>'
    slide._element.append(etree.fromstring(xml))

# ───────────────────────── speeches (from v1, adapted to the new visuals) ─────────────────────────
src = (HERE / "build_team_deck.py").read_text(encoding="utf-8")
SPEECH = {int(m.group(1)): m.group(2).strip() for m in re.finditer(r'SPEECH\[(\d+)\] = """(.*?)"""', src, re.S)}
def adapt(i, old, new):
    assert old in SPEECH[i], (i, old[:40]); SPEECH[i] = SPEECH[i].replace(old, new)
adapt(5, "On the right you see the difference this makes. The small image is the whole page squeezed to 224 pixels — you cannot read anything. The patches keep the handwriting at its real size, so the network sees the letter shapes and the stroke style.",
      "The five hexagons on the right are these steps in order. Because we never shrink the page, the patches keep the handwriting at its real size, so the network sees the letter shapes and the stroke style.")
adapt(7, "The chart shows a real test page, writer AB: after averaging, AB clearly wins.",
      "The diagram shows a real test page, writer AB: after averaging, AB clearly wins with 0.253, far ahead of the next writer AE at 0.085.")
adapt(10, "The references on the right are", "The references at the bottom are")

# ───────────────────────── slides ─────────────────────────
def build():
    make_bg(FIG / "team_bg_dark_v2.jpg")
    ring6 = [(-150, -93, BLUE), (-90, -33, SKY), (-30, 27, AMBER), (30, 87, ORANGE), (90, 147, PINK), (150, 207, PURPLE)]

    # 1 — title  (ring hub)                                         transition: fade
    s = prs.slides.add_slide(BLANK); bg(s)
    text(s, 0.6, 1.35, 7, 0.35, "WRITER IDENTIFICATION  ·  MACHINE LEARNING", size=14, color=SKY[0], font=MONO, bold=True)
    text(s, 0.6, 1.8, 7.2, 1.0, "Handwriting Biometrics", size=46, font=SEMI)
    text(s, 0.6, 2.8, 7.2, 0.7, "Who wrote this page?", size=30, color=AMBER[0], font=FONT)
    text(s, 0.6, 3.6, 6.6, 0.9, "Writer identification and verification from handwritten pages with CNN patch features and machine learning",
         size=16, color=MUTED)
    for i, (col, n, role) in enumerate([(BLUE, "Team member 1", "Introduction & idea"), (AMBER, "Team member 2", "Method"),
                                        (PINK, "Team member 3", "Results & conclusion")]):
        pill(s, 0.6, 4.7 + i * 0.75, 5.6, 0.62, col, f"0{i + 1}",
             [(n, {"bold": True, "font": SEMI, "size": 15}), (f"   ·   {role}", {"size": 14})])
    text(s, 0.6, 7.0, 8, 0.3, "[Course name]  ·  [Guide / faculty name]  ·  [Date]", size=12, color=MUTED, font=MONO)
    hub(s, 9.95, 3.85, 1.85, "Writer\nbiometrics", ring6, lsize=20, outline=(200, 160))
    notes(s, SPEECH[1]); transition(s, "fade")

    # 2 — introduction  (hub + 4 gradient pills, reference "Elements of ML")      transition: wheel
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 1, "Introduction", "Handwriting is a behavioural biometric", "What makes every writer's handwriting unique")
    cx, cy = 2.85, 4.175
    cols = [BLUE, SKY, AMBER, ORANGE]
    Ro = hub(s, cx, cy, 1.6, "Handwriting\nbiometrics", [(-75 + i * 38, -75 + i * 38 + 35, cols[i]) for i in range(4)])
    items = [("A behavioural biometric", ["Recognises who you are from what you do", "Shaped by years of habit — hard to imitate"]),
             ("Personal style", ["Slant, size and shape of the letters", "Spacing between letters, words and lines"]),
             ("Stroke", ["Pen pressure, speed and thickness", "Fairly stable over time"]),
             ("Where it is used", ["Forensics · bank cheques and forms", "Exam scripts · historical manuscripts"])]
    for i, (t, ls) in enumerate(items):
        y = 1.65 + i * 1.3; yc = y + 0.575
        dy = yc - cy; x0 = cx + math.sqrt(Ro * Ro - dy * dy)
        line(s, x0, yc, 5.9, yc); dot(s, x0, yc, 0.1, LINE)
        pill(s, 5.9, y, 6.85, 1.15, cols[i], f"0{i + 1}", t, ls)
    notes(s, SPEECH[2]); transition(s, "wheel", 'spokes="1"')

    # 3 — idea  (reference "How does it work": inputs → circles → output, loop)   transition: push
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 2, "Idea of the project", "Let small squares of handwriting vote", "Two questions, one patch-based pipeline")
    for (y, col, t, d) in [(1.6, BLUE, "Identify", "Which of the 40 known writers wrote this page?"),
                           (3.95, SKY, "Verify", "Were these two pages written by the same person?")]:
        rrect(s, 0.6, y, 2.5, 2.15, None, LINE, r=0.08, lw=1.25)
        rrect(s, 0.7, y + 0.1, 2.3, 1.95, col, r=0.06, angle=45)
        text(s, 0.85, y + 0.35, 2.0, 0.5, t, size=22, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER)
        text(s, 0.85, y + 0.95, 2.0, 0.9, d, size=13, color=WHITE, align=PP_ALIGN.CENTER)
    path(s, [(3.1, 2.675), (3.4, 2.675), (3.4, 5.025), (3.1, 5.025)])
    line(s, 3.4, 3.85, 3.8, 3.85, arrow=True)
    circ = [(4.75, AMBER, "Patches", "224 × 224 squares at full resolution"),
            (6.95, ORANGE, "CNN\nfeatures", "pre-trained, frozen (AlexNet FC7)"),
            (9.15, PINK, "Classifier", "40 writer probabilities per patch")]
    for i, (x, col, t, d) in enumerate(circ):
        shp(s, MSO_SHAPE.OVAL, x - 0.925, 3.85 - 0.925, 1.85, 1.85, None, LINE, lw=1.25)
        shp(s, MSO_SHAPE.OVAL, x - 0.75, 3.85 - 0.75, 1.5, 1.5, col, angle=45)
        text(s, x - 0.75, 3.1, 1.5, 1.5, t, size=15, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)
        line(s, x, 4.775, x, 5.0, dash=True)
        rrect(s, x - 1.0, 5.0, 2.0, 0.95, col[0], col[0], r=0.08, alpha=0.16)
        text(s, x - 0.9, 5.0, 1.8, 0.95, d, size=12, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        if i < 2: line(s, x + 0.925, 3.85, circ[i + 1][0] - 0.925, 3.85, dash=True, arrow=True)
    line(s, 10.075, 3.85, 10.45, 3.85, arrow=True)
    rrect(s, 10.45, 2.85, 2.3, 2.0, PURPLE, r=0.08, angle=45)
    text(s, 10.55, 3.05, 2.1, 0.5, "Page vote", size=20, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER)
    text(s, 10.6, 3.65, 2.0, 0.9, "≈20 patches decide together", size=13, color=WHITE, align=PP_ALIGN.CENTER)
    rrect(s, 10.6, 5.0, 2.0, 0.95, PURPLE[0], PURPLE[0], r=0.08, alpha=0.16)
    text(s, 10.7, 5.0, 1.8, 0.95, "one writer for the whole page", size=12, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    path(s, [(9.15, 2.925), (9.15, 2.2), (4.75, 2.2), (4.75, 2.925)], arrow=True)
    text(s, 4.95, 1.82, 4.0, 0.3, "repeated for each of the ≈20 patches", size=12, color=MUTED, align=PP_ALIGN.CENTER)
    rrect(s, 0.6, 6.2, 12.15, 0.78, PANEL, EDGE, r=0.2)
    text(s, 0.85, 6.2, 11.7, 0.78, [[("Why not the whole page?  ", {"bold": True, "color": ORANGE[0]}),
         ("Squeezed to 224 × 224, every pen stroke becomes ≈1 px thin and the style disappears. "
          "Full-resolution patches keep the strokes and give ≈20× more training samples.", {})]], size=13.5, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, SPEECH[3]); transition(s, "push", 'dir="u"')

    # 4 — dataset & objectives  (reference "life cycle": columns + numbered timeline)   transition: wipe →
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 3, "Dataset & objectives", "40 writers, 5 pages each", "A small dataset — and what we set out to do with it")
    for i, (v, l, col) in enumerate([("40", "writers (A … AN)", BLUE), ("5", "pages per writer", SKY),
                                     ("200", "pages in total", AMBER), ("1.2 × 1.6 k", "px per page", PINK)]):
        x = 0.6 + i * 3.08
        rrect(s, x, 1.55, 2.95, 0.75, PANEL, EDGE, r=0.2)
        text(s, x + 0.25, 1.55, 2.6, 0.75, [[(v, {"bold": True, "size": 22, "color": col[0], "font": SEMI}), (f"   {l}", {"color": MUTED})]],
             size=13, anchor=MSO_ANCHOR.MIDDLE)
    cols = [BLUE, SKY, AMBER, ORANGE, PINK]
    objs = [("Full pipeline", ["Raw page → patches → features → writer", "One tool from photo to answer"]),
            ("Fair comparison", ["5 CNNs", "17 classifiers", "4 tuning methods"]),
            ("Honest testing", ["Split by page — no leakage", "Check over- and under-fitting"]),
            ("Verification", ["Same writer or not?", "Works for writers never seen"]),
            ("Live demo", ["Interactive web app", "Shows every step of the real model"])]
    w, gap = 2.31, 0.15
    line(s, 0.6, 6.6, 12.75, 6.6); dot(s, 0.6, 6.6); dot(s, 12.75, 6.6)
    for i, (t, ls) in enumerate(objs):
        x = 0.6 + i * (w + gap); xc = x + w / 2
        shp(s, MSO_SHAPE.RECTANGLE, x, 2.55, w, 3.3, cols[i], angle=90)
        shp(s, MSO_SHAPE.RECTANGLE, x + 0.1, 2.65, w - 0.2, 0.75, WHITE, WHITE, lw=0.75, alpha=0.18)
        text(s, x + 0.1, 2.65, w - 0.2, 0.75, t, size=16, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 0.2, 3.6, w - 0.35, 2.15, [[("•  ", {}), (l, {})] for l in ls], size=13.5, color=WHITE, after=6)
        line(s, xc, 5.85, xc, 6.27, color=TEXT, arrow=True)
        shp(s, MSO_SHAPE.OVAL, xc - 0.33, 6.27, 0.66, 0.66, cols[i], WHITE, lw=1.5, angle=45)
        text(s, xc - 0.33, 6.27, 0.66, 0.66, f"0{i + 1}", size=14, bold=True, font=SEMI, color=WHITE,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, SPEECH[4]); transition(s, "wipe", 'dir="r"')

    # 5 — page to patches  (reference hexagon zig-zag)               transition: honeycomb
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 4, "Method · step 1", "From one page to 20 patches", "Cut, clean and keep only the squares with handwriting")
    p = s.shapes.add_picture(str(FIG / "team_page_grid.png"), I(0.6), I(1.6), height=I(5.35))
    p.line.color.rgb = C(SKY[0]); p.line.width = Pt(1.5)
    shp(s, MSO_SHAPE.RECTANGLE, 4.55, 3.6, 8.2, 1.1, PANEL2)
    cols = [BLUE, SKY, AMBER, ORANGE, PINK]
    steps = ["224 × 224 grid at full size", "3% page border skipped", "Printed ruled lines removed",
             "Keep the 20 most-inked squares", "3,974 patches ≈99 per writer"]
    for i, t in enumerate(steps):
        xc = 5.25 + i * 1.68; up = i % 2 == 0; yc = 3.55 if up else 4.75
        shp(s, MSO_SHAPE.HEXAGON, xc - 0.72, yc - 0.63, 1.44, 1.26, None, LINE, lw=1.25, adj=[0.25])
        shp(s, MSO_SHAPE.HEXAGON, xc - 0.56, yc - 0.49, 1.12, 0.98, cols[i], angle=90, adj=[0.25])
        text(s, xc - 0.56, yc - 0.49, 1.12, 0.98, f"0{i + 1}", size=18, bold=True, font=SEMI, color=WHITE,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        ly = 1.75 if up else 5.55
        rrect(s, xc - 0.85, ly, 1.7, 0.95, cols[i][0], cols[i][0], r=0.06, alpha=0.16)
        text(s, xc - 0.78, ly, 1.56, 0.95, t, size=12.5, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 4.55, 6.68, 8.2, 0.35, "Left: a real page — green squares are kept, red squares are almost blank.", size=13, color=MUTED)
    notes(s, SPEECH[5]); transition(s, "honeycomb", p14=True, dur=2000)

    # 6 — features & classifiers  (reference tall cards → triangle)   transition: conveyor
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 5, "Method · step 2", "Patch features and 17 classifiers", "From pixels to 40 writer probabilities")
    cards = [(BLUE, "Pre-trained CNN", "4,096", "AlexNet FC7 features per patch",
              "Also compared:\nVGG16 · 4,096\nMobileNetV2 · 1,280\nResNet50 · 2,048\nEfficientNet-B0 · 1,280\n\nImageNet weights, frozen", 12.5),
             (SKY, "Scale + PCA", "32–128", "PCA components",
              "StandardScaler: zero mean, unit variance\n\nPCA keeps the strongest directions and drops noise", 12.5),
             (AMBER, "Classifiers", "17", "models compared",
              "Logistic Regression, LDA, KNN, SVM, Naive Bayes, Decision Tree, Random Forest, Extra Trees, XGBoost, CatBoost, "
              "LightGBM, AdaBoost, Gradient Boosting, MLP, Perceptron, Voting, Stacking", 11.5),
             (ORANGE, "Tuning & testing", "4", "tuning methods",
              "Default · Grid · Random · Bayesian (Optuna)\n\nSplit by page: 160 train / 40 test pages\n\nStratified Group 5-fold CV", 12.5)]
    for i, (col, t, big, lab, body, bs) in enumerate(cards):
        x = 0.6 + i * 2.7
        rrect(s, x - 0.08, 1.55, 2.36, 5.25, None, LINE, r=0.05, lw=1.25)
        rrect(s, x, 1.63, 2.2, 5.09, col, r=0.04, angle=90)
        text(s, x + 0.15, 1.8, 1.9, 0.4, t, size=16, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER)
        text(s, x + 0.1, 2.3, 2.0, 0.7, big, size=34, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER)
        text(s, x + 0.15, 3.0, 1.9, 0.5, lab, size=12, color=WHITE, align=PP_ALIGN.CENTER)
        line(s, x + 0.5, 3.6, x + 1.7, 3.6, color=WHITE, lw=0.75)
        text(s, x + 0.18, 3.8, 1.84, 2.8, body.split("\n"), size=bs, color=WHITE, align=PP_ALIGN.CENTER)
        line(s, x + 2.28, 4.175, x + 2.62, 4.175, color=TEXT, arrow=True)
    shp(s, MSO_SHAPE.ISOSCELES_TRIANGLE, 12.025 - 2.625, 4.175 - 0.725, 5.25, 1.45, PURPLE, angle=0, rot=90)
    text(s, 11.32, 3.45, 0.95, 1.45, "40 writer proba-bilities", size=12.5, bold=True, font=SEMI, color=WHITE,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, SPEECH[6]); transition(s, "conveyor", 'dir="l"', p14=True, dur=1600)

    # 7 — page decision  (reference input → algorithms → output)    transition: split
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 6, "Method · step 3", "Twenty patches decide together", "How the answers of all patches become one page decision")
    rrect(s, 4.85, 1.6, 3.65, 0.6, GRAY, r=0.5, angle=90)
    text(s, 4.85, 1.6, 3.65, 0.6, "Page decision", size=16, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    path(s, [(4.85, 1.9), (2.55, 1.9), (2.55, 2.55)]); path(s, [(8.5, 1.9), (10.8, 1.9), (10.8, 2.55)])
    for (x, col, t, d) in [(0.6, BLUE, "INPUT", "20 patches of one page\neach gives 40 writer probabilities"),
                           (8.85, SKY, "OUTPUT", "Writer AB  ✓\naverage 0.253 — next best AE 0.085")]:
        rrect(s, x, 2.55, 3.9, 1.9, None, LINE, r=0.08, lw=1.25)
        rrect(s, x + 0.1, 2.65, 3.7, 1.7, col, r=0.06, angle=0)
        text(s, x + 0.2, 2.8, 3.5, 0.45, t, size=18, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER)
        text(s, x + 0.2, 3.3, 3.5, 0.95, d.split("\n"), size=13.5, color=WHITE, align=PP_ALIGN.CENTER)
    rrect(s, 4.85, 2.55, 3.65, 1.9, None, LINE, r=0.08, lw=1.25)
    for j, (col, t) in enumerate([(AMBER, "Vote: top writer per patch"), (ORANGE, "Average the probabilities"),
                                  (PINK, "Correct patches agree"), (PURPLE, "Wrong ones scatter")]):
        x, y = 4.95 + (j % 2) * 1.75, 2.65 + (j // 2) * 0.875
        rrect(s, x, y, 1.7, 0.8, col, r=0.1, angle=45)
        text(s, x + 0.08, y, 1.54, 0.8, t, size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    line(s, 4.5, 3.5, 4.85, 3.5, arrow=True); line(s, 8.5, 3.5, 8.85, 3.5, arrow=True)
    text(s, 4.85, 4.52, 3.65, 0.3, "combine the patch answers", size=12, color=MUTED, align=PP_ALIGN.CENTER)
    for i, (col, v, l) in enumerate([(PURPLE, "62.8%", "one patch alone · 501 / 798 patches"),
                                     (BLUE, "92.5%", "majority voting · 37 / 40 pages"),
                                     (SKY, "95.0%", "probability averaging · 38 / 40 pages")]):
        pill(s, 0.6 + i * 4.125, 5.1, 3.9, 1.45, col, f"0{i + 1}", [(v, {"bold": True, "size": 30, "font": SEMI})], [l], bsize=13, bullet=False)
    notes(s, SPEECH[7]); transition(s, "split", 'orient="vert" dir="out"')

    # 8 — results  (reference numbered banners → connector lines → round panel)   transition: zoom
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 7, "Results", "AlexNet + Logistic Regression: 95% of pages", "Best classifier for each CNN on 40 unseen test pages")
    for i, (col, v, l) in enumerate([(BLUE, "92.0%", "Stratified Group 5-fold CV"), (SKY, "0.971", "ROC-AUC (patch level)"),
                                     (AMBER, "GOOD FIT", "train − test gap ≤ 10%"), (ORANGE, "94.8%", "best meta model (32 pages)")]):
        y = 1.75 + i * 1.25; yc = y + 0.5
        shp(s, MSO_SHAPE.RECTANGLE, 0.6, y, 3.6, 1.0, col, angle=0)
        text(s, 0.85, y, 3.0, 1.0, [[(v, {"bold": True, "size": 20, "font": SEMI})], [(l, {"size": 12.5})]], color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
        num_circle(s, 4.55, yc, 0.85, f"0{i + 1}", col)
        line(s, 4.975, yc, 5.6, yc); dot(s, 5.6, yc, 0.12)
    rrect(s, 5.6, 1.6, 7.15, 5.1, PANEL, EDGE, r=0.05)
    text(s, 5.85, 1.75, 6.7, 0.35, "Page accuracy on 40 unseen test pages (%)", size=14, bold=True, font=SEMI)
    cd = CategoryChartData(); cd.categories = ["AlexNet", "MobileNetV2", "EfficientNet-B0", "ResNet50", "VGG16"]
    cd.add_series("page", (95.0, 92.5, 87.5, 87.5, 87.5))
    ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, I(5.8), I(2.2), I(6.75), I(4.35), cd).chart
    ch.has_legend = False; ch.has_title = False
    ch.font.size = Pt(12); ch.font.name = FONT; ch.font.color.rgb = C(MUTED)
    pl = ch.plots[0]; pl.gap_width = 60; pl.has_data_labels = True
    dl = pl.data_labels; dl.font.size = Pt(13); dl.font.bold = True; dl.font.color.rgb = C(TEXT)
    dl.number_format = '0.0"%"'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
    for k, pt in enumerate(pl.series[0].points):
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = C([PINK, AMBER, SKY, BLUE, PURPLE][k][0])
    va = ch.value_axis; va.minimum_scale = 0; va.maximum_scale = 110; va.visible = False
    va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = C("1E2843")
    ca = ch.category_axis; ca.format.line.color.rgb = C(EDGE); ca.tick_labels.font.color.rgb = C(TEXT); ca.tick_labels.font.size = Pt(12.5)
    text(s, 0.6, 6.82, 5.0, 0.35, "Meta model gain is within noise on 32 pages, so we keep the simpler model.", size=12, color=MUTED)
    notes(s, SPEECH[8]); transition(s, "zoom")

    # 9 — verification & demo  (reference ML process circles)       transition: circle
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 8, "Verification & live demo", "Same writer or not — even for new people", "Compare two page fingerprints with cosine similarity")
    for y, t in [(1.75, "Page A"), (3.2, "Page B")]:
        rrect(s, 0.6, y, 1.45, 0.95, PANEL2, LINE, r=0.08)
        text(s, 0.6, y, 1.45, 0.95, t, size=14, bold=True, font=SEMI, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    circs = [(3.15, 2.55, BLUE, "Patch\nfinger-\nprints"), (5.05, 3.15, SKY, "Page\nfinger-\nprint"),
             (6.95, 2.55, AMBER, "Cosine\nsimilarity"), (8.85, 3.15, PINK, "≥ 0.477\n→ SAME")]
    line(s, 2.05, 2.225, 3.15 - 0.85, 2.45, arrow=True); line(s, 2.05, 3.675, 3.15 - 0.82, 2.85, arrow=True)
    for i, (x, y, col, t) in enumerate(circs):
        a = shp(s, MSO_SHAPE.ARC, x - 0.875, y - 0.875, 1.75, 1.75, None, LINE, lw=1.5)
        a.adjustments[0] = 270 * 0.6; a.adjustments[1] = 180 * 0.6
        dot(s, x - 0.875, y, 0.13)
        shp(s, MSO_SHAPE.OVAL, x - 0.725, y - 0.725, 1.45, 1.45, col, angle=45)
        text(s, x - 0.725, y - 0.725, 1.45, 1.45, t, size=12.5, bold=True, font=SEMI, color=WHITE, align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE, spacing=0.9)
        if i < 3:
            x2, y2 = circs[i + 1][0], circs[i + 1][1]
            dx, dy = x2 - x, y2 - y; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
            line(s, x + ux * 0.9, y + uy * 0.9, x2 - ux * 0.9, y2 - uy * 0.9, dash=True, arrow=True)
    line(s, 9.75, 3.15, 10.1, 3.0, dash=True, arrow=True)
    rrect(s, 10.1, 1.75, 2.65, 2.3, PURPLE, r=0.08, angle=45)
    text(s, 10.25, 1.9, 2.35, 0.45, "Live web demo", size=17, bold=True, font=SEMI, color=WHITE)
    text(s, 10.25, 2.4, 2.4, 1.6, [[("Identify: ", {"bold": True}), ("patches, AlexNet and the vote", {})],
                                   [("Compare: ", {"bold": True}), ("two pages → similarity", {})]], size=12.5, color=WHITE, after=6)
    line(s, 11.425, 4.05, 11.425, 4.75, dash=True, arrow=True)
    rrect(s, 10.1, 4.75, 2.65, 1.45, PANEL2, LINE, r=0.08)
    text(s, 10.2, 4.75, 2.45, 1.45, ["demo_app/server.py", "→ localhost:8765"], size=12, font=MONO, color=TEXT,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.6, 4.3, 9.0, 0.35, "Tested on 10 unseen writers · 1,225 page pairs", size=13, bold=True, font=SEMI, color=MUTED)
    for i, (v, l, col) in enumerate([("0.960", "ROC-AUC", BLUE), ("11.9%", "equal error rate", SKY),
                                     ("7.2%", "FAR · different writers accepted", AMBER), ("17.0%", "FRR · same writer rejected", PINK)]):
        x = 0.6 + i * 2.3
        rrect(s, x, 4.75, 2.1, 1.45, PANEL2, LINE, r=0.08)
        text(s, x + 0.2, 4.85, 1.8, 0.6, v, size=26, bold=True, font=SEMI, color=col[0])
        text(s, x + 0.2, 5.5, 1.8, 0.6, l, size=12, color=MUTED)
    text(s, 0.6, 6.45, 9.3, 0.35, "Trained on 30 writers; the other 10 writers were never seen in training.", size=13, color=MUTED)
    notes(s, SPEECH[9]); transition(s, "circle")

    # 10 — conclusion & references  (reference pros / cons rows)     transition: doors
    s = prs.slides.add_slide(BLANK); bg(s)
    header(s, 9, "Conclusion & references", "What we learned", "Strengths, limitations and the work we build on")
    sides = [(0.6, BLUE, "STRENGTHS", "✓", ["95% of unseen pages identified (38 / 40)", "92% in stratified group 5-fold CV",
                                            "Verification works for new writers (AUC 0.96)", "Honest split by page — no leakage"]),
             (6.8, ORANGE, "LIMITATIONS", "✕", ["Small test set (40 pages)", "Same pen, paper and camera per writer",
                                               "Closed set: only 40 known writers", "Best model picked from many"])]
    for (x0, col, head, ic, rows) in sides:
        right = head == "LIMITATIONS"
        rrect(s, x0, 1.78, 5.95, 0.26, col, r=0.5, angle=0)
        rrect(s, x0 + 5.95 / 2 - 1.0, 1.6, 2.0, 0.62, col, WHITE, r=0.5, lw=1.5, angle=0)
        text(s, x0 + 5.95 / 2 - 1.0, 1.6, 2.0, 0.62, head, size=13, bold=True, font=SEMI, color=WHITE,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        for i, r in enumerate(rows):
            y = 2.4 + i * 0.58
            shp(s, MSO_SHAPE.RECTANGLE, x0, y, 5.95, 0.5, (col[1], col[0]) if right else col, angle=0)
            cxx = x0 + 5.95 - 0.33 if right else x0 + 0.33
            shp(s, MSO_SHAPE.OVAL, cxx - 0.18, y + 0.07, 0.36, 0.36, None, WHITE, lw=1.5)
            text(s, cxx - 0.18, y + 0.07, 0.36, 0.36, ic, size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            if right: line(s, x0 + 5.3, y + 0.25, x0 + 4.75, y + 0.25, color=WHITE, lw=2, arrow=True)
            else: line(s, x0 + 0.65, y + 0.25, x0 + 1.2, y + 0.25, color=WHITE, lw=2, arrow=True)
            text(s, x0 + (0.3 if right else 1.4), y, 4.25, 0.5, r, size=14, color=WHITE,
                 align=PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.6, 4.78, 12.15, 0.35, [[("Future work:  ", {"bold": True, "color": AMBER[0]}),
         ("more writers, pens and papers · fine-tune the CNN on handwriting · test on public benchmarks", {})]], size=13.5)
    text(s, 0.6, 5.28, 4, 0.35, "References", size=15, bold=True, font=SEMI, color=SKY[0])
    refs = ["Krizhevsky et al. (2012). ImageNet classification with deep CNNs. NeurIPS.",
            "Simonyan & Zisserman (2015). Very deep convolutional networks. ICLR.",
            "He et al. (2016). Deep residual learning for image recognition. CVPR.",
            "Sandler et al. (2018). MobileNetV2: inverted residuals. CVPR.",
            "Tan & Le (2019). EfficientNet: rethinking model scaling. ICML.",
            "Bulacu & Schomaker (2007). Writer identification and verification. TPAMI.",
            "Pedregosa et al. (2011). Scikit-learn: machine learning in Python. JMLR.",
            "Akiba et al. (2019). Optuna: hyperparameter optimization framework. KDD."]
    for c in range(2):
        text(s, 0.6 + c * 6.2, 5.68, 5.95, 1.5,
             [[(f"[{k + 1}]  ", {"color": SKY[0], "bold": True, "font": MONO}), (refs[k], {})] for k in range(c * 4, c * 4 + 4)],
             size=11.5, color=TEXT, after=4)
    notes(s, SPEECH[10]); transition(s, "doors", 'dir="vert"', p14=True, dur=1400)

    # 11 — thank you  (ring hub)                                    transition: vortex
    s = prs.slides.add_slide(BLANK); bg(s)
    text(s, 0.6, 2.2, 7, 0.35, "WRITER IDENTIFICATION  ·  MACHINE LEARNING", size=14, color=SKY[0], font=MONO, bold=True)
    text(s, 0.6, 2.65, 7.5, 1.3, "Thank you", size=64, font=SEMI)
    text(s, 0.6, 4.05, 6.6, 0.9, "We are happy to take your questions — and to run the live demo on any page you choose.",
         size=18, color=MUTED)
    hub(s, 9.95, 3.75, 1.85, "Questions?", ring6, lsize=22, outline=(200, 160))
    notes(s, SPEECH[11]); transition(s, "vortex", 'dir="r"', p14=True, dur=2000)

    prs.save(OUT)
    out = ["# Team speeches — Handwriting Biometrics", "",
           "Same text as the speaker notes in `Team_Presentation_Handwriting_Biometrics_v2.pptx`.",
           "Each content slide is about 1.5–2 minutes (≈15–18 minutes in total plus questions). Replace the [brackets] with your names.", ""]
    titles = {1: "Title", 2: "Introduction", 3: "Idea of the project", 4: "Dataset & objectives", 5: "Method 1 — page to patches",
              6: "Method 2 — features & classifiers", 7: "Method 3 — page decision", 8: "Results", 9: "Verification & live demo",
              10: "Conclusion & references", 11: "Thank you / questions"}
    for spk, rng in [("Speaker 1", range(1, 5)), ("Speaker 2", range(5, 8)), ("Speaker 3", range(8, 11)), ("All", range(11, 12))]:
        out += ["---", "", f"## {spk}", ""]
        for i in rng: out += [f"### Slide {i}: {titles[i]}", "", SPEECH[i], ""]
    (HERE / "Team_Speeches.md").write_text("\n".join(out), encoding="utf-8")
    print("saved", OUT)

if __name__ == "__main__":
    build()
