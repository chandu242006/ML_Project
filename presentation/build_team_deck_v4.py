"""
Team presentation v4 — the "research journey" deck.

Structure follows Project_Palm_Research_Journey.pptx (journey at a glance, problem, research gap, dataset,
era dividers, one real sample start to finish, protocol, sweep, headline, learning curve, meta model,
verification, metrics, lessons, achievements, photograph -> prediction, conclusion, references),
filled with this project's own work and numbers.

Style, transitions and motion are the v3 ones (dark infographic look, Morph, 3D bevels, tilted ring hubs,
honeycomb / conveyor / prism / fly-through / vortex transitions, staggered entrance animations).

Builds  handwriting_biometric/Team_Presentation_Handwriting_Biometrics_v4.pptx  (self-contained script)
Run:    python presentation\\build_team_deck_v4.py
"""
import json
import openpyxl
from itertools import count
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
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.dml import MSO_FILL
from pptx.enum.chart import XL_LEGEND_POSITION, XL_MARKER_STYLE

# ───────────────────────── palette, page setup, drawing helpers ─────────────────────────
HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FIG = HERE / "figures"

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

# ───────────────────────── morph, 3D, entrance animations ─────────────────────────
EMU = 914400
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS, P14_NS, MC_NS = P_NS, P14_NS, MC_NS
P159_NS = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"

# ───────────── shape helpers ─────────────
def ast(s):
    try:
        return s.auto_shape_type if s.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE else None
    except Exception:
        return None

def ftype(s):
    try:
        return s.fill.type
    except Exception:
        return None

def has_line(s):
    ln = s._element.spPr.find(qn("a:ln")) if hasattr(s._element, "spPr") else None
    return ln is not None and ln.find(qn("a:noFill")) is None

def win(s): return s.width / EMU

def sel(slide, kind, fill=None, lo=0, hi=99, line=None):
    out = []
    for s in list(slide.shapes):
        if ast(s) != kind: continue
        if fill is not None and ftype(s) != fill: continue
        if not (lo < win(s) < hi): continue
        if line is not None and has_line(s) != line: continue
        out.append(s)
    return out

def name(shapes, names):
    for s, n in zip(shapes, names):
        if n: s.name = n

def name_header(slide):
    sh = list(slide.shapes)
    name(sh[1:5], ["!!title", "!!sub", "!!tag", "!!pnum"])

def name_hub(slide):
    sh = list(slide.shapes)
    i = next(k for k, s in enumerate(sh) if ast(s) == MSO_SHAPE.ARC)
    sh[i].name = "!!hub_arc"; sh[i + 1].name = "!!hub_dot0"; sh[i + 2].name = "!!hub_dot1"
    k, seg = i + 3, 0
    while ast(sh[k]) == MSO_SHAPE.BLOCK_ARC:
        sh[k].name = f"!!hub_seg{seg}"; k += 1; seg += 1
    sh[k].name = "!!hub_donut"; sh[k + 1].name = "!!hub_inner"; sh[k + 2].name = "!!hub_label"
    return [sh[j] for j in range(i, k + 3)]

def to_round_rect(s, adj=4000):
    geom = s._element.spPr.find(qn("a:prstGeom"))
    geom.set("prst", "roundRect")
    av = geom.find(qn("a:avLst"))
    for c in list(av): av.remove(c)
    etree.SubElement(av, qn("a:gd"), name="adj", fmla=f"val {adj}")

# ───────────── 3D ─────────────
def add3d(s, camera="orthographicFront", bevel=True, shadow=True):
    spPr = s._element.spPr
    for tag in ("a:scene3d", "a:sp3d"):
        e = spPr.find(qn(tag))
        if e is not None: spPr.remove(e)
    eff = spPr.find(qn("a:effectLst"))
    if eff is None:
        eff = etree.SubElement(spPr, qn("a:effectLst"))
    if shadow:
        for c in list(eff): eff.remove(c)
        eff.append(etree.fromstring(
            f'<a:outerShdw xmlns:a="{A_NS}" blurRad="190500" dist="76200" dir="5400000" algn="t" rotWithShape="0">'
            f'<a:srgbClr val="000000"><a:alpha val="55000"/></a:srgbClr></a:outerShdw>'))
    cam = (f'<a:camera prst="perspectiveFront" fov="2700000"><a:rot lat="19800000" lon="2400000" rev="0"/></a:camera>'
           if camera == "tilted" else f'<a:camera prst="{camera}"/>')
    scene = etree.fromstring(f'<a:scene3d xmlns:a="{A_NS}">{cam}<a:lightRig rig="threePt" dir="t"/></a:scene3d>')
    eff.addnext(scene)
    if bevel:
        bw = int(min(50800, s.width * 0.06, s.height * 0.12))
        scene.addnext(etree.fromstring(f'<a:sp3d xmlns:a="{A_NS}" prstMaterial="plastic">'
                                       f'<a:bevelT w="{bw}" h="{bw // 2}" prst="circle"/></a:sp3d>'))

SOLID3D = {MSO_SHAPE.OVAL, MSO_SHAPE.ROUNDED_RECTANGLE, MSO_SHAPE.RECTANGLE, MSO_SHAPE.HEXAGON,
           MSO_SHAPE.ISOSCELES_TRIANGLE, MSO_SHAPE.BLOCK_ARC, MSO_SHAPE.DONUT}

def apply3d(slide, tilt_hub=False):
    for s in list(slide.shapes):
        k = ast(s)
        if k is None: continue
        if tilt_hub and s.name.startswith("!!hub"):
            add3d(s, camera="tilted", bevel=k in SOLID3D, shadow=k in SOLID3D)
        elif k in SOLID3D and ftype(s) == MSO_FILL.GRADIENT:
            add3d(s)
        elif k == MSO_SHAPE.OVAL and ftype(s) == MSO_FILL.SOLID and has_line(s) and 0.3 < win(s) < 1.0:
            add3d(s)                                     # numbered circles

# ───────────── transitions ─────────────
def clear_transition(slide):
    for c in list(slide._element):
        if c.tag in (qn("p:transition"), f"{{{MC_NS}}}AlternateContent", qn("p:timing")):
            slide._element.remove(c)

def morph(slide, dur=1600):
    slide._element.append(etree.fromstring(
        f'<mc:AlternateContent xmlns:mc="{MC_NS}"><mc:Choice xmlns:p159="{P159_NS}" Requires="p159">'
        f'<p:transition xmlns:p="{P_NS}" xmlns:p14="{P14_NS}" spd="slow" p14:dur="{dur}"><p159:morph option="byObject"/></p:transition>'
        f'</mc:Choice><mc:Fallback><p:transition xmlns:p="{P_NS}" spd="slow"><p:fade/></p:transition></mc:Fallback>'
        f'</mc:AlternateContent>'))

# ───────────── entrance animations ─────────────
def effect_xml(ids, kind, spid, delay, first):
    tg = f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
    outer = next(ids)
    def setv():
        return (f'<p:set><p:cBhvr><p:cTn id="{next(ids)}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                f'</p:cTn>{tg}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:to><p:strVal val="visible"/></p:to></p:set>')
    def filt(f, d):
        return f'<p:animEffect transition="in" filter="{f}"><p:cBhvr><p:cTn id="{next(ids)}" dur="{d}"/>{tg}</p:cBhvr></p:animEffect>'
    def an(attr, a, b, d):
        return (f'<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="{next(ids)}" dur="{d}" decel="100000" fill="hold"/>'
                f'{tg}<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst>'
                f'<p:tav tm="0"><p:val><p:strVal val="{a}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="{b}"/></p:val></p:tav>'
                f'</p:tavLst></p:anim>')
    if kind == "fade":
        pid, sub, body = 10, 0, setv() + filt("fade", 600)
    elif kind == "float":
        pid, sub, body = 42, 0, setv() + filt("fade", 800) + an("ppt_x", "#ppt_x", "#ppt_x", 800) + an("ppt_y", "#ppt_y+.1", "#ppt_y", 800)
    elif kind == "flyR":
        pid, sub, body = 2, 2, setv() + an("ppt_x", "1+#ppt_w/2", "#ppt_x", 750) + an("ppt_y", "#ppt_y", "#ppt_y", 750)
    elif kind == "flyL":
        pid, sub, body = 2, 8, setv() + an("ppt_x", "0-#ppt_w/2", "#ppt_x", 750) + an("ppt_y", "#ppt_y", "#ppt_y", 750)
    elif kind == "rise":
        pid, sub, body = 2, 4, setv() + an("ppt_x", "#ppt_x", "#ppt_x", 750) + an("ppt_y", "1+#ppt_h/2", "#ppt_y", 750)
    elif kind == "zoom":
        pid, sub, body = 53, 16, setv() + an("ppt_w", "0", "#ppt_w", 550) + an("ppt_h", "0", "#ppt_h", 550) + filt("fade", 550)
    elif kind == "spin":
        pid, sub, body = 31, 0, (setv() + an("ppt_w", "0", "#ppt_w", 900) + an("ppt_h", "0", "#ppt_h", 900)
                                 + an("style.rotation", "90", "0", 900) + filt("fade", 900))
    elif kind == "wipe":
        pid, sub, body = 22, 8, setv() + filt("wipe(left)", 600)
    else:
        raise ValueError(kind)
    node = "afterEffect" if first else "withEffect"
    return (f'<p:par><p:cTn id="{outer}" presetID="{pid}" presetClass="entr" presetSubtype="{sub}" fill="hold" grpId="0" '
            f'nodeType="{node}"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>{body}</p:childTnLst></p:cTn></p:par>')

ROUND = {MSO_SHAPE.OVAL, MSO_SHAPE.DONUT, MSO_SHAPE.BLOCK_ARC, MSO_SHAPE.HEXAGON, MSO_SHAPE.ARC}

def animate(slide, default, axis="y", bin_in=0.6, step=220, round_kind="zoom", skip_named=False, header_fade=True):
    items = []
    for s in list(slide.shapes)[1:]:                       # [0] is the background picture
        if s.name.startswith("!!"):
            if skip_named: continue
            if s.name in ("!!title", "!!sub", "!!tag", "!!pnum"):
                if header_fade: items.append((s, "fade", 0))
                continue
        st, k = s.shape_type, ast(s)
        if st == MSO_SHAPE_TYPE.LINE or s._element.tag == qn("p:cxnSp"):
            kind = "wipe"
        elif st in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.CHART) or getattr(s, "has_chart", False):
            kind = "zoom"
        elif k in ROUND and s.rotation == 0:
            kind = "fade" if win(s) < 0.2 else round_kind
        else:
            kind = default
        c = (s.left + s.width / 2) / EMU if axis == "x" else (s.top + s.height / 2) / EMU
        items.append((s, kind, round(c / bin_in)))
    if not items: return
    keys = sorted({k for (_, kind, k) in items})
    rank = {k: i for i, k in enumerate(keys)}
    ids = count(5)
    effects, bld = [], []
    for j, (s, kind, key) in enumerate(items):
        delay = 250 + rank[key] * step
        effects.append(effect_xml(ids, kind, s.shape_id, delay, first=(j == 0)))
        if s._element.tag == qn("p:sp"):
            bld.append(f'<p:bldP spid="{s.shape_id}" grpId="0" animBg="1"/>')
    xml = (f'<p:timing xmlns:p="{P_NS}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
           f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
           f'<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>'
           f'</p:stCondLst><p:childTnLst><p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
           f'{"".join(effects)}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>'
           f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
           f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
           f'</p:childTnLst></p:cTn></p:par></p:tnLst>{"<p:bldLst>" + "".join(bld) + "</p:bldLst>" if bld else ""}</p:timing>')
    slide._element.append(etree.fromstring(xml))

