"""
Step 2 of the presentation: builds Writer_Identification_ML_Presentation.pptx (python-pptx).
Reads presentation/deck_data.json + figures from make_figures.py; existing project files are only read.

Run:  python presentation\\build_deck.py
"""
import json
import os
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np
import pandas as pd
from lxml import etree
from PIL import Image, ImageDraw
from pptx.oxml.ns import qn
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FIG = HERE / "figures"
OUT = Path(os.environ.get("DECK_OUT", PROJ / "Writer_Identification_ML_Presentation.pptx"))
D = json.load(open(HERE / "deck_data.json"))

# ── Palette: ink, blue ink, red correction pen ──
INK, BLUE, RED = RGBColor(0x1C, 0x2B, 0x39), RGBColor(0x2E, 0x86, 0xAB), RGBColor(0xD1, 0x49, 0x5B)
MUTED, LIGHT, TINT_RED = RGBColor(0x5B, 0x6B, 0x7B), RGBColor(0xEE, 0xF3, 0xF7), RGBColor(0xFB, 0xE7, 0xEA)
WHITE, GRID, GREEN, AMBER = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xD9, 0xE1, 0xE8), RGBColor(0x2A, 0x9D, 0x8F), RGBColor(0xC9, 0x82, 0x1E)
PALE_BLUE = RGBColor(0xBF, 0xDC, 0xEB)
HEAD, BODY = "Cambria", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ── backgrounds: rendered once as images (gradients + soft glows + paper texture) ──
BGW, BGH = 2667, 1500
_yy, _xx = np.mgrid[0:BGH, 0:BGW].astype(np.float32)


def _gradient(c0, c1):
    t = (_xx / BGW * 0.6 + _yy / BGH * 0.4)[..., None]
    return np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t


def _glow(img, cx, cy, radius, color, alpha):
    d2 = ((_xx - cx * BGW) ** 2 + (_yy - cy * BGH) ** 2) / (radius * BGW) ** 2
    a = (alpha * np.exp(-2.5 * d2))[..., None]
    return img * (1 - a) + np.array(color, np.float32) * a


def _finish(img, path, grain):
    rng = np.random.default_rng(7)
    img = img + rng.normal(0, grain, img.shape[:2])[..., None]   # fine grain avoids gradient banding
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path, quality=93)


def make_backgrounds():
    # dark: deep ink, blue + red-pen glows, faint ruled lines, ghost handwriting from a dataset page
    img = _gradient((12, 21, 32), (31, 50, 68))
    img = _glow(img, 0.10, 1.02, 0.60, (46, 134, 171), 0.42)
    img = _glow(img, 0.98, -0.04, 0.38, (209, 73, 91), 0.20)
    img = _glow(img, 0.80, 0.95, 0.40, (46, 134, 171), 0.12)
    for y in range(96, BGH, 66):
        img[y:y + 2] = img[y:y + 2] * 0.955 + 255 * 0.045
    src = Image.open(next((PROJ / "dataset" / "done" / "M").glob("page_2.*"))).convert("L")
    src = src.resize((int(src.width * BGH * 1.15 / src.height), int(BGH * 1.15))).rotate(-5, expand=True, fillcolor=255)
    ink = (np.asarray(src, np.float32) < 140).astype(np.float32)
    layer = np.zeros((BGH, BGW), np.float32)
    h_, w_ = min(BGH, ink.shape[0]), min(BGW, ink.shape[1])
    layer[:h_, :w_] = ink[(ink.shape[0] - h_) // 2:(ink.shape[0] - h_) // 2 + h_, :w_]
    a = (layer * 0.055)[..., None]
    img = img * (1 - a) + 255 * a
    _finish(img, FIG / "bg_dark.jpg", 1.6)
    # light: soft paper gradient with gentle blue / rose glows (cards float on top in white)
    img = _gradient((251, 252, 254), (225, 234, 241))
    img = _glow(img, 1.02, 1.08, 0.55, (186, 216, 232), 0.55)
    img = _glow(img, 0.93, -0.06, 0.30, (250, 222, 228), 0.55)
    img = _glow(img, 0.18, 0.12, 0.50, (255, 255, 255), 0.55)
    _finish(img, FIG / "bg_light.jpg", 0.9)


make_backgrounds()


# ── helpers ──
def bg(slide, color):
    """Picture background (not a selectable shape): dark for INK slides, light otherwise."""
    path = FIG / ("bg_dark.jpg" if color == INK else "bg_light.jpg")
    _, rId = slide.part.get_or_add_image_part(str(path))
    cSld = slide._element.find(qn("p:cSld"))
    old = cSld.find(qn("p:bg"))
    if old is not None: cSld.remove(old)
    bg_el = etree.Element(qn("p:bg")); cSld.insert(0, bg_el)
    bgPr = etree.SubElement(bg_el, qn("p:bgPr"))
    bf = etree.SubElement(bgPr, qn("a:blipFill"), dpi="0", rotWithShape="1")
    etree.SubElement(bf, qn("a:blip")).set(qn("r:embed"), rId)
    etree.SubElement(bf, qn("a:srcRect"))
    etree.SubElement(etree.SubElement(bf, qn("a:stretch")), qn("a:fillRect"))
    etree.SubElement(bgPr, qn("a:effectLst"))


def soft_shadow(shape, alpha=13, blur=18, dist=5):
    """Soft drop shadow (python-pptx has no API for it)."""
    spPr = shape._element.spPr
    eff = spPr.find(qn("a:effectLst"))
    if eff is None: eff = etree.SubElement(spPr, qn("a:effectLst"))
    for c in list(eff): eff.remove(c)
    sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad=str(int(blur * 12700)), dist=str(int(dist * 12700)),
                          dir="5400000", algn="t", rotWithShape="0")
    etree.SubElement(etree.SubElement(sh, qn("a:srgbClr"), val="1C2B39"), qn("a:alpha"), val=str(alpha * 1000))


