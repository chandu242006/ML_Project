"""
Team presentation v3 = the v2 infographic deck + Morph, 3D and motion.

  * Morph transitions: shapes with the same "!!name" glide/resize between slides
    (title ring hub -> intro hub, team pills -> intro pills -> Identify/Verify cards -> columns, ...)
  * 3D: bevelled, lit, shadowed shapes; the title / thank-you ring hub is tilted in perspective
  * Motion: every slide's components animate in automatically (staggered fly / float / zoom / spin / wipe)
  * Creative 3D transitions at speaker changes (fly-through, honeycomb, conveyor, prism, vortex)

Builds  handwriting_biometric/Team_Presentation_Handwriting_Biometrics_v3.pptx   (v2 is left untouched)
Run:    python presentation\\build_team_deck_v3.py
"""
import sys
from pathlib import Path
from itertools import count
from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_team_deck_v2 as V                      # noqa: E402  (reuses the v2 slide builder)
from pptx import Presentation                       # noqa: E402
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE  # noqa: E402
from pptx.enum.dml import MSO_FILL                  # noqa: E402
from pptx.oxml.ns import qn                         # noqa: E402

OUT = V.PROJ / "Team_Presentation_Handwriting_Biometrics_v3.pptx"
EMU = 914400
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS, P14_NS, MC_NS = V.P_NS, V.P14_NS, V.MC_NS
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

# ───────────── build ─────────────
def build():
    V.OUT = OUT
    V.build()                                   # the v2 slides, saved under the v3 name
    prs = Presentation(OUT)
    S = list(prs.slides)
    G, SO, NB = MSO_FILL.GRADIENT, MSO_FILL.SOLID, MSO_FILL.BACKGROUND
    RR, OV, RE = MSO_SHAPE.ROUNDED_RECTANGLE, MSO_SHAPE.OVAL, MSO_SHAPE.RECTANGLE
    for i in range(1, 10): name_header(S[i])

    # morph chains — same "!!name" on consecutive slides = the shape flies / resizes / recolours
    name_hub(S[0]); name_hub(S[10]); name_hub(S[1])
    name(sel(S[0], RR, G), ["!!p0", "!!p1", "!!p2"]);              name(sel(S[0], OV, SO, .2, 1.0, True), ["!!c0", "!!c1", "!!c2"])
    name(sel(S[1], RR, G), ["!!p0", "!!p1", "!!p2", "!!p3"]);      name(sel(S[1], OV, SO, .2, 1.0, True), ["!!c0", "!!c1", "!!c2", "!!c3"])
    name(sel(S[2], RR, G), ["!!p0", "!!p1", "!!p3"]);              name(sel(S[2], OV, G), ["!!c0", "!!c1", "!!c2"])
    cols = sel(S[3], RE, G)
    for c in cols: to_round_rect(c)
    name(cols, ["!!p0", "!!p1", "!!p3"]);                          name(sel(S[3], OV, G), ["!!c0", "!!c1", "!!c2"])
    name(sel(S[5], RR, G), ["!!q0", "!!q1", "!!q2", "!!q3"])
    g7 = sel(S[6], RR, G)                                           # decision, input, output, 4 tiles, 3 stat pills
    name([g7[1], g7[0], g7[2], g7[-1]], ["!!q0", "!!q1", "!!q2", "!!q3"])
    name(sel(S[7], OV, SO, .5, 1.0, True), ["!!r0", "!!r1", "!!r2", "!!r3"]); name(sel(S[7], RR, SO), ["!!r_panel"])
    name(sel(S[8], OV, G), ["!!r0", "!!r1", "!!r2", "!!r3"]);      name(sel(S[8], RR, G), ["!!r_panel"])
    m9 = sel(S[8], RR, SO)                                          # page A, page B, demo cmd, 4 metric boxes
    name(m9[3:5], ["!!t0", "!!t1"])
    g10 = sel(S[9], RR, G)                                          # bar, STRENGTHS, bar, LIMITATIONS
    name([g10[1], g10[3]], ["!!t0", "!!t1"]);                       name(sel(S[9], OV, NB), ["!!r0", "!!r1", "!!r2", "!!r3"])

    # 3D
    for i, s in enumerate(S):
        apply3d(s, tilt_hub=i in (0, 10))

    # transitions + motion            (default effect, axis, bin, step, effect for round shapes)
    plan = {
        0: (("flythrough", 'dir="in" hasBounce="1"'), ("float", "y", .5, 230, "spin")),
        1: ("morph", ("flyR", "y", .9, 260, "zoom")),
        2: ("morph", ("zoom", "x", .9, 230, "spin")),
        3: ("morph", ("rise", "x", 1.2, 200, "zoom")),
        4: (("honeycomb", ""), ("zoom", "x", .9, 200, "spin")),
        5: (("conveyor", 'dir="l"'), ("rise", "x", 1.3, 260, "zoom")),
        6: ("morph", ("float", "y", .7, 260, "zoom")),
        7: (("prism", 'dir="l"'), ("flyL", "y", .7, 220, "spin")),
        8: ("morph", ("zoom", "x", 1.0, 200, "spin")),
        9: ("morph", ("float", "y", .5, 160, "zoom")),
        10: (("vortex", 'dir="r"'), ("float", "y", .6, 260, "spin")),
    }
    for i, (tr, (eff, axis, b, step, rnd)) in plan.items():
        s = S[i]
        clear_transition(s)
        is_morph = tr == "morph"
        if is_morph: morph(s)
        else: V.transition(s, tr[0], tr[1], p14=True, dur=1800)
        animate(s, eff, axis, b, step, rnd, skip_named=is_morph, header_fade=not is_morph)
    prs.save(OUT)
    print("saved", OUT)

if __name__ == "__main__":
    build()