OUT = PROJ / "Team_Presentation_Handwriting_Biometrics_v4.pptx"
DATA = json.loads((HERE / "deck_data.json").read_text(encoding="utf-8"))
PAGES = PROJ / "dataset" / "done"
PATCH = PROJ / "2_patched" / "processed_patches" / "AB"
CENTER, RIGHT = PP_ALIGN.CENTER, PP_ALIGN.RIGHT
MID = MSO_ANCHOR.MIDDLE

# hero sample: test page AB/page_4 — top writer of each of its 20 patches (Patch_to_Page_Voting.xlsx)
HERO_VOTES = ["X", "AB", "AB", "AE", "AH", "AB", "AB", "AB", "AB", "AB",
              "F", "AB", "M", "AE", "AB", "X", "AB", "AH", "A", "V"]
HERO_PATCH = 5                                       # patch #6: AB 0.642, AE 0.057, F 0.040, W 0.034 …


# ───────────────────────── project images ─────────────────────────
def patch_png(k): return str(PATCH / f"page_4_p{k:02d}.png")

def make_assets():
    # 1) hero page with its 224 × 224 grid: kept squares (sky), the faint pencil row that was dropped (red)
    page = Image.open(PAGES / "AB" / "page_4.jpg").convert("RGB")
    W, H = page.size
    kept = []
    with open(PROJ / "2_patched" / "features" / "alexnet_patch_index.csv", encoding="utf-8") as f:
        next(f)
        for ln in f:
            p, w, k, l, t, ink = ln.strip().split(",")
            if p == "AB/page_4": kept.append((int(k), int(l), int(t)))
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(over)
    b = int(0.03 * W)
    d.rectangle([0, 0, W, H], fill=(10, 14, 30, 70))
    xs = sorted({l for _, l, _ in kept}); ys = sorted({t for _, _, t in kept} | {707})
    for y in ys:
        for x in xs:
            if any(l == x and t == y for _, l, t in kept):
                d.rectangle([x, y, x + 223, y + 223], outline=(63, 203, 250, 255), width=7)
            else:
                d.rectangle([x, y, x + 223, y + 223], fill=(232, 82, 31, 70), outline=(255, 110, 90, 255), width=5)
    hp = next(v for v in kept if v[0] == HERO_PATCH)
    d.rectangle([hp[1] - 4, hp[2] - 4, hp[1] + 227, hp[2] + 227], outline=(255, 201, 79, 255), width=12)
    d.rectangle([0, 0, W, b], fill=(10, 14, 30, 120)); d.rectangle([0, H - b, W, H], fill=(10, 14, 30, 120))
    d.rectangle([0, 0, b, H], fill=(10, 14, 30, 120)); d.rectangle([W - b, 0, W, H], fill=(10, 14, 30, 120))
    Image.alpha_composite(page.convert("RGBA"), over).convert("RGB").resize((W * 3 // 4, H * 3 // 4)).save(
        FIG / "v4_hero_grid.jpg", quality=90)
    # 2) plain page thumbnails
    for wr, pg in [("A", 1), ("E", 2), ("L", 5), ("X", 3), ("AB", 4)]:
        im = Image.open(PAGES / wr / f"page_{pg}.jpg").convert("RGB")
        im.thumbnail((700, 900)); im.save(FIG / f"v4_page_{wr}_{pg}.jpg", quality=88)
    # 3) the whole page as the network saw it in era 1: padded to a square, resized to 224 × 224
    s = max(W, H); sq = Image.new("RGB", (s, s), "white"); sq.paste(page, ((s - W) // 2, (s - H) // 2))
    sq.resize((224, 224), Image.BILINEAR).save(FIG / "v4_whole224.png")
    # 4) train / test split by page — the real test pages (one per writer) from the voting workbook
    wb = openpyxl.load_workbook(HERE / "Patch_to_Page_Voting.xlsx", read_only=True, data_only=True)
    test = {r[1] for r in wb["Patch Probabilities"].iter_rows(min_row=5, values_only=True) if r[1]}
    writers = sorted(PAGES.iterdir(), key=lambda p: (len(p.name), p.name))
    cell, gap, lab = 46, 8, 60
    img = Image.new("RGB", (lab + 40 * (cell + gap), 5 * (cell + gap)), (18, 26, 45)); d = ImageDraw.Draw(img)
    for c, wdir in enumerate(writers):
        for r in range(5):
            x, y = lab + c * (cell + gap), r * (cell + gap)
            is_test = f"{wdir.name}/page_{r + 1}" in test
            d.rounded_rectangle([x, y, x + cell, y + cell], 8, fill=(255, 201, 79) if is_test else (74, 108, 240))
    img.save(FIG / "v4_split_grid.png")
    return test


# ───────────────────────── small helpers ─────────────────────────
def pic(slide, p, x, y, w=None, h=None, border=None, lw=1.5, name=None):
    im = Image.open(p); ar = im.size[0] / im.size[1]
    if w is None: w = h * ar
    if h is None: h = w / ar
    s = slide.shapes.add_picture(str(p), I(x), I(y), I(w), I(h))
    if border: s.line.color.rgb = C(border); s.line.width = Pt(lw)
    if name: s.name = name
    return s

def fit_pic(slide, p, x, y, w, h, **k):
    im = Image.open(p); ar = im.size[0] / im.size[1]
    if w / h > ar: ww, hh = h * ar, h
    else: ww, hh = w, w / ar
    return pic(slide, p, x + (w - ww) / 2, y + (h - hh) / 2, ww, hh, **k)

def pnum(slide, n):
    text(slide, 12.05, 7.02, 0.7, 0.3, f"{n}", size=11, color=MUTED, font=MONO, align=RIGHT)

def chart(slide, kind, x, y, w, h, cats, series, fmt='0"%"', vmax=None, legend=False, lab=11, gap=60,
          overlap=None, point_cols=None, cat_size=11.5, reverse=False):
    cd = CategoryChartData(); cd.categories = cats
    for (n, vals, _) in series: cd.add_series(n, vals)
    gf = slide.shapes.add_chart(kind, I(x), I(y), I(w), I(h), cd); ch = gf.chart
    ch.has_title = False; ch.font.size = Pt(11); ch.font.name = FONT; ch.font.color.rgb = C(MUTED)
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
        ch.legend.font.color.rgb = C(TEXT); ch.legend.font.size = Pt(11.5)
    pl = ch.plots[0]
    is_line = kind in (XL_CHART_TYPE.LINE_MARKERS, XL_CHART_TYPE.LINE)
    if not is_line:
        pl.gap_width = gap
        if overlap is not None: pl.overlap = overlap
    pl.has_data_labels = True
    dl = pl.data_labels; dl.font.size = Pt(lab); dl.font.bold = True; dl.font.color.rgb = C(TEXT)
    dl.number_format = fmt; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.ABOVE if is_line else XL_LABEL_POSITION.OUTSIDE_END
    for si, (n, vals, col) in enumerate(series):
        sr = pl.series[si]
        if is_line:
            sr.format.line.color.rgb = C(col[0]); sr.format.line.width = Pt(3); sr.smooth = False
            sr.marker.style = XL_MARKER_STYLE.CIRCLE; sr.marker.size = 10
            sr.marker.format.fill.solid(); sr.marker.format.fill.fore_color.rgb = C(col[0])
            sr.marker.format.line.color.rgb = C(WHITE)
            sr.data_labels.font.color.rgb = C(col[0]); sr.data_labels.font.size = Pt(lab); sr.data_labels.font.bold = True
            sr.data_labels.number_format = fmt; sr.data_labels.number_format_is_linked = False
            sr.data_labels.position = XL_LABEL_POSITION.ABOVE; sr.data_labels.show_value = True
        else:
            sr.format.fill.solid(); sr.format.fill.fore_color.rgb = C(col[0])
            if point_cols and si == 0:
                for k, pt in enumerate(sr.points):
                    pt.format.fill.solid(); pt.format.fill.fore_color.rgb = C(point_cols[k][0])
    va = ch.value_axis; va.minimum_scale = 0
    if vmax: va.maximum_scale = vmax
    va.visible = False; va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = C("1E2843")
    ca = ch.category_axis; ca.format.line.color.rgb = C(EDGE)
    ca.tick_labels.font.color.rgb = C(TEXT); ca.tick_labels.font.size = Pt(cat_size)
    if reverse: ca.reverse_order = True
    return gf

def table(slide, x, y, w, rows, colw, rh=0.42, size=12, head=SKY):
    gf = slide.shapes.add_table(len(rows), len(rows[0]), I(x), I(y), I(w), I(rh * len(rows)))
    tb = gf.table
    for j, cw in enumerate(colw): tb.columns[j].width = I(cw)
    for i, row in enumerate(rows):
        tb.rows[i].height = I(rh)
        for j, val in enumerate(row):
            cell = tb.cell(i, j); cell.fill.solid()
            cell.fill.fore_color.rgb = C(head[1] if i == 0 else (PANEL2 if i % 2 else PANEL))
            cell.margin_left = cell.margin_right = I(0.08); cell.margin_top = cell.margin_bottom = I(0.03)
            cell.vertical_anchor = MID
            tf = cell.text_frame; p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT if j == 0 else CENTER
            r = p.add_run(); r.text = str(val)
            r.font.size = Pt(size); r.font.name = SEMI if (i == 0 or j == 0) else FONT
            r.font.bold = i == 0; r.font.color.rgb = C(WHITE if i == 0 else TEXT)
    return gf

def patch_strip(slide, x, y, size, ids, gap=0.1, border=LINE):
    for j, k in enumerate(ids):
        pic(slide, patch_png(k), x + j * (size + gap), y, size, size, border=border, lw=1.25)

def divider(slide, n, col, segs, title, kicker, bullets, page):
    bg(slide)
    hub(slide, 3.3, 3.7, 1.75, f"ERA\n0{n}", segs, lsize=30, outline=(200, 160))
    text(slide, 6.5, 1.75, 6.2, 0.35, f"ERA 0{n}  ·  {kicker.upper()}", size=14, color=col[0], font=MONO, bold=True)
    text(slide, 6.5, 2.15, 6.3, 1.0, title, size=48, font=SEMI)
    for i, b in enumerate(bullets):
        y = 3.45 + i * 0.68
        shp(slide, MSO_SHAPE.OVAL, 6.55, y + 0.12, 0.26, 0.26, col, angle=45)
        text(slide, 7.05, y, 5.7, 0.55, b, size=17, color=TEXT, anchor=MID)
    patch_strip(slide, 6.5, 5.75, 0.62, [1, 3, 5, 7, 9, 11, 14, 16], gap=0.1)
    text(slide, 6.5, 6.5, 6.3, 0.3, "real 224 × 224 patches of page AB / 4", size=11, color=MUTED, font=MONO)
    pnum(slide, page)


# ───────────────────────── speeches ─────────────────────────
SPEECH = {
1: """[All — Speaker 1 opens] Good morning everyone. We are [names], and our project is Handwriting Biometrics: given a page of handwriting, can a computer tell who wrote it? Today we will not only show the final result — we will walk you through the whole research journey: the first idea that failed, the change that made it work, how we tested it honestly, and what we built on top of it. [Speaker 1] starts with the problem and the data, [Speaker 2] follows one real page through our method and shows the results, and [Speaker 3] covers the meta model, verification, lessons and conclusion.""",
2: """[Speaker 1] This is the whole journey on one slide. We started with a dataset of 200 pages from 40 writers. Our first attempt — Era 1 — used the whole page as one sample, and it only reached about 70% and overfitted badly. Era 2 changed what one sample is: we cut each page into full-resolution patches, ran a large search over five CNNs, seventeen classifiers and four tuning methods, and let the patches of a page vote. That gave 95% on unseen pages. In Era 3 we went beyond identification: a meta model on top, and verification of writers the system has never seen, with a live demo. Keep this map in mind — every following slide is one stop on it.""",
3: """[Speaker 1] So what exactly is hard here? First, data: we have only five pages per writer — 200 pages for 40 classes, far too few to train a deep network from scratch. Second, size: a page is about 1,190 by 1,600 pixels, but the CNNs we use expect 224 by 224. Third, the writer's style is not in the words — it is in small details: slant, letter shapes, stroke thickness. Fourth, it is easy to fool yourself: if pieces of the same page end up in both training and testing, the model just recognises the page, and the score looks much better than it really is. Our whole method is designed around these four problems.""",
4: """[Speaker 1] Looking at the usual approach, we saw three gaps. One: the page is simply shrunk to fit the CNN, and the strokes become about one pixel thin — the style is gone. Two: when people do cut pages into pieces, they often split the pieces randomly, so pieces of one page leak into the test set. Three: one model, one score — no fair comparison and no check for overfitting. On the right are our three answers: full-resolution 224 by 224 patches; a split by page with stratified group cross-validation; and a systematic comparison of 5 CNNs, 17 classifiers and 4 tuning methods, each checked with a clear fit rule.""",
5: """[Speaker 1] Here is our data. 40 writers, folders A to AN, five pages each — 200 pages in total, about 1,190 by 1,600 pixels, handwriting on ruled paper. These five are real pages from the dataset. You can see how different the writers are — some write large and round, some small and slanted — but also that the paper, the ruled lines and the lighting are similar, which is why the model has to learn the handwriting itself. One honest note: each writer used one pen, one kind of paper and one camera, so the task is easier than real forensic work. We come back to that in the limitations.""",
6: """[Speaker 1] Era 1 — our first attempt. The simplest idea: treat every page as one sample. We padded each page to a square, resized it to 224 by 224, passed it through a pre-trained AlexNet and took the 4,096 numbers from the FC7 layer as the page's description. Then we trained 17 different classifiers on the 160 training pages. Let us see how that went.""",
7: """[Speaker 1] It did not go well. On the left is the page as the network saw it: squeezed to 224 by 224, the handwriting turns into grey texture — you cannot read a single letter, and the pen strokes are about one pixel thin. The chart shows the test accuracy of all 17 classifiers: the best, the voting ensemble, reached only 70%, and many were far below. At the same time training accuracy was 100% — a clear case of overfitting: with only 160 samples for 40 writers, the models memorised the training pages instead of learning the style. Two problems, then: too few samples, and the style destroyed by shrinking. Era 2 attacks both at once.""",
8: """[Speaker 1, handing over] Era 2 is the idea that made the project work: do not shrink the page — cut it. Every page becomes about twenty squares of 224 by 224 pixels at full resolution, so the strokes keep their real size, we get about twenty times more training samples, and at the end every patch votes for a writer. [Speaker 2] will now walk you through it with one real page.""",
9: """[Speaker 2] Thank you. To make the method concrete we follow one real test page from start to finish: page 4 of writer AB. Step one is cutting. We lay a grid of 224 by 224 squares over the page at its full size — no shrinking. We skip a 3% border, because page edges and scan shadows are not handwriting. Printed ruled lines are removed before we measure how much ink a square contains. Then we rank the squares by ink and keep the 20 most-inked ones, with a minimum of 1% ink. On this page you can see the result: the sky-blue squares are kept, and the red row — very faint pencil — has too little ink and is dropped. Over the whole dataset this gives 3,974 patches.""",
10: """[Speaker 2] Step two follows one patch — the yellow square. The patch goes through AlexNet, pre-trained on ImageNet and frozen; from layer FC7 we take 4,096 numbers that describe the stroke shapes. We standardise them, reduce them with PCA to 64 components, and Logistic Regression turns them into 40 probabilities, one per writer. For this patch the answer is good: AB with 64%, and the next writer, AE, has only 6%. But be careful — a single patch is not reliable. Over all 798 test patches only 62.8% are right on their own. That is why we never decide from one patch.""",
11: """[Speaker 2] Step three: all twenty patches of the page decide together. Here are the twenty patches with the writer each one voted for. Ten of them — the blue ones — say AB; the other ten are spread over seven different writers: X twice, AE twice, AH twice, and four single votes. That is the key effect: correct patches agree with each other, wrong patches scatter. So both decision rules pick AB — the majority vote with 10 of 20, and the average probability with 0.253, three times more than the next writer AE at 0.085. We use the average, because it also uses how confident each patch is.""",
12: """[Speaker 2] Before we show results, how did we test? The strip at the top is the whole dataset: 40 writers in columns, 5 pages each in rows. Blue pages are for training, yellow ones are test pages — exactly one page per writer, 40 pages with 798 patches. All patches of a page are always on the same side, so the model can never have seen any part of a test page. In addition we use stratified group 5-fold cross-validation, where every page is tested exactly once and every fold contains all writers. Hyperparameters are tuned only inside the training pages, and we label every model with a fit rule based on the gap between training and test accuracy.""",
13: """[Speaker 2] This chart is the moment the idea paid off. For each of the 17 classifiers, grey is the test page accuracy with the whole page, and blue is the accuracy with patches — same AlexNet features, same test pages. Every single classifier improved. Logistic Regression went from 62.5% to 95%. Gradient Boosting, which was almost useless on whole pages with 17.5%, jumped to 92.5%. So the improvement does not come from one lucky model — it comes from changing what one sample is.""",
14: """[Speaker 2] Our headline result: AlexNet features with Logistic Regression identify the writer of 95% of unseen pages — 38 of 40. Cross-validated over all 200 pages the accuracy is 92%, so the 95% is not a lucky split. The ROC-AUC on patches is 0.971, and the gap between training and test accuracy is only 5 percentage points — a good fit, no overfitting. The confusion matrix in the middle shows the 40 by 40 writers: almost everything lies on the diagonal. The table on the right lists the top four models — LDA ties with Logistic Regression, so simple linear models work best on this small dataset.""",
15: """[Speaker 2] How much does the amount of data matter? We retrained the model with one, two, three and four training pages per writer and always tested on the same 40 pages. With one page per writer the page accuracy is 72.5%; with two, 87.5%; with three, 90%; with four, 95%. The patch accuracy grows the same way. And the curve is still rising at four pages — so more handwriting per writer would very likely improve the system further.""",
16: """[Speaker 2] Finally, was AlexNet a lucky choice? We repeated the whole search with five frozen ImageNet networks: AlexNet, VGG16, MobileNetV2, ResNet50 and EfficientNet-B0. For each, the chart shows the best classifier's accuracy on the test pages and in cross-validation. AlexNet and MobileNetV2 are best, both at 92% cross-validated, and all five reach at least 87.5% on the test pages — so the patch idea works with any backbone. AlexNet wins on the test pages, so it is our final model. [Speaker 3] will now take you beyond identification.""",
17: """[Speaker 3] Thank you. Era 3 asks two new questions. First: can a second model, trained on the answers of the first one, do better? That is the meta model. Second: can we decide whether two pages come from the same writer — even for people the system has never seen? That is verification. And we wrapped everything into a live web demo.""",
18: """[Speaker 3] The meta model follows our faculty's blending scheme, shown on the left. The 200 pages are split into Training 1 with 160 pages and Testing 1 with 40. Training 1 is split again: the base model trains on Training 2, 128 pages, and Testing 2, 32 pages, is kept for the final test. The meta model — Logistic Regression — learns from the base model's 40 writer probabilities per page. We built two versions: the scheme as specified, and a FIXED version that uses out-of-fold predictions so the meta model never learns from answers the base model has already memorised. The chart shows the results for all five CNNs. The FIXED meta model helps a little in most runs, up to 94.8%. But on only 32 pages one page is 3%, so these differences are within noise — and we keep the simpler model as our headline.""",
19: """[Speaker 3] Verification answers a different question: were these two pages written by the same person? We turn each page into a fingerprint — the average of its patch features after scaling, PCA and LDA — and compare two fingerprints with cosine similarity. If the similarity is at least 0.477, we say: same writer. The important part: we trained this on 30 writers only and tested it on the other 10, who were never seen — 1,225 page pairs. The ROC-AUC is 0.960 and the equal error rate 11.9%. Only 7.2% of different-writer pairs are accepted, and 17% of same-writer pairs are rejected. Everything is in our live web demo, which runs the real model step by step.""",
20: """[Speaker 3] A short word on how we measure, because each number answers a different question. Accuracy is the share of correct answers — 95% for pages and 62.8% for single patches. Macro F1 balances precision and recall over all 40 writers, so a model cannot look good by ignoring hard writers. ROC-AUC tells how well the true writer is ranked above all others — 1 would be perfect, we have 0.971. And for verification we report the equal error rate, where false accepts equal false rejects — 11.9% — together with the false accept and false reject rates.""",
21: """[Speaker 3] What did this project teach us? First: what one sample is matters more than which model you pick — the same features and classifier went from 70% to 95%. Second: many weak voters make a strong decision — 63% per patch becomes 95% per page. Third: split by page, or your score lies. Fourth: on small data, simple models win — Logistic Regression and LDA beat boosting and neural networks. And fifth: check the fit, not just the score — our gap rule flagged AdaBoost as overfitting even where its numbers looked acceptable.""",
22: """[Speaker 3] Here is what we achieved. 95% writer identification on unseen pages, and 92% in cross-validation over the whole dataset. We compared 340 configurations — five CNNs, seventeen classifiers, four tuning methods — all under the same honest protocol. We created 3,974 full-resolution handwriting patches from 200 pages. Our verification works for writers never seen in training, with an AUC of 0.96. And everything runs in a live web demo.""",
23: """[Speaker 3] To put it all together, this is what happens when you give our system a new photograph. One: the page is photographed. Two: it is cut into about twenty full-resolution patches with the most handwriting. Three: AlexNet describes each patch with 4,096 numbers, which are scaled and reduced to 64 by PCA. Four: Logistic Regression gives 40 writer probabilities for every patch. Five: the probabilities are averaged over the page, and the writer with the highest average is the answer — here, AB.""",
24: """[Speaker 3] To conclude. Our strengths: 95% of unseen pages identified, 92% cross-validated, verification that works for new writers, and an honest split by page. Our limitations: the test set is small, every writer used the same pen, paper and camera, the identification is closed-set with 40 known writers, and the best model was picked from many. Next we would collect more writers and conditions, fine-tune the CNN on handwriting, and test on public benchmarks. The one sentence to remember: cutting the page into full-resolution patches and letting them vote turned a 70% idea into a 95% system.""",
25: """[Speaker 3] These are the main works we build on: the five CNN architectures, the classic writer-identification work of Bulacu and Schomaker, and the tools we used — scikit-learn for the classifiers and Optuna for Bayesian tuning, with PyTorch for the feature extraction.""",
26: """[All] Thank you for your attention. We are happy to take your questions — and if you like, we can run the live demo on any page you choose.""",
}


# ───────────────────────── slides ─────────────────────────
def build():
    make_bg(FIG / "team_bg_dark_v2.jpg")
    make_assets()
    ring6 = [(-150, -93, BLUE), (-90, -33, SKY), (-30, 27, AMBER), (30, 87, ORANGE), (90, 147, PINK), (150, 207, PURPLE)]
    S = []
    def new():
        s = prs.slides.add_slide(BLANK); bg(s); S.append(s); return s
    def wrap(s, i): notes(s, SPEECH[i])
    hero = FIG / "v4_hero_grid.jpg"

    # 1 — title
    s = new()
    text(s, 0.6, 1.35, 7, 0.35, "WRITER IDENTIFICATION  ·  A RESEARCH JOURNEY", size=14, color=SKY[0], font=MONO, bold=True)
    text(s, 0.6, 1.8, 7.2, 1.0, "Handwriting Biometrics", size=46, font=SEMI)
    text(s, 0.6, 2.8, 7.2, 0.7, "Who wrote this page?", size=30, color=AMBER[0])
    text(s, 0.6, 3.6, 6.6, 0.9, "From 200 handwritten pages to 95% writer identification — patches, CNN features, "
         "17 classifiers and a page vote", size=16, color=MUTED)
    for i, (col, n, role) in enumerate([(BLUE, "Team member 1", "Journey, problem & data"), (AMBER, "Team member 2", "Patches & results"),
                                        (PINK, "Team member 3", "Beyond, lessons & conclusion")]):
        pill(s, 0.6, 4.7 + i * 0.75, 5.9, 0.62, col, f"0{i + 1}",
             [(n, {"bold": True, "font": SEMI, "size": 15}), (f"   ·   {role}", {"size": 14})])
    text(s, 0.6, 7.0, 8, 0.3, "[Course name]  ·  [Guide / faculty name]  ·  [Date]", size=12, color=MUTED, font=MONO)
    hub(s, 9.95, 3.75, 1.85, "Writer\nbiometrics", ring6, lsize=20, outline=(200, 160))
    patch_strip(s, 8.15, 6.42, 0.55, [1, 5, 6, 9, 11, 16], gap=0.08)
    wrap(s, 1)

    # 2 — journey at a glance
    s = new()
    header(s, 1, "Overview", "The journey at a glance", "Seven stops from 200 handwritten pages to a working demo")
    cols = [BLUE, ORANGE, SKY, AMBER, PINK, PURPLE, SKY]
    steps = [("Dataset", "200 pages\n40 writers × 5"), ("Whole page", "1 vector per page\nbest 70% · overfits"),
             ("Patches", "224 px squares\n3,974 patches"), ("Big search", "5 CNNs × 17 models\n× 4 tunings"),
             ("Page vote", "patches vote\n95% of test pages"), ("Meta model", "2nd model on top\nup to 94.8%"),
             ("Verify & demo", "unseen writers\nAUC 0.96 · web app")]
    xs = [1.25 + i * 1.81 for i in range(7)]
    line(s, xs[0], 3.1, xs[-1], 3.1, color=LINE, lw=2)
    for (a, b, col, lab) in [(1, 1, ORANGE, "ERA 1 · WHOLE PAGE"), (2, 4, SKY, "ERA 2 · PATCHES"), (5, 6, PINK, "ERA 3 · BEYOND")]:
        x0, x1 = xs[a] - 0.82, xs[b] + 0.82
        line(s, x0, 2.15, x1, 2.15, color=col[0], lw=2); line(s, x0, 2.15, x0, 2.32, color=col[0], lw=2)
        line(s, x1, 2.15, x1, 2.32, color=col[0], lw=2)
        text(s, x0, 1.72, x1 - x0, 0.35, lab, size=11.5, color=col[0], font=MONO, bold=True, align=CENTER)
    for i, (t, d) in enumerate(steps):
        x, col = xs[i], cols[i]
        shp(s, MSO_SHAPE.OVAL, x - 0.66, 3.1 - 0.66, 1.32, 1.32, PANEL, LINE, lw=1.25)
        shp(s, MSO_SHAPE.OVAL, x - 0.52, 3.1 - 0.52, 1.04, 1.04, col, angle=45)
        text(s, x - 0.52, 3.1 - 0.52, 1.04, 1.04, f"0{i + 1}", size=20, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID)
        text(s, x - 0.88, 3.9, 1.76, 0.4, t, size=15, bold=True, font=SEMI, align=CENTER)
        rrect(s, x - 0.85, 4.38, 1.7, 1.35, col[0], col[0], r=0.08, alpha=0.16)
        text(s, x - 0.8, 4.38, 1.6, 1.35, d.split("\n"), size=12, align=CENTER, anchor=MID)
    rrect(s, 0.6, 6.05, 12.15, 0.8, PANEL, EDGE, r=0.2)
    text(s, 0.85, 6.05, 11.7, 0.8, [[("Biggest jump:  ", {"bold": True, "color": AMBER[0]}),
         ("changing what one sample is — whole page 70%  →  full-resolution patches 95% on the same unseen test pages.", {})]],
         size=14, anchor=MID)
    wrap(s, 2)

    # 3 — the problem
    s = new()
    header(s, 2, "The problem", "Who wrote this page?", "Why writer identification is hard with a small dataset")
    fit_pic(s, FIG / "v4_page_X_3.jpg", 0.6, 1.6, 4.1, 5.3, border=SKY[0])
    shp(s, MSO_SHAPE.OVAL, 3.45, 5.45, 1.25, 1.25, PURPLE, WHITE, lw=2, angle=45)
    text(s, 3.45, 5.45, 1.25, 1.25, "?", size=44, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID)
    probs = [(BLUE, "Only 5 pages per writer", "200 pages for 40 classes — far too few to train a deep network"),
             (SKY, "Big pages, small network input", "a 1,190 × 1,600 page must fit a 224 × 224 CNN input"),
             (AMBER, "Style hides in small details", "slant, letter shapes, stroke width — not the words"),
             (PINK, "Easy to fool yourself", "pieces of one page in train and test = leaked, inflated score")]
    for i, (col, t, d) in enumerate(probs):
        pill(s, 5.1, 1.62 + i * 1.33, 7.65, 1.18, col, f"0{i + 1}", t, [d], tsize=17, bsize=13, bullet=False)
    wrap(s, 3)

    # 4 — research gap vs what is new
    s = new()
    header(s, 3, "Research gap", "What was missing — and what we added", "Three gaps in the usual approach, three answers in this project")
    gaps = [("Whole page shrunk to fit", "strokes become ≈1 px thin — the style is lost"),
            ("Random split of patches", "pieces of one page in train and test → leakage"),
            ("One model, one score", "no fair comparison, no check for overfitting")]
    news = [("Full-resolution 224 × 224 patches", "≈20 per page · real stroke size · ≈20× more samples"),
            ("Split by page + Stratified Group 5-fold", "all patches of a page stay on one side"),
            ("5 CNNs × 17 classifiers × 4 tunings", "every model labelled with a train − test fit rule")]
    for (x0, col, head, rows) in [(0.6, ORANGE, "THE GAP", gaps), (7.15, SKY, "WHAT WE DID", news)]:
        rrect(s, x0, 1.55, 5.6, 0.5, col, r=0.5, angle=0)
        text(s, x0, 1.55, 5.6, 0.5, head, size=14, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID)
        for i, (t, d) in enumerate(rows):
            y = 2.3 + i * 1.5
            rrect(s, x0, y, 5.6, 1.3, PANEL2, EDGE, r=0.1)
            shp(s, MSO_SHAPE.RECTANGLE, x0, y + 0.15, 0.09, 1.0, col)
            text(s, x0 + 0.3, y + 0.1, 0.8, 1.1, f"0{i + 1}", size=26, bold=True, font=SEMI, color=col[0], anchor=MID)
            text(s, x0 + 1.15, y + 0.1, 4.3, 1.1, [[(t, {"bold": True, "size": 16, "font": SEMI})], [(d, {"color": MUTED})]],
                 size=13, anchor=MID, after=3)
    for i in range(3):
        yc = 2.3 + i * 1.5 + 0.65
        shp(s, MSO_SHAPE.OVAL, 6.675 - 0.3, yc - 0.3, 0.6, 0.6, PURPLE, WHITE, lw=1.5, angle=45)
        text(s, 6.375, yc - 0.3, 0.6, 0.6, "→", size=18, bold=True, color=WHITE, align=CENTER, anchor=MID)
    text(s, 0.6, 6.75, 12.15, 0.35, "Each answer is tested later in the deck: patches (slide 13), the protocol (slide 12), the search (slides 13 – 16).",
         size=12, color=MUTED)
    wrap(s, 4)

    # 5 — dataset
    s = new()
    header(s, 4, "Dataset", "40 writers, 5 pages each", "Real handwritten pages photographed on ruled paper")
    for i, (v, l, col) in enumerate([("40", "writers (A … AN)", BLUE), ("5", "pages per writer", SKY),
                                     ("200", "pages in total", AMBER), ("1.2 × 1.6 k", "px per page", PINK)]):
        x = 0.6 + i * 3.08
        rrect(s, x, 1.55, 2.95, 0.75, PANEL, EDGE, r=0.2)
        text(s, x + 0.25, 1.55, 2.6, 0.75, [[(v, {"bold": True, "size": 22, "color": col[0], "font": SEMI}), (f"   {l}", {"color": MUTED})]],
             size=13, anchor=MID)
    for i, (wr, pg) in enumerate([("A", 1), ("E", 2), ("L", 5), ("X", 3), ("AB", 4)]):
        x = 0.6 + i * 2.46; col = [BLUE, SKY, AMBER, ORANGE, PINK][i]
        rrect(s, x, 2.5, 2.3, 3.75, PANEL2, EDGE, r=0.05)
        fit_pic(s, FIG / f"v4_page_{wr}_{pg}.jpg", x + 0.12, 2.62, 2.06, 3.51, border=col[0], lw=1.25)
        rrect(s, x + 0.25, 6.36, 1.8, 0.42, col, r=0.5, angle=0)
        text(s, x + 0.25, 6.36, 1.8, 0.42, f"writer {wr} · page {pg}", size=12, bold=True, color=WHITE, align=CENTER, anchor=MID)
    text(s, 0.6, 6.95, 12.15, 0.3, "Folders A … Z, AA … AN  ·  one pen, paper and camera per writer  ·  dataset/done/<writer>/page_1 … page_5",
         size=11, color=MUTED, font=MONO)
    wrap(s, 5)

    # 6 — era 1 divider
    s = new()
    divider(s, 1, ORANGE, [(-150, -60, ORANGE), (-50, 40, AMBER), (50, 140, PINK), (150, 210, GRAY)], "Whole page",
            "The first attempt", ["One page = one sample, resized to 224 × 224", "AlexNet FC7 → 4,096 numbers per page",
                                  "17 classifiers trained on 160 pages"], 6)
    wrap(s, 6)

    # 7 — whole-page baseline
    s = new()
    header(s, 6, "Era 1 · whole page", "The whole page was too small to read", "Squeezed to 224 × 224, the handwriting turns into texture")
    pic(s, FIG / "v4_page_AB_4.jpg", 0.6, 1.65, h=2.75, border=LINE)
    line(s, 3.35, 3.0, 4.05, 3.0, arrow=True, lw=1.75)
    text(s, 3.2, 2.55, 1.0, 0.3, "resize", size=11, color=MUTED, align=CENTER, font=MONO)
    pic(s, FIG / "v4_whole224.png", 4.15, 1.65, 2.1, 2.1, border=ORANGE[0])
    text(s, 4.0, 3.85, 2.4, 0.55, "what the CNN received: 224 × 224 px", size=11.5, color=MUTED, align=CENTER)
    for i, (v, l, col) in enumerate([("70%", "best test accuracy\n(Voting ensemble)", ORANGE),
                                     ("100%", "training accuracy\n→ overfitting", PINK),
                                     ("160", "training samples\nfor 40 writers", PURPLE)]):
        x = 0.6 + i * 1.95
        rrect(s, x, 4.75, 1.82, 2.1, PANEL2, EDGE, r=0.08)
        shp(s, MSO_SHAPE.RECTANGLE, x + 0.2, 4.9, 1.42, 0.07, col)
        text(s, x + 0.08, 5.05, 1.66, 0.75, v, size=30, bold=True, font=SEMI, color=col[0], align=CENTER, anchor=MID)
        text(s, x + 0.08, 5.85, 1.66, 0.9, l.split("\n"), size=12, color=TEXT, align=CENTER)
    rrect(s, 6.6, 1.6, 6.15, 5.3, PANEL, EDGE, r=0.04)
    text(s, 6.85, 1.72, 5.7, 0.35, "Whole-page test accuracy (%) · 40 unseen pages", size=14, bold=True, font=SEMI)
    ba = sorted(DATA["before_after"], key=lambda r: -r["before_test"])
    short = {"Neural Network (MLP)": "MLP", "Logistic Regression": "Log. Regression", "Gradient Boosting": "Grad. Boosting"}
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 6.75, 2.1, 5.9, 4.75, [short.get(r["clf"], r["clf"]) for r in ba],
          [("whole page", [round(r["before_test"] * 100, 1) for r in ba], ORANGE)], fmt='0.0', vmax=85, lab=10, gap=35,
          cat_size=10.5, reverse=True)
    wrap(s, 7)

    # 8 — era 2 divider
    s = new()
    divider(s, 2, SKY, [(-150, -60, BLUE), (-50, 40, SKY), (50, 140, AMBER), (150, 210, PURPLE)], "Patches",
            "Cut the page, keep the strokes", ["224 × 224 squares at full resolution", "≈20 patches per page → 3,974 samples",
                                               "every patch votes for a writer"], 8)
    wrap(s, 8)

    # 9 — hero 1: page → patches
    s = new()
    header(s, 8, "Era 2 · one real page", "Start to finish: page AB / 4", "Step 1 of 3 — cut the page into full-resolution squares")
    pic(s, hero, 0.6, 1.6, h=5.3, border=SKY[0], name="!!hero")
    hs = [(BLUE, "Lay a 224 × 224 grid at full size", "no shrinking — strokes keep their real thickness"),
          (SKY, "Skip a 3% border", "page edges and scan shadows are not handwriting"),
          (AMBER, "Ignore printed ruled lines", "long horizontal runs are removed before measuring ink"),
          (ORANGE, "Rank the squares by ink", "the faint pencil row (red) has too little ink"),
          (PINK, "Keep the 20 most-inked squares", "minimum 1% ink · 3,974 patches over 200 pages")]
    line(s, 6.62, 1.95, 6.62, 5.65, color=EDGE, lw=1.5)
    for i, (col, t, d) in enumerate(hs):
        y = 1.62 + i * 0.93
        num_circle(s, 6.62, y + 0.34, 0.62, f"0{i + 1}", col, size=13)
        text(s, 7.15, y, 5.6, 0.8, [[(t, {"bold": True, "size": 15.5, "font": SEMI})], [(d, {"color": MUTED})]], size=12.5,
             anchor=MID, after=2)
    for i, (v, l, col) in enumerate([("25", "candidates", BLUE), ("5", "dropped", ORANGE), ("20", "kept", SKY)]):
        x = 6.3 + i * 2.17
        rrect(s, x, 6.3, 2.05, 0.62, PANEL2, col[0], r=0.5, lw=1.25)
        text(s, x, 6.3, 2.05, 0.62, [[(v, {"bold": True, "size": 18, "color": col[0], "font": SEMI}), (f"  {l}", {"color": TEXT})]],
             size=13, align=CENTER, anchor=MID)
    wrap(s, 9)

    # 10 — hero 2: one patch → probabilities
    s = new()
    header(s, 9, "Era 2 · one real page", "One patch becomes 40 probabilities", "Step 2 of 3 — follow the yellow square through the model")
    pic(s, hero, 0.6, 1.65, h=2.4, border=SKY[0], name="!!hero")
    line(s, 2.98, 2.85, 3.35, 2.85, arrow=True)
    pic(s, patch_png(HERO_PATCH), 3.4, 1.65, 2.4, 2.4, border=AMBER[0], lw=2.5, name="!!patch")
    circ = [(6.95, BLUE, "AlexNet\nFC7", "frozen · ImageNet\n→ 4,096 numbers"),
            (8.6, SKY, "Scale +\nPCA", "standardise\n→ 64 components"),
            (10.25, PURPLE, "Logistic\nRegression", "C = 0.001\n→ 40 probabilities")]
    line(s, 5.85, 2.85, 6.25, 2.85, arrow=True)
    for i, (x, col, t, d) in enumerate(circ):
        shp(s, MSO_SHAPE.OVAL, x - 0.7, 2.85 - 0.7, 1.4, 1.4, col, angle=45)
        text(s, x - 0.7, 2.15, 1.4, 1.4, t, size=13.5, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID, spacing=0.95)
        text(s, x - 0.8, 3.62, 1.6, 0.6, d.split("\n"), size=10.5, color=MUTED, align=CENTER)
        if i < 2: line(s, x + 0.72, 2.85, circ[i + 1][0] - 0.72, 2.85, dash=True, arrow=True)
    line(s, 10.97, 2.85, 11.3, 2.85, arrow=True)
    rrect(s, 11.3, 2.15, 1.45, 1.4, AMBER, r=0.12, angle=45)
    text(s, 11.3, 2.15, 1.45, 1.4, [[("AB", {"size": 26, "bold": True, "font": SEMI})], [("64.2%", {"size": 14})]], color=WHITE,
         align=CENTER, anchor=MID)
    rrect(s, 0.6, 4.45, 7.3, 2.45, PANEL, EDGE, r=0.05)
    text(s, 0.85, 4.55, 6.8, 0.35, "Top 6 of 40 writer probabilities for this patch (%)", size=13.5, bold=True, font=SEMI)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.75, 4.85, 7.0, 2.0, ["AB", "AE", "F", "W", "P", "X"],
          [("p", [64.2, 5.7, 4.0, 3.4, 3.4, 3.3], AMBER)], fmt='0.0', vmax=80, lab=11, gap=55,
          point_cols=[AMBER, GRAY, GRAY, GRAY, GRAY, GRAY])
    rrect(s, 8.15, 4.45, 4.6, 2.45, PANEL2, EDGE, r=0.05)
    text(s, 8.4, 4.55, 4.2, 0.35, "But one patch is not enough", size=15, bold=True, font=SEMI, color=ORANGE[0])
    text(s, 8.4, 4.95, 4.2, 0.75, [[("62.8%", {"size": 34, "bold": True, "font": SEMI, "color": TEXT}),
                                    ("  of single test patches", {"color": MUTED})]], size=13, anchor=MID)
    text(s, 8.4, 5.75, 4.2, 1.05, ["are right on their own (501 / 798).", "Patch #1 of this very page says writer X —",
                                   "so the whole page votes."], size=12.5, color=TEXT)
    wrap(s, 10)

    # 11 — hero 3: twenty patches vote
    s = new()
    header(s, 10, "Era 2 · one real page", "Twenty patches vote for one writer", "Step 3 of 3 — correct patches agree, wrong ones scatter")
    sz, g = 0.98, 0.1
    for k in range(20):
        r, c = divmod(k, 5)
        x, y = 0.6 + c * (sz + g), 1.62 + r * (sz + g)
        ok = HERO_VOTES[k] == "AB"
        pic(s, patch_png(k), x, y, sz, sz, border=SKY[0] if ok else ORANGE[0], lw=2.25,
            name="!!patch" if k == HERO_PATCH else None)
        rrect(s, x + sz - 0.47, y + sz - 0.27, 0.45, 0.25, SKY[1] if ok else ORANGE[1], r=0.3)
        text(s, x + sz - 0.47, y + sz - 0.27, 0.45, 0.25, HERO_VOTES[k], size=9.5, bold=True, color=WHITE, align=CENTER, anchor=MID)
    text(s, 0.6, 6.05, 5.4, 0.6, [[("■ ", {"color": SKY[0]}), ("voted AB  (10)      ", {}), ("■ ", {"color": ORANGE[0]}),
                                   ("voted another writer  (10)", {})]], size=12.5, color=TEXT)
    for (x, t, cats, vals, fmt, vmax, pc) in [
            (6.3, "Majority vote (patches)", ["AB", "X", "AE", "AH", "F·M·A·V"], [10, 2, 2, 2, 1], "0", 12.5, [SKY, ORANGE, ORANGE, ORANGE, ORANGE]),
            (9.6, "Mean probability", ["AB", "AE", "AH"], [0.253, 0.085, 0.079], "0.000", 0.32, [SKY, ORANGE, ORANGE])]:
        rrect(s, x, 1.6, 3.15, 3.65, PANEL, EDGE, r=0.05)
        text(s, x + 0.2, 1.7, 2.8, 0.35, t, size=13.5, bold=True, font=SEMI)
        chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, x + 0.05, 2.05, 3.05, 3.1, cats, [("v", vals, SKY)], fmt=fmt, vmax=vmax,
              lab=11, gap=45, point_cols=pc, cat_size=10.5)
    rrect(s, 6.3, 5.5, 6.45, 1.4, SKY, r=0.12, angle=0)
    text(s, 6.55, 5.5, 6.0, 1.4, [[("Writer AB  ✓", {"size": 24, "bold": True, "font": SEMI})],
                                  [("both rules agree — 10 of 20 votes, and a mean probability of 0.253 vs 0.085 for the runner-up", {"size": 13})]],
         color=WHITE, anchor=MID, after=2)
    wrap(s, 11)

    # 12 — protocol
    s = new()
    header(s, 11, "Era 2 · testing protocol", "Split by page — never by patch", "Every page is either training or test, so no patch can leak")
    rrect(s, 0.6, 1.55, 12.15, 2.25, PANEL, EDGE, r=0.05)
    text(s, 0.8, 1.62, 6, 0.3, "40 writers  →", size=11, color=MUTED, font=MONO)
    for r in range(5):
        text(s, 0.68, 1.98 + r * 0.3, 0.5, 0.25, f"p{r + 1}", size=10, color=MUTED, font=MONO)
    pic(s, FIG / "v4_split_grid.png", 0.9, 1.97, 11.7, None)
    text(s, 0.8, 3.48, 11.8, 0.3, [[("■ ", {"color": "4A6CF0"}), ("training page — 160 pages · 3,176 patches      ", {}),
                                    ("■ ", {"color": AMBER[0]}), ("test page — 40 pages · 798 patches (one per writer)", {})]],
         size=12, color=TEXT)
    cards = [(BLUE, "Split 80 : 20 by page", "4 pages per writer train, 1 page tests — a page's patches never cross over"),
             (SKY, "Stratified Group 5-fold", "every page is tested once; every fold keeps all 40 writers"),
             (AMBER, "Tuning rule", "best inner-CV accuracy with train − val gap ≤ 0.15; test pages never touched"),
             (PINK, "Fit rule", "gap ≤ 10% GOOD FIT · > 10% moderate · > 20% overfitting · train < 50% underfit")]
    for i, (col, t, d) in enumerate(cards):
        x = 0.6 + i * 3.08
        rrect(s, x, 4.1, 2.95, 2.8, col, r=0.06, angle=90)
        num_circle(s, x + 0.5, 4.6, 0.62, f"0{i + 1}", col, size=13)
        text(s, x + 0.95, 4.29, 1.9, 0.62, t, size=14.5, bold=True, font=SEMI, color=WHITE, anchor=MID)
        line(s, x + 0.25, 5.1, x + 2.7, 5.1, color=WHITE, lw=0.75)
        text(s, x + 0.25, 5.25, 2.5, 1.55, d, size=12.5, color=WHITE)
    wrap(s, 12)

    # 13 — 17-classifier sweep
    s = new()
    header(s, 12, "Era 2 · 17 classifiers", "Patches lifted every classifier", "Test page accuracy with AlexNet features: whole page vs patches")
    rrect(s, 0.6, 1.55, 8.45, 5.4, PANEL, EDGE, r=0.03).name = "!!panel"
    ba = sorted(DATA["before_after"], key=lambda r: -r["after_test"])
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.7, 1.6, 8.25, 5.3, [short.get(r["clf"], r["clf"]) for r in ba],
          [("whole page", [round(r["before_test"] * 100, 1) for r in ba], GRAY),
           ("patches + page vote", [round(r["after_test"] * 100, 1) for r in ba], SKY)],
          fmt='0.0', vmax=115, legend=True, lab=8.5, gap=40, overlap=-5, cat_size=10, reverse=True)
    for i, (col, v, t, d) in enumerate([(SKY, "17 / 17", "classifiers improved", "same features, same 40 test pages"),
                                        (AMBER, "+32.5", "points · Log. Regression", "62.5%  →  95.0%"),
                                        (PINK, "+75", "points · Grad. Boosting", "17.5%  →  92.5%")]):
        y = 1.6 + i * 1.82
        rrect(s, 9.3, y, 3.45, 1.65, col, r=0.1, angle=45)
        text(s, 9.5, y + 0.08, 3.1, 0.75, v, size=30, bold=True, font=SEMI, color=WHITE, anchor=MID)
        text(s, 9.5, y + 0.82, 3.1, 0.75, [[(t, {"bold": True})], [(d, {})]], size=12.5, color=WHITE)
    wrap(s, 13)

    # 14 — headline
    s = new()
    header(s, 13, "Era 2 · headline result", "AlexNet + Logistic Regression: 95%", "38 of 40 unseen test pages — with no overfitting")
    for i, (col, v, l) in enumerate([(BLUE, "95.0%", "38 / 40 test pages"), (SKY, "92.0%", "Stratified Group 5-fold CV"),
                                     (AMBER, "0.971", "ROC-AUC · patch, macro"), (PINK, "5 pts", "train − test gap → GOOD FIT")]):
        y = 1.62 + i * 1.33; yc = y + 0.55
        shp(s, MSO_SHAPE.RECTANGLE, 0.6, y, 3.0, 1.1, col, angle=0)
        text(s, 0.8, y, 2.5, 1.1, [[(v, {"bold": True, "size": 22, "font": SEMI})], [(l, {"size": 12})]], color=WHITE, anchor=MID)
        num_circle(s, 3.9, yc, 0.6, f"0{i + 1}", col, size=12)
    rrect(s, 4.45, 1.55, 5.0, 5.35, PANEL, EDGE, r=0.03).name = "!!panel"
    text(s, 4.65, 1.62, 4.6, 0.35, "Confusion matrix · 40 test pages", size=13.5, bold=True, font=SEMI)
    fit_pic(s, FIG / "confusion_matrix.png", 4.6, 2.0, 4.7, 4.8)
    top = DATA["table"][:4]
    rows = [["Model", "Test page", "F1", "AUC"]] + [[{"Logistic Regression": "Log. Regr."}.get(r["clf"], r["clf"]),
                                                     f'{r["test_page"] * 100:.1f}%', f'{r["f1"]:.3f}', f'{r["auc"]:.3f}'] for r in top]
    text(s, 9.7, 1.62, 3.05, 0.35, "Top 4 classifiers", size=13.5, bold=True, font=SEMI)
    table(s, 9.7, 2.05, 3.05, rows, [1.05, 0.75, 0.62, 0.63], rh=0.48, size=11)
    rrect(s, 9.7, 4.7, 3.05, 2.2, PANEL2, EDGE, r=0.06)
    text(s, 9.9, 4.8, 2.7, 2.0, [[("Simple models win", {"bold": True, "color": SKY[0], "size": 14, "font": SEMI})],
                                 [("Linear models (Log. Regression, LDA) beat boosting and neural networks on 160 training pages.", {})],
                                 [("F1 and AUC are measured per patch.", {"color": MUTED, "size": 11})]], size=12, after=4)
    wrap(s, 14)

    # 15 — learning curve
    s = new()
    header(s, 14, "Era 2 · more data", "Every extra page per writer helps", "Training pages per writer vs accuracy on the same 40 test pages")
    rrect(s, 0.6, 1.55, 8.45, 5.4, PANEL, EDGE, r=0.03).name = "!!panel"
    cv = DATA["curve"]
    chart(s, XL_CHART_TYPE.LINE_MARKERS, 0.75, 1.65, 8.15, 5.2, [f'{r["pages"]} page{"s" if r["pages"] > 1 else ""}' for r in cv],
          [("test page accuracy", [round(r["test_page"] * 100, 1) for r in cv], SKY),
           ("test patch accuracy", [round(r["test_patch"] * 100, 1) for r in cv], AMBER)],
          fmt='0.0', vmax=105, legend=True, lab=12, cat_size=12)
    for i, r in enumerate(cv):
        y = 1.6 + i * 1.18; col = [ORANGE, AMBER, BLUE, SKY][i]
        num_circle(s, 9.75, y + 0.5, 0.72, str(r["pages"]), col, size=16)
        rrect(s, 10.25, y + 0.1, 2.5, 0.8, PANEL2, EDGE, r=0.3)
        text(s, 10.45, y + 0.1, 2.2, 0.8, [[(f'{r["test_page"] * 100:.1f}%', {"bold": True, "size": 20, "font": SEMI, "color": col[0]}),
                                            ("  of pages", {"color": MUTED})]], size=12, anchor=MID)
    text(s, 9.3, 6.35, 3.45, 0.6, "Still rising at 4 pages — more handwriting per writer would likely help.", size=12, color=MUTED)
    wrap(s, 15)

    # 16 — five CNNs
    s = new()
    header(s, 15, "Era 2 · five CNNs", "Which network sees handwriting best?", "Five frozen ImageNet networks, best classifier for each")
    cnn = [("AlexNet", "FC7 · 4,096", "Log. Regression", 95.0, 92.0, BLUE), ("MobileNetV2", "avg pool · 1,280", "Stacking", 92.5, 92.0, SKY),
           ("EfficientNet-B0", "avg pool · 1,280", "LDA", 87.5, 91.5, AMBER), ("ResNet50", "avg pool · 2,048", "Stacking", 87.5, 87.5, ORANGE),
           ("VGG16", "FC7 · 4,096", "LDA", 87.5, 81.5, PINK)]
    for i, (n, l, b, _, _, col) in enumerate(cnn):
        x = 0.6 + i * 2.46
        rrect(s, x, 1.55, 2.3, 1.35, col, r=0.1, angle=45)
        text(s, x + 0.1, 1.6, 2.1, 1.25, [[(n, {"bold": True, "size": 16, "font": SEMI})], [(l, {"size": 12})], [(f"best: {b}", {"size": 12})]],
             color=WHITE, align=CENTER, anchor=MID, after=1)
    rrect(s, 0.6, 3.1, 12.15, 3.85, PANEL, EDGE, r=0.03)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.75, 3.15, 11.85, 3.75, [c[0] for c in cnn],
          [("test page accuracy (40 pages)", [c[3] for c in cnn], SKY), ("Stratified Group 5-fold CV", [c[4] for c in cnn], PURPLE)],
          fmt='0.0"%"', vmax=110, legend=True, lab=11.5, gap=80, overlap=-10, cat_size=12.5)
    wrap(s, 16)

    # 17 — era 3 divider
    s = new()
    divider(s, 3, PINK, [(-150, -60, PINK), (-50, 40, PURPLE), (50, 140, BLUE), (150, 210, SKY)], "Beyond",
            "Stack a model, verify new writers", ["a meta model learns from the first model's answers",
                                                  "verification: same writer or not — even for strangers",
                                                  "a live web demo of the whole pipeline"], 17)
    wrap(s, 17)

    # 18 — meta model
    s = new()
    header(s, 17, "Era 3 · meta model", "A second model on top of the first", "The faculty's blending scheme, tested on 32 held-out pages")
    def box(x, y, w, h, col, t):
        rrect(s, x, y, w, h, col, r=0.2, angle=0)
        text(s, x, y, w, h, t, size=13, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID)
    box(0.6, 1.6, 5.8, 0.6, GRAY, "200 pages")
    box(0.6, 2.6, 3.75, 0.6, BLUE, "Training 1 · 160 pages"); box(4.55, 2.6, 1.85, 0.6, AMBER, "Testing 1 · 40")
    box(0.6, 3.6, 1.8, 0.6, SKY, "Training 2 · 128"); box(2.55, 3.6, 1.8, 0.6, PINK, "Testing 2 · 32")
    path(s, [(3.5, 2.2), (3.5, 2.4), (2.475, 2.4), (2.475, 2.6)]); path(s, [(3.5, 2.4), (5.475, 2.4), (5.475, 2.6)])
    path(s, [(2.475, 3.2), (2.475, 3.4), (1.5, 3.4), (1.5, 3.6)]); path(s, [(2.475, 3.4), (3.45, 3.4), (3.45, 3.6)])
    rrect(s, 0.6, 4.55, 5.8, 2.35, PANEL2, EDGE, r=0.05)
    text(s, 0.8, 4.65, 5.45, 2.2, [[("BASE ", {"bold": True, "color": SKY[0]}), ("each classifier trains on Training 2 (128 pages)", {})],
                                   [("META ", {"bold": True, "color": AMBER[0]}), ("Logistic Regression on the base model's 40 writer probabilities — Training 2 + Testing 1 (168 pages)", {})],
                                   [("TEST ", {"bold": True, "color": PINK[0]}), ("Testing 2 · 32 pages · 3 random draws", {})],
                                   [("FIXED ", {"bold": True, "color": PURPLE[0]}), ("out-of-fold base answers — the meta model never sees memorised answers", {})]],
         size=12, after=5)
    rrect(s, 6.65, 1.55, 6.1, 4.65, PANEL, EDGE, r=0.03)
    text(s, 6.85, 1.62, 5.7, 0.35, "Testing 2 accuracy (%), mean of 3 draws", size=13.5, bold=True, font=SEMI)
    mm = [("AlexNet", 87.5, 88.5, 91.7), ("EffNet-B0", 91.7, 93.8, 94.8), ("MobileNetV2", 94.8, 88.5, 94.8),
          ("ResNet50", 93.8, 90.6, 90.6), ("VGG16", 82.3, 85.4, 86.5)]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 6.75, 1.95, 5.9, 4.2, [m[0] for m in mm],
          [("BASE alone", [m[1] for m in mm], GRAY), ("META", [m[2] for m in mm], AMBER), ("FIXED META", [m[3] for m in mm], SKY)],
          fmt='0.0', vmax=112, legend=True, lab=9, gap=55, overlap=-5, cat_size=11)
    rrect(s, 6.65, 6.35, 6.1, 0.55, PANEL2, EDGE, r=0.3)
    text(s, 6.85, 6.35, 5.8, 0.55, "On 32 pages one page ≈ 3% — gains are within noise, so the simpler model stays the headline.",
         size=11.5, color=TEXT, anchor=MID)
    wrap(s, 18)

    # 19 — verification (v2 layout)
    s = new()
    header(s, 18, "Era 3 · verification & demo", "Same writer or not — even for new people", "Compare two page fingerprints with cosine similarity")
    for y, t in [(1.75, "Page A"), (3.2, "Page B")]:
        rrect(s, 0.6, y, 1.45, 0.95, PANEL2, LINE, r=0.08)
        text(s, 0.6, y, 1.45, 0.95, t, size=14, bold=True, font=SEMI, align=CENTER, anchor=MID)
    circs = [(3.15, 2.55, BLUE, "Patch\nfinger-\nprints"), (5.05, 3.15, SKY, "Page\nfinger-\nprint"),
             (6.95, 2.55, AMBER, "Cosine\nsimilarity"), (8.85, 3.15, PINK, "≥ 0.477\n→ SAME")]
    line(s, 2.05, 2.225, 3.15 - 0.85, 2.45, arrow=True); line(s, 2.05, 3.675, 3.15 - 0.82, 2.85, arrow=True)
    for i, (x, y, col, t) in enumerate(circs):
        a = shp(s, MSO_SHAPE.ARC, x - 0.875, y - 0.875, 1.75, 1.75, None, LINE, lw=1.5)
        a.adjustments[0] = 270 * 0.6; a.adjustments[1] = 180 * 0.6
        dot(s, x - 0.875, y, 0.13)
        shp(s, MSO_SHAPE.OVAL, x - 0.725, y - 0.725, 1.45, 1.45, col, angle=45)
        text(s, x - 0.725, y - 0.725, 1.45, 1.45, t, size=12.5, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID, spacing=0.9)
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
    text(s, 10.2, 4.75, 2.45, 1.45, ["demo_app/server.py", "→ localhost:8765"], size=12, font=MONO, color=TEXT, align=CENTER, anchor=MID)
    text(s, 0.6, 4.3, 9.0, 0.35, "Tested on 10 unseen writers · 1,225 page pairs", size=13, bold=True, font=SEMI, color=MUTED)
    for i, (v, l, col) in enumerate([("0.960", "ROC-AUC", BLUE), ("11.9%", "equal error rate", SKY),
                                     ("7.2%", "FAR · different writers accepted", AMBER), ("17.0%", "FRR · same writer rejected", PINK)]):
        x = 0.6 + i * 2.3
        rrect(s, x, 4.75, 2.1, 1.45, PANEL2, LINE, r=0.08)
        text(s, x + 0.2, 4.85, 1.8, 0.6, v, size=26, bold=True, font=SEMI, color=col[0])
        text(s, x + 0.2, 5.5, 1.8, 0.6, l, size=12, color=MUTED)
    text(s, 0.6, 6.45, 9.3, 0.35, "Fingerprint = page-average patch features → scaler → PCA 256 → LDA, trained on 30 writers only.",
         size=13, color=MUTED)
    wrap(s, 19)

    # 20 — metrics
    s = new()
    header(s, 19, "Era 3 · how we measure", "Four ways to score a model", "Each number answers a different question")
    mets = [(BLUE, "Accuracy", "95.0%", "pages · 62.8% patches", "Share of correct answers.\n\nPage level is the real task; patch level is stricter."),
            (SKY, "Macro F1", "0.617", "per patch, 40 writers", "Balances precision and recall for every writer.\n\nA model cannot hide a writer it always misses."),
            (AMBER, "ROC-AUC", "0.971", "patch, one-vs-rest", "How well the true writer is ranked above the other 39.\n\n1.0 = perfect ranking."),
            (PINK, "EER", "11.9%", "verification, 10 new writers", "Where false accepts = false rejects.\n\nFAR 7.2% · FRR 17.0% at the chosen threshold.")]
    for i, (col, t, big, lab, body) in enumerate(mets):
        x = 0.6 + i * 3.08
        rrect(s, x - 0.06, 1.55, 3.0, 5.4, None, LINE, r=0.05, lw=1.25)
        rrect(s, x, 1.61, 2.88, 5.28, col, r=0.04, angle=90)
        text(s, x + 0.15, 1.8, 2.58, 0.4, t, size=17, bold=True, font=SEMI, color=WHITE, align=CENTER)
        text(s, x + 0.1, 2.3, 2.68, 0.8, big, size=38, bold=True, font=SEMI, color=WHITE, align=CENTER)
        text(s, x + 0.15, 3.1, 2.58, 0.4, lab, size=12.5, color=WHITE, align=CENTER)
        line(s, x + 0.6, 3.7, x + 2.28, 3.7, color=WHITE, lw=0.75)
        text(s, x + 0.25, 3.9, 2.38, 2.8, body.split("\n"), size=13, color=WHITE, align=CENTER)
    wrap(s, 20)

    # 21 — lessons
    s = new()
    header(s, 20, "Lessons learned", "What this project taught us", "Five lessons we would carry into the next project")
    cx, cy = 2.85, 4.25
    cols = [BLUE, SKY, AMBER, ORANGE, PINK]
    Ro = hub(s, cx, cy, 1.55, "Lessons", [(-80 + i * 32, -80 + i * 32 + 29, cols[i]) for i in range(5)], lsize=22)
    les = [("What one sample is matters most", "whole page 70% → patches 95%, same CNN and classifier"),
           ("Many weak voters make a strong page", "62.8% per patch → 95% per page"),
           ("Split by page, or the score lies", "all patches of a page must stay on one side"),
           ("Simple models win on small data", "Logistic Regression and LDA beat boosting and MLP"),
           ("Check the fit, not just the score", "the gap rule flagged AdaBoost as overfitting")]
    for i, (t, d) in enumerate(les):
        y = 1.6 + i * 1.07; yc = y + 0.475
        dy = yc - cy; x0 = cx + math.sqrt(max(Ro * Ro - dy * dy, 0.01))
        line(s, x0, yc, 5.9, yc); dot(s, x0, yc, 0.1, LINE)
        pill(s, 5.9, y, 6.85, 0.95, cols[i], f"0{i + 1}", t, [d], tsize=15.5, bsize=12.5, bullet=False)
    wrap(s, 21)

    # 22 — achievements
    s = new()
    header(s, 21, "Achievements", "What we built and reached", "From raw photographs to a working, tested system")
    ach = [(BLUE, "95.0%", "Writer identification", "38 of 40 unseen pages · AlexNet + Logistic Regression"),
           (SKY, "92.0%", "Cross-validated", "Stratified Group 5-fold over all 200 pages"),
           (AMBER, "340", "Configurations compared", "5 CNNs × 17 classifiers × 4 tuning methods"),
           (ORANGE, "3,974", "Handwriting patches", "224 × 224 at full resolution from 200 pages"),
           (PINK, "0.960", "Verification AUC", "10 writers never seen in training · 1,225 pairs"),
           (PURPLE, "Live", "Web demo", "identify a page or compare two pages in the browser")]
    for i, (col, v, t, d) in enumerate(ach):
        r, c = divmod(i, 3)
        x, y = 0.6 + c * 4.1, 1.6 + r * 2.7
        rrect(s, x, y, 3.95, 2.5, col, r=0.08, angle=45)
        text(s, x + 0.3, y + 0.2, 3.4, 0.85, v, size=36, bold=True, font=SEMI, color=WHITE)
        text(s, x + 0.3, y + 1.1, 3.4, 0.4, t, size=16, bold=True, font=SEMI, color=WHITE)
        text(s, x + 0.3, y + 1.55, 3.4, 0.8, d, size=12.5, color=WHITE)
        shp(s, MSO_SHAPE.OVAL, x + 3.25, y + 0.25, 0.45, 0.45, None, WHITE, lw=1.5)
        text(s, x + 3.25, y + 0.25, 0.45, 0.45, "✓", size=13, bold=True, color=WHITE, align=CENTER, anchor=MID)
    wrap(s, 22)

    # 23 — photograph → prediction
    s = new()
    header(s, 22, "The full pipeline", "From photograph to prediction", "What happens when the system receives a new page")
    cols = [BLUE, SKY, AMBER, ORANGE, PINK]
    pst = [("Photograph", "a page of handwriting on ruled paper"), ("Cut", "≈20 full-resolution 224 × 224 patches with the most ink"),
           ("Describe", "AlexNet FC7 → 4,096 numbers → scale → PCA 64"), ("Score", "Logistic Regression: 40 writer probabilities per patch"),
           ("Decide", "average over the page → the most likely writer")]
    for i, (t, d) in enumerate(pst):
        x = 0.6 + i * 2.48; xc = x + 1.15; col = cols[i]
        rrect(s, x, 1.6, 2.3, 2.55, PANEL, EDGE, r=0.06)
        if i == 0: fit_pic(s, FIG / "v4_page_AB_4.jpg", x + 0.15, 1.75, 2.0, 2.25, border=LINE)
        elif i == 1: fit_pic(s, hero, x + 0.15, 1.75, 2.0, 2.25, border=LINE)
        elif i == 2: pic(s, patch_png(HERO_PATCH), x + 0.2, 1.82, 1.9, 1.9, border=AMBER[0], lw=2)
        elif i == 3:
            for j, (wn, v) in enumerate([("AB", 0.642), ("AE", 0.057), ("F", 0.040), ("W", 0.034), ("X", 0.033)]):
                yy = 1.85 + j * 0.42
                text(s, x + 0.15, yy, 0.42, 0.32, wn, size=11, bold=True, color=TEXT, font=MONO, anchor=MID)
                bw = max(1.1 * v / 0.642, 0.06)
                rrect(s, x + 0.6, yy + 0.04, bw, 0.24, AMBER if j == 0 else GRAY, r=0.5, angle=0)
                text(s, x + 0.68 + bw, yy, 0.5, 0.32, f"{v * 100:.0f}%", size=10, color=AMBER[0] if j == 0 else MUTED, anchor=MID)
        else:
            shp(s, MSO_SHAPE.OVAL, xc - 0.8, 2.08, 1.6, 1.6, PINK, WHITE, lw=2, angle=45)
            text(s, xc - 0.8, 2.08, 1.6, 1.6, [[("AB", {"size": 30, "bold": True, "font": SEMI})], [("✓ writer", {"size": 12})]],
                 color=WHITE, align=CENTER, anchor=MID)
        line(s, xc, 4.15, xc, 4.5, color=LINE)
        num_circle(s, xc, 4.85, 0.7, f"0{i + 1}", col, size=14)
        if i < 4: line(s, xc + 0.4, 4.85, xc + 2.08, 4.85, dash=True, arrow=True)
        text(s, x, 5.35, 2.3, 0.4, t, size=16, bold=True, font=SEMI, align=CENTER, color=col[0])
        text(s, x + 0.05, 5.8, 2.2, 1.1, d, size=12.5, align=CENTER, color=TEXT)
    wrap(s, 23)

    # 24 — conclusion
    s = new()
    header(s, 23, "Conclusion", "Patches that vote: from 70% to 95%", "Strengths, limitations and next steps")
    sides = [(0.6, BLUE, "STRENGTHS", "✓", ["95% of unseen pages identified (38 / 40)", "92% in stratified group 5-fold CV",
                                            "Verification works for new writers (AUC 0.96)", "Honest split by page — no leakage"]),
             (6.8, ORANGE, "LIMITATIONS", "✕", ["Small test set (40 pages)", "Same pen, paper and camera per writer",
                                               "Closed set: only 40 known writers", "Best model picked from many"])]
    for (x0, col, head, ic, rows) in sides:
        right = head == "LIMITATIONS"
        rrect(s, x0, 1.78, 5.95, 0.26, col, r=0.5, angle=0)
        rrect(s, x0 + 5.95 / 2 - 1.0, 1.6, 2.0, 0.62, col, WHITE, r=0.5, lw=1.5, angle=0)
        text(s, x0 + 5.95 / 2 - 1.0, 1.6, 2.0, 0.62, head, size=13, bold=True, font=SEMI, color=WHITE, align=CENTER, anchor=MID)
        for i, r in enumerate(rows):
            y = 2.4 + i * 0.58
            shp(s, MSO_SHAPE.RECTANGLE, x0, y, 5.95, 0.5, (col[1], col[0]) if right else col, angle=0)
            cxx = x0 + 5.95 - 0.33 if right else x0 + 0.33
            shp(s, MSO_SHAPE.OVAL, cxx - 0.18, y + 0.07, 0.36, 0.36, None, WHITE, lw=1.5)
            text(s, cxx - 0.18, y + 0.07, 0.36, 0.36, ic, size=12, bold=True, color=WHITE, align=CENTER, anchor=MID)
            if right: line(s, x0 + 5.3, y + 0.25, x0 + 4.75, y + 0.25, color=WHITE, lw=2, arrow=True)
            else: line(s, x0 + 0.65, y + 0.25, x0 + 1.2, y + 0.25, color=WHITE, lw=2, arrow=True)
            text(s, x0 + (0.3 if right else 1.4), y, 4.25, 0.5, r, size=14, color=WHITE,
                 align=RIGHT if right else PP_ALIGN.LEFT, anchor=MID)
    text(s, 0.6, 4.85, 4, 0.35, "Next steps", size=15, bold=True, font=SEMI, color=AMBER[0])
    for i, (col, t) in enumerate([(SKY, "More writers, pens and papers"), (AMBER, "Fine-tune the CNN on handwriting"),
                                  (PURPLE, "Test on public benchmarks")]):
        x = 0.6 + i * 4.1
        rrect(s, x, 5.3, 3.95, 0.7, PANEL2, col[0], r=0.5, lw=1.5)
        num_circle(s, x + 0.38, 5.65, 0.5, f"{i + 1}", col, size=12)
        text(s, x + 0.75, 5.3, 3.1, 0.7, t, size=13.5, color=TEXT, anchor=MID)
    rrect(s, 0.6, 6.25, 12.15, 0.7, PANEL, EDGE, r=0.3)
    text(s, 0.85, 6.25, 11.7, 0.7, [[("Takeaway:  ", {"bold": True, "color": SKY[0]}),
         ("cutting the page into full-resolution patches and letting them vote turned a 70% idea into a 95% system.", {})]],
         size=14, anchor=MID)
    wrap(s, 24)

    # 25 — references
    s = new()
    header(s, 24, "References", "The work we build on", "Papers and tools used in this project")
    refs = [("Krizhevsky et al. (2012)", "ImageNet classification with deep CNNs (AlexNet). NeurIPS."),
            ("Simonyan & Zisserman (2015)", "Very deep convolutional networks (VGG). ICLR."),
            ("He et al. (2016)", "Deep residual learning for image recognition (ResNet). CVPR."),
            ("Sandler et al. (2018)", "MobileNetV2: inverted residuals and linear bottlenecks. CVPR."),
            ("Tan & Le (2019)", "EfficientNet: rethinking model scaling for CNNs. ICML."),
            ("Bulacu & Schomaker (2007)", "Text-independent writer identification and verification. TPAMI."),
            ("Pedregosa et al. (2011)", "Scikit-learn: machine learning in Python. JMLR."),
            ("Akiba et al. (2019)", "Optuna: a next-generation hyperparameter optimization framework. KDD.")]
    cols8 = [BLUE, SKY, AMBER, ORANGE, PINK, PURPLE, BLUE, SKY]
    for k, (a, t) in enumerate(refs):
        c, r = divmod(k, 4)
        x, y = 0.6 + c * 6.2, 1.65 + r * 1.05
        rrect(s, x, y, 5.95, 0.88, PANEL2, EDGE, r=0.2)
        num_circle(s, x + 0.45, y + 0.44, 0.58, f"{k + 1}", cols8[k], size=13)
        text(s, x + 0.9, y + 0.06, 4.95, 0.76, [[(a, {"bold": True, "font": SEMI, "color": cols8[k][0]})], [(t, {})]],
             size=12, color=TEXT, anchor=MID)
    text(s, 0.6, 6.0, 4, 0.35, "Tools", size=14, bold=True, font=SEMI, color=SKY[0])
    for i, (t, col) in enumerate([("PyTorch · torchvision", BLUE), ("scikit-learn", SKY), ("Optuna", AMBER),
                                  ("XGBoost · LightGBM · CatBoost", ORANGE), ("Pillow · NumPy · pandas", PURPLE)]):
        x = [0.6, 3.05, 5.05, 6.85, 10.15][i]; w = [2.3, 1.85, 1.65, 3.15, 2.6][i]
        rrect(s, x, 6.4, w, 0.5, col, r=0.5, angle=0)
        text(s, x, 6.4, w, 0.5, t, size=12, bold=True, color=WHITE, align=CENTER, anchor=MID)
    wrap(s, 25)

    # 26 — thank you
    s = new()
    text(s, 0.6, 2.2, 7, 0.35, "WRITER IDENTIFICATION  ·  A RESEARCH JOURNEY", size=14, color=SKY[0], font=MONO, bold=True)
    text(s, 0.6, 2.65, 7.5, 1.3, "Thank you", size=64, font=SEMI)
    text(s, 0.6, 4.05, 6.6, 0.9, "We are happy to take your questions — and to run the live demo on any page you choose.", size=18, color=MUTED)
    patch_strip(s, 0.6, 5.3, 0.62, [2, 6, 7, 9, 11, 14, 16], gap=0.1, border=SKY[0])
    hub(s, 9.95, 3.75, 1.85, "Questions?", ring6, lsize=22, outline=(200, 160))
    wrap(s, 26)

    return S