def transparent_chart(chart):
    """No chart/plot-area fill, so the white card behind the chart shows through."""
    cs = chart._chartSpace
    for parent, after in ((cs, cs.find(qn("c:chart"))), (cs.find(qn("c:chart")).find(qn("c:plotArea")), None)):
        sp = parent.find(qn("c:spPr"))
        if sp is not None: parent.remove(sp)
        sp = etree.Element(qn("c:spPr"))
        etree.SubElement(sp, qn("a:noFill"))
        etree.SubElement(etree.SubElement(sp, qn("a:ln")), qn("a:noFill"))
        if after is not None:
            parent.insert(list(parent).index(after) + 1, sp)
        else:
            ext = parent.find(qn("c:extLst"))
            parent.insert(list(parent).index(ext), sp) if ext is not None else parent.append(sp)


def card(slide, x, y, w, h, pad=0.12):
    """White floating card; returns the inner rectangle for the content placed on it."""
    box(slide, x, y, w, h, fill=WHITE, radius=0.04)
    return x + pad, y + pad, w - 2 * pad, h - 2 * pad


def text(slide, x, y, w, h, paras, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space_after=6, name=None):
    """paras: str | list of paragraphs; a paragraph is str | list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name: tb.name = name
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, p in enumerate([paras] if isinstance(paras, str) else paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align; para.space_after = Pt(space_after)
        for t, o in ([(p, {})] if isinstance(p, str) else p):
            r = para.add_run(); r.text = t
            r.font.size = Pt(o.get("size", size)); r.font.bold = o.get("bold", bold)
            r.font.italic = o.get("italic", False); r.font.name = o.get("font", font)
            r.font.color.rgb = o.get("color", color)
    return tb


def title(slide, t, dark=False):
    text(slide, 0.6, 0.42, 12.1, 0.8, t, size=34, bold=True, font=HEAD, color=WHITE if dark else INK,
         anchor=MSO_ANCHOR.MIDDLE, name="Title")


def box(slide, x, y, w, h, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, line=None, name=None):
    is_card = shape == MSO_SHAPE.ROUNDED_RECTANGLE
    if is_card and fill == LIGHT: fill = WHITE   # grey cards become white cards floating on the background
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if is_card: s.adjustments[0] = radius
    s.fill.solid(); s.fill.fore_color.rgb = fill
    if line: s.line.color.rgb = line; s.line.width = Pt(1.25)
    else: s.line.fill.background()
    s.shadow.inherit = False
    if is_card and min(w, h) > 0.4: soft_shadow(s)
    if name: s.name = name
    return s


def badge(slide, x, y, label, d=0.46, fill=INK, size=14):
    c = box(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    tf = c.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = str(label); r.font.size = Pt(size); r.font.bold = True
    r.font.color.rgb = WHITE; r.font.name = BODY
    return c


def arrow(slide, x, y, w, h, kind=MSO_SHAPE.RIGHT_ARROW, color=BLUE):
    return box(slide, x, y, w, h, fill=color, shape=kind)


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


def style_chart(chart, title_text=None, legend=True, y_max=None, y_title=None, x_title=None, size=11):
    chart.font.name = BODY; chart.font.size = Pt(size); chart.font.color.rgb = INK
    if title_text:
        chart.has_title = True
        tf = chart.chart_title.text_frame; tf.text = title_text
        f = tf.paragraphs[0].runs[0].font; f.size = Pt(13); f.bold = True; f.color.rgb = INK; f.name = BODY
    else:
        chart.has_title = False
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP; chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(size); chart.legend.font.color.rgb = INK
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = GRID
    va.format.line.fill.background()
    ca.format.line.color.rgb = GRID
    for ax in (va, ca):
        ax.tick_labels.font.size = Pt(size); ax.tick_labels.font.color.rgb = MUTED
    if y_max is not None:
        va.maximum_scale = y_max; va.minimum_scale = 0
    for ax, t in ((va, y_title), (ca, x_title)):
        if t:
            ax.has_title = True; ax.axis_title.text_frame.text = t
            f = ax.axis_title.text_frame.paragraphs[0].runs[0].font
            f.size = Pt(size); f.bold = False; f.color.rgb = MUTED; f.name = BODY


def color_series(chart, colors, labels=True, fmt="0.00", label_size=9):
    plot = chart.plots[0]
    for s, c in zip(plot.series, colors):
        s.format.fill.solid(); s.format.fill.fore_color.rgb = c
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels; dl.number_format = fmt; dl.number_format_is_linked = False
        dl.font.size = Pt(label_size); dl.font.color.rgb = MUTED; dl.position = XL_LABEL_POSITION.OUTSIDE_END


# ── images derived from the dataset (read-only) ──
idx = pd.read_csv(PROJ / "features" / "alexnet_patch_index.csv")
page_path = next((PROJ / "dataset" / "done" / "B").glob("page_1.*"))
page = Image.open(page_path).convert("RGB")
kept = idx[idx["Page"] == "B/page_1"]
ov = Image.new("RGBA", page.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(ov)
for r in kept.itertuples():
    dr.rectangle([r.Left, r.Top, r.Left + 224, r.Top + 224], fill=(46, 134, 171, 40), outline=(46, 134, 171, 255), width=4)
grid_img = Image.alpha_composite(page.convert("RGBA"), ov).convert("RGB")
grid_img.thumbnail((900, 1400)); grid_img.save(FIG / "page_grid.png")
w, h = page.size; s = 256 / min(w, h)
small = page.resize((round(w * s), round(h * s)), Image.BILINEAR)
l, t = (small.width - 224) // 2, (small.height - 224) // 2
small.crop((l, t, l + 224, t + 224)).save(FIG / "before_input.png")
p0 = kept.sort_values("Patch").iloc[0]
page.crop((p0.Left, p0.Top, p0.Left + 224, p0.Top + 224)).save(FIG / "patch_example.png")

T = {r["clf"]: r for r in D["table"]}
best = D["table"][0]

# ════════════════ Title ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, INK)
text(sl, 0.7, 1.6, 7.2, 0.4, "MACHINE LEARNING  ·  PROJECT PRESENTATION", size=14, color=PALE_BLUE, bold=True)
text(sl, 0.7, 2.15, 7.2, 2.0, "Writer Identification from Handwritten Pages", size=44, bold=True, font=HEAD,
     color=WHITE, name="Title")
text(sl, 0.7, 4.35, 6.9, 1.2, "Patch-based AlexNet features with 17 machine-learning classifiers "
     "and overfitting-aware hyperparameter tuning", size=18, color=PALE_BLUE)
soft_shadow(sl.shapes.add_picture(str(FIG / "page_grid.png"), Inches(8.55), Inches(0.55), height=Inches(6.4)),
            alpha=55, blur=32, dist=10)
notes(sl, "Title. The picture shows one page from our dataset with the 224x224 handwriting patches "
          "(blue squares) that AlexNet sees in the final method.")

# ════════════════ 1. Background ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Background")
rows = [("Handwriting is a behavioural biometric",
         "Every writer has a stable style: letter shapes, slant, spacing and stroke pressure."),
        ("Writer identification",
         "Given a handwritten page, decide which known writer produced it (a 40-class problem here)."),
        ("Where it is used",
         "Forensic document examination, verification of disputed documents, archives and exam scripts."),
        ("Our approach",
         "Pre-trained AlexNet (ImageNet) as a feature extractor + classical ML classifiers on top.")]
for i, (h_, b_) in enumerate(rows):
    y = 1.55 + i * 1.32
    badge(sl, 0.65, y + 0.05, i + 1, fill=BLUE)
    text(sl, 1.35, y, 6.0, 0.4, h_, size=18, bold=True)
    text(sl, 1.35, y + 0.42, 6.0, 0.8, b_, size=15, color=MUTED)
stats = [("40", "writers"), ("200", "scanned pages\n(5 per writer)"), ("4,096", "AlexNet features\nper image"),
         ("17", "classifiers\ncompared")]
for i, (n, lab) in enumerate(stats):
    x, y = 7.85 + (i % 2) * 2.55, 1.6 + (i // 2) * 2.6
    box(sl, x, y, 2.3, 2.3, fill=LIGHT)
    text(sl, x, y + 0.35, 2.3, 0.9, n, size=48, bold=True, font=HEAD, color=INK, align=PP_ALIGN.CENTER)
    text(sl, x + 0.15, y + 1.3, 2.0, 0.8, lab, size=14, color=MUTED, align=PP_ALIGN.CENTER)
notes(sl, "Handwriting is a behavioural biometric. Writer identification means: given a page, which of "
          "the known writers wrote it? Our dataset has 40 writers with 5 scanned pages each, 200 pages in "
          "total. We use a pre-trained AlexNet as a fixed feature extractor (4096-D FC7 vector) and compare "
          "17 classical machine-learning classifiers on these features.")

# ════════════════ 2. Motivation ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Motivation of the current study")
probs = [("≈100% vs ≤ 70%", "training vs test accuracy in our first run: 15 of 17 classifiers memorised the training pages"),
         ("4 images", "per writer for training: far too few for 40 classes"),
         ("~1 px strokes", "after shrinking a full page to AlexNet's 224×224 input: the writing style is lost"),
         ("No new data", "only the existing 200 pages are available")]
for i, (big, small_) in enumerate(probs):
    y = 1.5 + i * 1.33
    box(sl, 0.6, y, 6.5, 1.15, fill=TINT_RED if i == 0 else LIGHT)
    text(sl, 0.85, y + 0.12, 6.0, 0.5, big, size=24, bold=True, font=HEAD, color=RED if i == 0 else INK)
    text(sl, 0.85, y + 0.62, 6.1, 0.5, small_, size=14, color=MUTED)
text(sl, 7.6, 1.5, 5.2, 0.4, "What AlexNet actually saw", size=18, bold=True)
for j, (img, cap, col) in enumerate([("before_input.png", "Before: page resized + centre-cropped to 224×224", RED),
                                      ("patch_example.png", "Now: one 224×224 patch at full resolution", GREEN)]):
    x = 7.6 + j * 2.75
    pic = sl.shapes.add_picture(str(FIG / img), Inches(x), Inches(2.05), width=Inches(2.5), height=Inches(2.5))
    pic.line.color.rgb = col; pic.line.width = Pt(2.5)
    soft_shadow(pic, alpha=18, blur=16, dist=5)
    text(sl, x, 4.7, 2.5, 0.8, cap, size=13, color=col, bold=True)
box(sl, 7.6, 5.65, 5.25, 0.95, fill=LIGHT)
text(sl, 7.85, 5.75, 4.85, 0.8, [[("Goal: ", {"bold": True, "color": INK}),
     ("identify the writer reliably from few pages, without overfitting and without collecting new data.",
      {"color": INK})]], size=15, anchor=MSO_ANCHOR.MIDDLE)
notes(sl, "Our first experiments fed each whole page into AlexNet at 224x224. 15 of the 17 classifiers reached "
          "95-100% training accuracy but the best test accuracy was only 70%: classic overfitting. Two reasons: only 4 training images per "
          "writer, and shrinking a page to 224x224 makes the pen strokes about one pixel wide, so the "
          "writer's style disappears (left picture). We could not collect new data, so the study asks how to "
          "use the same 200 pages better.")

# ════════════════ 3. Methodology block diagram ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Methodology: full implementation")
steps = [("Dataset", "200 scanned pages\n40 writers × 5 pages"),
         ("Train / test split", "80:20 BY PAGE\n160 train · 40 test pages\n(1 test page per writer)"),
         ("Patch extraction", "224×224 at full resolution\nruled lines removed\ntop-20 ink patches\n→ 3,974 patches"),
         ("Feature extraction", "AlexNet (ImageNet)\nFC7 layer, no ReLU\n→ 4,096-D vector"),
         ("Pre-processing", "StandardScaler\n+ PCA (32–128 comp.)\nfitted on train folds only"),
         ("17 classifiers", "Linear · Distance · Tree\nEnsemble (bagging, boosting,\nvoting, stacking)\nSVM · NB · MLP"),
         ("Hyperparameter tuning", "Grid · Random · Bayesian\n(Optuna TPE)\nselect best val. acc. with\ntrain–val gap ≤ 0.15"),
         ("Validation", "Group 5-fold &\nStratified Group 5-fold\n(group = page)"),
         ("Page decision", "Soft voting: mean class\nprobability over the\npage's ~20 patches"),
         ("Evaluation", "Accuracy · Precision · Recall\nF1 · ROC-AUC\nConfusion matrix\nTrain acc. & gap")]
novel = {1, 2, 6, 7, 8}   # 0-based: page split, patches, tuning, grouped validation, voting
BW, BH, GAP, X0 = 2.13, 2.15, 0.34, 0.62
cols = [X0 + c * (BW + GAP) for c in range(5)]
pos = [(cols[c], 1.45) for c in range(5)] + [(cols[c], 4.45) for c in range(4, -1, -1)]
for i, ((h_, b_), (x, y)) in enumerate(zip(steps, pos)):
    box(sl, x, y, BW, BH, fill=TINT_RED if i in novel else LIGHT, name=f"Step {i + 1}")
    badge(sl, x + 0.14, y + 0.14, i + 1, d=0.42, fill=RED if i in novel else BLUE, size=13)
    text(sl, x + 0.65, y + 0.14, BW - 0.75, 0.45, h_, size=13.5, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, x + 0.14, y + 0.72, BW - 0.24, BH - 0.8, b_, size=12, color=MUTED, space_after=0)
    if i < 4:
        arrow(sl, x + BW + 0.05, y + BH / 2 - 0.13, GAP - 0.1, 0.26)
    elif i == 4:
        arrow(sl, x + BW / 2 - 0.16, y + BH + 0.1, 0.32, 0.6, kind=MSO_SHAPE.DOWN_ARROW)
    elif i < 9:
        arrow(sl, x - GAP + 0.05, y + BH / 2 - 0.13, GAP - 0.1, 0.26, kind=MSO_SHAPE.LEFT_ARROW)
box(sl, 0.62, 6.85, 0.28, 0.28, fill=TINT_RED, radius=0.2)
text(sl, 1.0, 6.82, 6.0, 0.35, "Steps introduced in this study", size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
notes(sl, "Full pipeline. (1) 200 pages from 40 writers. (2) Split 80:20 by page: each writer gives 4 pages "
          "to training and 1 to testing, so no page is ever in both. (3) Each page is cut into 224x224 patches "
          "at full resolution; printed ruled lines are removed before measuring ink and the 20 most "
          "handwritten patches are kept: 3,974 samples. (4) AlexNet FC7 (no ReLU) gives a 4096-D vector per "
          "patch. (5) StandardScaler + PCA, fitted only on training folds. (6) 17 classifiers. (7) Each tuned "
          "with Grid, Random and Bayesian search; among settings with train-val gap at most 0.15 we pick the "
          "best validation accuracy. (8) All cross-validation is grouped by page. (9) The patches of a page "
          "vote (mean probability) for one writer. (10) Accuracy, precision, recall, F1, ROC-AUC, confusion "
          "matrix, training accuracy and the train-test gap. Red boxes are the steps we introduced.")

# ════════════════ 4. Novelty ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Novelty of our implementation")
cards = [("Full-resolution patches", "224×224 windows cut from the page instead of a shrunken page: "
          "200 → 3,974 samples (~99 per writer) from the same data"),
         ("Ruled-line-aware selection", "Printed lines are removed morphologically before measuring ink, "
          "so only patches with real handwriting are kept"),
         ("Leakage-free evaluation", "Train/test split and every CV fold are grouped by page; patches of one "
          "page never appear on both sides"),
         ("Overfitting-aware tuning", "Grid, Random and Bayesian search choose the best validation accuracy "
          "only among settings with train–val gap ≤ 0.15"),
         ("Page-level soft voting", "Patch probabilities are averaged per page: one decision per page, "
          "robust to individual weak patches"),
         ("Two-level fit diagnosis", "Overfitting / underfitting reported per page and per patch for all "
          "17 classifiers × 4 tuning strategies")]
for i, (h_, b_) in enumerate(cards):
    x, y = 0.6 + (i % 3) * 4.1, 1.5 + (i // 3) * 2.75
    box(sl, x, y, 3.85, 2.45, fill=LIGHT)
    badge(sl, x + 0.25, y + 0.25, i + 1, fill=RED)
    text(sl, x + 0.9, y + 0.25, 2.8, 0.46, h_, size=17, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, x + 0.25, y + 0.95, 3.4, 1.4, b_, size=14, color=MUTED)
notes(sl, "Six things are new compared with our first approach: (1) patches at full resolution multiply the "
          "training data by about 20 without new collection; (2) ruled-line removal so the selected patches "
          "contain handwriting, not printed lines; (3) page-grouped split and cross-validation, so accuracy is "
          "not inflated by patches of the same page in train and test; (4) the tuning objective explicitly "
          "limits the train-validation gap; (5) page-level soft voting; (6) we report fit status (overfit / "
          "good / underfit) at page and patch level for every classifier and tuning strategy.")

# ════════════════ 5a. Results: table ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Results: classifier comparison")
hdr = ["#", "Classifier", "Best tuning", "Train acc\n(page)", "Test acc\n(page)", "Gap\n(page)",
       "Test acc\n(patch)", "F1\n(patch)", "ROC-AUC\n(patch)", "Fit status\n(page)", "Fit status\n(patch)"]
widths = [0.4, 1.95, 1.75, 0.9, 0.9, 0.75, 0.9, 0.75, 0.9, 1.45, 1.45]
card(sl, 0.45, 1.2, 12.4, 5.95)
gf = sl.shapes.add_table(len(D["table"]) + 1, len(hdr), Inches(0.6), Inches(1.35), Inches(sum(widths)), Inches(5.6))
tbl = gf.table; tbl.first_row = True; tbl.horz_banding = False
for j, wd in enumerate(widths): tbl.columns[j].width = Inches(wd)
STATUS = {"GOOD FIT": ("Good fit", GREEN), "GOOD FIT (moderate gap)": ("Good fit (mod.)", GREEN),
          "OVERFITTING": ("Overfitting", RED), "UNDERFITTING": ("Underfitting", AMBER)}


def cell(c, t, size=10.5, bold=False, color=INK, fill=WHITE, align=PP_ALIGN.CENTER):
    c.fill.solid(); c.fill.fore_color.rgb = fill
    c.margin_left = c.margin_right = Inches(0.04); c.margin_top = c.margin_bottom = Inches(0.01)
    c.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = c.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = align; p.text = ""
    r = p.add_run(); r.text = t; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = BODY


for j, hname in enumerate(hdr):
    cell(tbl.cell(0, j), hname, size=10.5, bold=True, color=WHITE, fill=INK)
tbl.rows[0].height = Inches(0.5)
for i, r in enumerate(D["table"], start=1):
    fill = LIGHT if i % 2 == 0 else WHITE
    vals = [str(r["rank"]), r["clf"], r["tuning"].replace("Bayesian Optimization", "Bayesian"),
            f"{r['train_page']:.2f}", f"{r['test_page']:.2f}", f"{r['page_gap']:.2f}", f"{r['test_patch']:.2f}",
            f"{r['f1']:.2f}", f"{r['auc']:.2f}"]
    for j, v in enumerate(vals):
        cell(tbl.cell(i, j), v, fill=fill, bold=(j == 1 and i <= 3),
             align=PP_ALIGN.LEFT if j in (1, 2) else PP_ALIGN.CENTER)
    for j, key in ((9, "status_page"), (10, "status_patch")):
        lab, col = STATUS[r[key]]
        cell(tbl.cell(i, j), lab, fill=fill, color=col, bold=True)
    tbl.rows[i].height = Inches(0.3)
notes(sl, f"All 17 classifiers on the patch features, best of the four tuning strategies each. Logistic "
          f"Regression and LDA identify {best['test_page']:.0%} of the 40 test pages correctly with a page-level "
          f"train-test gap of only {best['page_gap']:.2f}; Stacking and Voting follow at 90% and 88%. At page "
          "level only AdaBoost still overfits. At the stricter single-patch level, the tree and boosting models "
          "(Random Forest, Extra Trees, XGBoost, LightGBM, Gradient Boosting) plus SVM and KNN still memorise "
          "individual patches, although they still identify 88-93% of test pages.")

# ════════════════ 5b. Results: heatmap + confusion matrix ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Results: metric heatmap and confusion matrix")
card(sl, 0.5, 1.3, 6.3, 5.5)
sl.shapes.add_picture(str(FIG / "heatmap.png"), Inches(0.63), Inches(1.4), height=Inches(5.3))
card(sl, 7.05, 1.3, 5.78, 5.5)
sl.shapes.add_picture(str(FIG / "confusion_matrix.png"), Inches(7.05 + (5.78 - 5.3 * 7.2 / 6.6) / 2), Inches(1.4),
                      height=Inches(5.3))
text(sl, 0.5, 6.95, 6.3, 0.35, "All classifiers × metrics (patch-based final run)", size=12, color=MUTED,
     align=PP_ALIGN.CENTER)
text(sl, 7.05, 6.95, 5.78, 0.35, "Confusion matrix: Logistic Regression, 798 test patches", size=12, color=MUTED,
     align=PP_ALIGN.CENTER)
notes(sl, "Left: every classifier against every metric; darker is better. Linear models, Stacking and Voting "
          "are dark across the row. Right: confusion matrix of the best model on the 798 test patches, "
          "normalised per writer. The strong diagonal means most patches go to the right writer; the few "
          "off-diagonal cells are outvoted by the other patches of the page, which is why page accuracy (95%) "
          "is higher than patch accuracy (63%).")

# ════════════════ 5c. Results: ROC + training/testing curves ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Results: ROC curve and training / testing curves")
roc = D["roc"]
xy = XyChartData()
for name_, key in ((f"Per page (AUC {roc['auc_page_micro']:.3f})", "tpr_page"),
                   (f"Per patch (AUC {roc['auc_patch_micro']:.3f})", "tpr_patch")):
    s_ = xy.add_series(name_)
    for fx, ty in zip(roc["fpr"], roc[key]): s_.add_data_point(fx, ty)
s_ = xy.add_series("Chance"); s_.add_data_point(0, 0); s_.add_data_point(1, 1)
cx, cy, cw, chh = card(sl, 0.5, 1.3, 6.05, 5.8)
ch = sl.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(cx), Inches(cy), Inches(cw),
                         Inches(chh), xy).chart
transparent_chart(ch)
style_chart(ch, "ROC curve: Logistic Regression (micro-average, 40 writers)", y_max=1.0,
            y_title="True positive rate", x_title="False positive rate")
ch.category_axis.maximum_scale = 1.0; ch.category_axis.minimum_scale = 0
for s_, col, wd, dash in zip(ch.plots[0].series, (RED, BLUE, MUTED), (2.75, 2.75, 1.25), (None, None, MSO_LINE.DASH)):
    s_.smooth = False; s_.format.line.color.rgb = col; s_.format.line.width = Pt(wd)
    if dash: s_.format.line.dash_style = dash

cd = CategoryChartData()
cd.categories = [f"{c['pages']} page{'s' if c['pages'] > 1 else ''}\n({c['patches']:,} patches)" for c in D["curve"]]
cd.add_series("Training acc. (page)", [c["train_page"] for c in D["curve"]])
cd.add_series("Test acc. (page)", [c["test_page"] for c in D["curve"]])
cd.add_series("Training acc. (patch)", [c["train_patch"] for c in D["curve"]])
cd.add_series("Test acc. (patch)", [c["test_patch"] for c in D["curve"]])
cx, cy, cw, chh = card(sl, 6.78, 1.3, 6.05, 5.8)
ch = sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(cx), Inches(cy), Inches(cw), Inches(chh), cd).chart
transparent_chart(ch)
style_chart(ch, "Training vs testing accuracy (Logistic Regression)", y_max=1.0,
            y_title="Accuracy", x_title="Training pages per writer")
for s_, col, dash in zip(ch.plots[0].series, (RED, RED, BLUE, BLUE), (MSO_LINE.DASH, None, MSO_LINE.DASH, None)):
    s_.smooth = False; s_.format.line.color.rgb = col; s_.format.line.width = Pt(2.5)
    if dash: s_.format.line.dash_style = dash
    s_.marker.format.fill.solid(); s_.marker.format.fill.fore_color.rgb = col; s_.marker.format.line.color.rgb = col
    if dash is None:   # labels on the two test lines only, so nothing overlaps
        dl = s_.data_labels; dl.show_value = True
        dl.number_format = "0.00"; dl.number_format_is_linked = False
        dl.font.size = Pt(10); dl.font.color.rgb = col; dl.font.bold = True
        dl.position = XL_LABEL_POSITION.ABOVE
        if col == RED:   # page line crosses the dashed patch line: place each label clear of it
            for pt_i, pos_ in enumerate((XL_LABEL_POSITION.BELOW, XL_LABEL_POSITION.ABOVE,
                                         XL_LABEL_POSITION.ABOVE, XL_LABEL_POSITION.BELOW)):
                pdl = s_.points[pt_i].data_label
                # per-point labels drop the 0.00 format; round half-up like PowerPoint (0.725 -> 0.73)
                pdl.text_frame.text = str(Decimal(str(D['curve'][pt_i]['test_page'])).quantize(Decimal("0.01"), ROUND_HALF_UP))
                f_ = pdl.text_frame.paragraphs[0].runs[0].font
                f_.size = Pt(10); f_.bold = True; f_.color.rgb = col
                pdl.position = pos_
notes(sl, f"Left: ROC curve of the best model (Logistic Regression, C={D['lr']['C']}, {D['lr']['pca']} PCA "
          f"components), micro-averaged over the 40 writers. Per-page AUC {roc['auc_page_micro']:.3f}, per-patch "
          f"AUC {roc['auc_patch_micro']:.3f} (macro {roc['auc_patch_macro']:.3f}). Right: the same model trained "
          "with 1, 2, 3 and 4 pages per writer. Dashed lines = training, solid = testing. As data grows, patch "
          "training accuracy falls (less memorising) while test accuracy rises, so the train-test gap closes: "
          "more samples per writer is what removes overfitting. Page test accuracy rises from 72.5% to 95%.")

# ════════════════ 5d. Results: before vs after ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Results: before vs after (per test page)")
ba = list(reversed(D["before_after"]))   # bar charts draw the first category at the bottom
cats = [r["clf"] for r in ba]
for k, (ttl, b_key, a_key, mx) in enumerate([
        ("Test accuracy", "before_test", "after_test", 1.0),
        ("Train–test gap (lower = less overfitting)", None, None, 1.0)]):
    cd = CategoryChartData(); cd.categories = cats
    if b_key:
        cd.add_series("Before: whole page 224×224", [r[b_key] for r in ba])
        cd.add_series("After: patches + voting", [r[a_key] for r in ba])
    else:
        cd.add_series("Before: whole page 224×224", [r["before_train"] - r["before_test"] for r in ba])
        cd.add_series("After: patches + voting", [r["after_train"] - r["after_test"] for r in ba])
    cx, cy, cw, chh = card(sl, 0.5 + k * 6.28, 1.3, 6.05, 5.9)
    ch = sl.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(cx), Inches(cy), Inches(cw), Inches(chh), cd).chart
    transparent_chart(ch)
    style_chart(ch, ttl, y_max=mx, size=10)
    color_series(ch, (PALE_BLUE if k == 0 else RGBColor(0xEB, 0xA8, 0xB1), BLUE if k == 0 else RED), label_size=8)
    ch.plots[0].gap_width = 45; ch.plots[0].overlap = -5
    ch.value_axis.tick_labels.number_format = "0.0"; ch.value_axis.tick_labels.number_format_is_linked = False
notes(sl, "Same 17 classifiers, same 40 test pages, before and after. Before = each page shrunk to one 224x224 "
          "image (our original pipeline). After = 224x224 patches at full resolution with page-level voting. "
          "Test accuracy rises for all 17 classifiers (best: 70% -> 95%), and the train-test gap drops from "
          "0.18-0.83 to 0.03-0.21 (13 of 17 classifiers at 0.13 or below).")

# ════════════════ 5e. Results: base + meta model experiment ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Results: base + meta model (blending) experiment")
keep = ["LDA", "Voting", "Logistic Regression", "Extra Trees", "CatBoost", "Random Forest", "XGBoost", "Stacking"]
M = {r["clf"]: r for r in D["meta"]}
cd = CategoryChartData(); cd.categories = keep
cd.add_series("Meta model: inner-CV training acc.", [M[c]["meta_inner_train"] for c in keep])
cd.add_series("Meta model: test acc. (Testing 2, 32)", [M[c]["meta_test"] for c in keep])
cd.add_series("Single model: test acc. (Testing 1, 40)", [M[c]["old_test"] for c in keep])
cx, cy, cw, chh = card(sl, 0.5, 1.3, 8.35, 5.9)
ch = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(cx), Inches(cy), Inches(cw), Inches(chh), cd).chart
transparent_chart(ch)
style_chart(ch, "Meta model vs single model (200 whole-page images)", y_max=1.0, size=11)
color_series(ch, (INK, RED, PALE_BLUE), label_size=9)
ch.plots[0].gap_width = 60; ch.plots[0].overlap = -5
ch.value_axis.tick_labels.number_format = "0.0"; ch.value_axis.tick_labels.number_format_is_linked = False
# split diagram (visual, minimal labels)
# split diagram (visual only)
sx, sy = 9.2, 2.2


def seg(x, y, w, label, fill, color=WHITE, size=14):
    box(sl, x, y, w, 0.72, fill=fill)
    text(sl, x, y, w, 0.72, label, size=size, bold=True, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


seg(sx, sy, 3.65, "200 images", INK, size=15)
arrow(sl, sx + 1.66, sy + 0.8, 0.32, 0.3, kind=MSO_SHAPE.DOWN_ARROW)
seg(sx, sy + 1.2, 2.55, "Training 1 · 160", BLUE)
seg(sx + 2.65, sy + 1.2, 1.0, "Test 1 · 40", PALE_BLUE, color=INK, size=12)
arrow(sl, sx + 1.11, sy + 2.0, 0.32, 0.3, kind=MSO_SHAPE.DOWN_ARROW)
seg(sx, sy + 2.4, 1.95, "Training 2 · 128", BLUE, size=13)
seg(sx + 2.05, sy + 2.4, 0.5, "32", RED, size=13)
box(sl, sx, sy + 3.45, 3.65, 1.05, fill=LIGHT)
text(sl, sx + 0.15, sy + 3.5, 3.4, 0.95, [[("Meta-train: ", {"bold": True}), ("128 + 40 = 168", {})],
                                          [("Meta-test: ", {"bold": True, "color": RED}), ("32", {})]],
     size=14, anchor=MSO_ANCHOR.MIDDLE, space_after=2)
notes(sl, "Faculty's blending scheme on the 200 whole-page images: Training 1 (160) is split into Training 2 "
          "(128, base model) and Testing 2 (32). The meta model (logistic regression on the base model's "
          "class probabilities) is trained on Training 2 + Testing 1 (168) and tested on Testing 2. For most "
          "classifiers the meta model's inner-CV training accuracy rises to 0.81-0.89 (dark bars; Stacking is "
          "the exception at 0.29), but its test accuracy "
          "(red) does not improve over the base model and is below the single-model test accuracy (light "
          "blue): the base model's predictions on its own training samples are over-confident, so the meta "
          "model learns to trust them. This is why we increased the data per writer (patches) instead.")

# ════════════════ 6. Future work ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Future work")
fw = [("Fine-tune the CNN", "Train AlexNet / ResNet end-to-end on handwriting patches instead of fixed ImageNet features"),
      ("Augmentation", "Overlapping patches, small rotations, scaling and contrast changes on training pages only"),
      ("Writer verification", "Siamese / triplet networks to decide 'same writer or not', including unseen writers"),
      ("Smarter voting", "Attention or confidence-weighted patch voting instead of a plain mean"),
      ("Bigger, varied data", "More writers, more sessions, different pens, paper and languages"),
      ("Explainability", "Grad-CAM heatmaps showing which strokes drive each decision")]
for i, (h_, b_) in enumerate(fw):
    x, y = 0.6 + (i % 2) * 6.15, 1.5 + (i // 2) * 1.8
    box(sl, x, y, 5.9, 1.55, fill=LIGHT)
    badge(sl, x + 0.25, y + 0.25, i + 1, fill=BLUE)
    text(sl, x + 0.9, y + 0.22, 4.8, 0.45, h_, size=17, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, x + 0.9, y + 0.72, 4.8, 0.75, b_, size=14, color=MUTED)
notes(sl, "Possible next steps: fine-tune the CNN on handwriting; augment the training pages; move from "
          "identification of 40 known writers to verification of any two documents; weight patches by "
          "confidence when voting; collect a larger and more varied dataset; and add explainability so an "
          "examiner can see which strokes the model used.")

# ════════════════ 7. Research gap ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, WHITE); title(sl, "Research gap")
gap_rows = [("Whole page resized to the CNN input size: stroke detail is lost",
             "Full-resolution 224×224 patches keep the real stroke size"),
            ("Random patch-level splits: patches of one page in train and test inflate accuracy",
             "Split and cross-validation grouped by page (leakage-free)"),
            ("Accuracy reported alone: overfitting stays hidden",
             "Train–test gap and fit status reported for every model"),
            ("Many samples per writer assumed",
             "Works with only 5 pages per writer, no new data"),
            ("Few systematic comparisons of classical ML on deep features",
             "17 classifiers × Grid / Random / Bayesian tuning")]
text(sl, 0.6, 1.4, 5.7, 0.4, "Commonly seen in existing work", size=16, bold=True, color=RED)
text(sl, 7.05, 1.4, 5.7, 0.4, "How this study addresses it", size=16, bold=True, color=GREEN)
for i, (l_, r_) in enumerate(gap_rows):
    y = 1.95 + i * 1.03
    box(sl, 0.6, y, 5.75, 0.86, fill=TINT_RED)
    text(sl, 0.8, y, 5.4, 0.86, l_, size=14, anchor=MSO_ANCHOR.MIDDLE)
    arrow(sl, 6.5, y + 0.28, 0.4, 0.3)
    box(sl, 7.05, y, 5.75, 0.86, fill=LIGHT)
    text(sl, 7.25, y, 5.4, 0.86, r_, size=14, anchor=MSO_ANCHOR.MIDDLE)
notes(sl, "Gaps we target (to be supported with citations from the literature survey in the report): "
          "resizing whole pages loses stroke detail; random patch splits leak pages between train and test; "
          "papers often report only accuracy, hiding overfitting; methods assume many samples per writer; and "
          "few studies compare many classical classifiers with systematic tuning on deep features.")

# ════════════════ Closing ════════════════
sl = prs.slides.add_slide(BLANK); bg(sl, INK)
text(sl, 0.7, 2.4, 7.5, 1.2, "Thank you", size=54, bold=True, font=HEAD, color=WHITE, name="Title")
text(sl, 0.7, 3.65, 7.2, 0.6, "Questions and discussion", size=22, color=PALE_BLUE)
soft_shadow(sl.shapes.add_picture(str(FIG / "patch_example.png"), Inches(9.0), Inches(1.75), height=Inches(4.0)),
            alpha=55, blur=32, dist=10)
notes(sl, "Thank you. Questions.")

prs.save(OUT)
print("Saved", OUT)