# ───────────────────────── morph, 3D, transitions, motion (v3 engine) ─────────────────────────
def finish(S):
    for i, s in enumerate(S):
        if i not in (0, 5, 7, 16, 25):
            name_header(s)
    for i in (0, 5, 7, 16, 25):
        name_hub(S[i])
    for i, s in enumerate(S):
        apply3d(s, tilt_hub=i in (0, 5, 7, 16, 25))
    M = "morph"
    #       transition                                    default, axis, bin, step, round-shape effect
    plan = {0: (("flythrough", 'dir="in" hasBounce="1"'), ("float", "y", .5, 230, "spin")),
            1: (M, ("zoom", "x", .9, 160, "spin")),
            2: (M, ("flyR", "y", .9, 240, "zoom")),
            3: (("conveyor", 'dir="l"'), ("float", "y", .9, 200, "zoom")),
            4: (("honeycomb", ""), ("zoom", "x", 1.2, 200, "spin")),
            5: (("prism", 'dir="l"'), ("flyR", "y", .7, 220, "spin")),
            6: (M, ("zoom", "x", 1.2, 220, "zoom")),
            7: (("prism", 'dir="r"'), ("flyR", "y", .7, 220, "spin")),
            8: (("honeycomb", ""), ("flyR", "y", .9, 200, "zoom")),
            9: (M, ("zoom", "x", 1.0, 200, "spin")),
            10: (M, ("zoom", "y", .55, 120, "zoom")),
            11: (("conveyor", 'dir="l"'), ("rise", "x", 1.5, 200, "zoom")),
            12: (M, ("flyL", "y", .9, 220, "zoom")),
            13: (M, ("flyR", "y", .9, 200, "zoom")),
            14: (M, ("float", "y", .6, 180, "spin")),
            15: (("conveyor", 'dir="r"'), ("rise", "x", 1.2, 180, "zoom")),
            16: (("prism", 'dir="l"'), ("flyR", "y", .7, 220, "spin")),
            17: (M, ("float", "y", .7, 200, "zoom")),
            18: (M, ("zoom", "x", 1.0, 200, "spin")),
            19: (("honeycomb", ""), ("rise", "x", 1.2, 220, "zoom")),
            20: (M, ("flyR", "y", .9, 220, "zoom")),
            21: (("conveyor", 'dir="l"'), ("zoom", "x", 1.5, 180, "spin")),
            22: (M, ("rise", "x", 1.2, 220, "zoom")),
            23: (M, ("float", "y", .5, 160, "zoom")),
            24: (M, ("flyL", "y", .9, 180, "zoom")),
            25: (("vortex", 'dir="r"'), ("float", "y", .6, 260, "spin"))}
    for i, (tr, (eff, axis, b, step, rnd)) in plan.items():
        s = S[i]
        clear_transition(s)
        is_morph = tr == M
        if is_morph: morph(s)
        else: transition(s, tr[0], tr[1], p14=True, dur=1800)
        animate(s, eff, axis, b, step, rnd, skip_named=is_morph, header_fade=not is_morph)


def write_speeches():
    titles = {1: "Title", 2: "The journey at a glance", 3: "The problem", 4: "Research gap & what is new", 5: "Dataset",
              6: "Era 1 — whole page", 7: "Whole-page baseline", 8: "Era 2 — patches", 9: "One page 1/3 — page to patches",
              10: "One page 2/3 — one patch to probabilities", 11: "One page 3/3 — twenty patches vote", 12: "Testing protocol",
              13: "17-classifier sweep", 14: "Headline result", 15: "Learning curve", 16: "Five CNNs", 17: "Era 3 — beyond",
              18: "Meta model", 19: "Verification & live demo", 20: "How we measure", 21: "Lessons learned", 22: "Achievements",
              23: "Photograph to prediction", 24: "Conclusion", 25: "References", 26: "Thank you / questions"}
    out = ["# Team speeches — Handwriting Biometrics (research journey, v4)", "",
           "Same text as the speaker notes in `Team_Presentation_Handwriting_Biometrics_v4.pptx`.",
           "About 1–1.5 minutes per slide (≈30 minutes plus questions). Replace the [brackets] with your names.", ""]
    for spk, rng in [("Opening (all)", range(1, 2)), ("Speaker 1 — journey, problem, data, era 1", range(2, 9)),
                     ("Speaker 2 — one page start to finish, protocol, results", range(9, 17)),
                     ("Speaker 3 — beyond, lessons, conclusion", range(17, 26)), ("All", range(26, 27))]:
        out += ["---", "", f"## {spk}", ""]
        for i in rng: out += [f"### Slide {i}: {titles[i]}", "", SPEECH[i], ""]
    (HERE / "Team_Speeches_v4.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    S = build()
    finish(S)
    prs.save(OUT)
    write_speeches()
    print("saved", OUT, len(S), "slides")
