"""
Team presentation (3 speakers x 3 slides + title + thank-you) for the handwriting biometrics project.
Builds  handwriting_biometric/Team_Presentation_Handwriting_Biometrics.pptx  with speaker notes (the speeches).
Existing project files are only read; new images go to presentation/figures/team_*.png.

Run:  python presentation\\build_team_deck.py
"""
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FIG = HERE / "figures"
OUT = PROJ / "Team_Presentation_Handwriting_Biometrics.pptx"

# ── palette (same as the demo website) ──
def C(h): return RGBColor.from_string(h)
BG, CARD, CARD2, EDGE = "060A14", "0D1628", "111D33", "1F4656"
TEXT, MUTED = "E6F1F5", "93A7B8"
CYAN, GREEN, VIOLET, BLUE, CORAL, LIME = "3FE0E8", "4DF5A6", "9B6BFF", "4D7CFF", "FF7B67", "A6F55A"
HEAD, BODY, MONO = "Century Gothic", "Calibri", "Consolas"

# ───────────────────────── images ─────────────────────────
def make_background(path, strength):
    """Dark sky with violet / green glows and a faint constellation network (like the website)."""
    W, H = 1920, 1080
    img = Image.new("RGB", (W, H), (6, 10, 20))
    glow = Image.new("RGB", (W, H), (0, 0, 0)); g = ImageDraw.Draw(glow)
    for (cx, cy, r, col) in [(80, 1000, 700, (80, 50, 150)), (1850, 80, 650, (30, 120, 90)), (1100, 520, 600, (25, 45, 110))]:
        g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    img = Image.blend(img, glow, 0.55 * strength + 0.25)
    rnd = random.Random(7)
    pts = []
    n = 150 if strength >= 0.8 else 1400
    for i in range(n):
        u = rnd.random()
        x = u * W
        # keep the band along the right / bottom so text areas stay calm
        y = (0.92 - 0.55 * u + (rnd.random() - 0.5) * 0.45) * H
        if strength < 0.8:   # content slides: only a thin band along the bottom and right edge
            x, y = rnd.random() * W, rnd.random() * H
            if not (y > 0.9 * H or x > 0.955 * W):
                continue
        pts.append((x, y))
    def col(x):
        stops = [(155, 107, 255), (91, 124, 255), (63, 184, 240), (63, 224, 232), (77, 245, 166)]
        f = min(0.999, max(0.0, x / W)) * (len(stops) - 1); i = int(f); t = f - i
        return tuple(int(stops[i][k] + (stops[i + 1][k] - stops[i][k]) * t) for k in range(3))
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(over)
    L = 170
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            dist = math.dist(a, b)
            if dist < L:
                c = col((a[0] + b[0]) / 2)
                d.line([a, b], fill=c + (int(110 * (1 - dist / L) * strength),), width=1)
    for (x, y) in pts:
        c = col(x); r = rnd.uniform(1.5, 3.2)
        d.ellipse([x - r * 3, y - r * 3, x + r * 3, y + r * 3], fill=c + (int(45 * strength),))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(220 * strength)))
    img = Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")
    img.save(path, quality=92)

def crop_figures():
    src = Image.open(PROJ / "2_patched/results/figures/1_page_to_patches.png").convert("RGB")
    src.crop((100, 262, 584, 998)).save(FIG / "team_page_grid.png")          # the page with its 224x224 grid
    src.crop((1082, 196, 1407, 520)).save(FIG / "team_patch1.png")           # patch #1
    src.crop((1493, 742, 1817, 1066)).save(FIG / "team_patch4.png")          # patch #4
    src.crop((728, 196, 938, 518)).save(FIG / "team_whole_page_small.png")   # whole page squeezed to 224x224

# ───────────────────────── helpers ─────────────────────────
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = 13.333, 7.5

def bg(slide, path):
    slide.shapes.add_picture(str(path), 0, 0, prs.slide_width, prs.slide_height)

def box(slide, x, y, w, h, fill=CARD, line=EDGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, lw=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None: s.fill.background()
    else: s.fill.solid(); s.fill.fore_color.rgb = C(fill)
    if line is None: s.line.fill.background()
    else: s.line.color.rgb = C(line); s.line.width = Pt(lw)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: s.adjustments[0] = radius
    s.shadow.inherit = False
    return s

def text(slide, x, y, w, h, runs, size=16, color=TEXT, bold=False, font=BODY, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=None, after=0):
    """runs: str, or list of paragraphs; a paragraph is a str or a list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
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
            f = r.font; f.size = Pt(o.get("size", size)); f.bold = o.get("bold", bold); f.italic = o.get("italic", False)
            f.name = o.get("font", font); f.color.rgb = C(o.get("color", color))
    return tb

def bullets(slide, x, y, w, h, items, size=16, color=TEXT, dot=CYAN, after=8):
    """Square-bullet list; each item is a str or [(text, opts)] runs."""
    paras = []
    for it in items:
        runs = [(t, o) for (t, o) in ([(it, {})] if isinstance(it, str) else it)]
        paras.append([("■  ", {"color": dot, "size": size - 6})] + runs)
    return text(slide, x, y, w, h, paras, size=size, color=color, after=after)

def header(slide, num, section, title, speaker):
    text(slide, 0.6, 0.42, 6, 0.3, f"{num:02d}  ·  {section.upper()}", size=12, color=CYAN, font=MONO, bold=True)
    text(slide, 0.6, 0.72, 10.6, 0.8, title, size=32, color=TEXT, bold=True, font=HEAD)
    text(slide, 12.1, 7.0, 0.7, 0.3, f"{num + 1}", size=11, color=MUTED, font=MONO, align=PP_ALIGN.RIGHT)

def stat(slide, x, y, w, h, value, label, color=CYAN, vsize=36):
    box(slide, x, y, w, h)
    text(slide, x + 0.25, y + 0.18, w - 0.5, 0.75, value, size=vsize, color=color, bold=True, font=HEAD)
    text(slide, x + 0.25, y + h - 0.62, w - 0.5, 0.5, label, size=13, color=MUTED)

def numbered_card(slide, x, y, w, h, n, title, body, col=CYAN):
    box(slide, x, y, w, h)
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.25), Inches(y + 0.25), Inches(0.5), Inches(0.5))
    c.fill.background(); c.line.color.rgb = C(col); c.line.width = Pt(2); c.shadow.inherit = False
    text(slide, x + 0.25, y + 0.25, 0.5, 0.5, str(n), size=16, color=col, bold=True, font=HEAD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, x + 0.95, y + 0.27, w - 1.15, 0.45, title, size=17, color=TEXT, bold=True, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, x + 0.25, y + 0.9, w - 0.5, h - 1.0, body, size=14, color=MUTED, spacing=1.05)

def arrow(slide, x, y, w=0.38, col=CYAN):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(0.3))
    a.fill.solid(); a.fill.fore_color.rgb = C(col); a.line.fill.background(); a.shadow.inherit = False

def picture(slide, path, x, y, w=None, h=None, border=CYAN):
    p = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    p.line.color.rgb = C(border); p.line.width = Pt(1.5)
    return p

def style_chart(chart, colors, maxv, pct=True):
    chart.has_legend = False
    chart.has_title = False
    chart.font.size = Pt(12); chart.font.name = BODY; chart.font.color.rgb = C(MUTED)
    plot = chart.plots[0]; plot.gap_width = 55
    plot.has_data_labels = True
    dl = plot.data_labels; dl.font.size = Pt(13); dl.font.bold = True; dl.font.color.rgb = C(TEXT)
    dl.number_format = '0.0"%"' if pct else '0.000'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
    for i, pt in enumerate(plot.series[0].points):
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = C(colors[i])
    va = chart.value_axis; va.maximum_scale = maxv; va.minimum_scale = 0
    va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = C("1A2A3E")
    va.format.line.fill.background(); va.tick_labels.font.color.rgb = C(MUTED); va.visible = False
    ca = chart.category_axis; ca.format.line.color.rgb = C("2A3C52"); ca.tick_labels.font.color.rgb = C(TEXT); ca.tick_labels.font.size = Pt(13)

def add_transition(slide, kind="fade", dur=700):
    """Slide transition (python-pptx has no API for it, so write the XML)."""
    from lxml import etree
    ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    tr = etree.SubElement(slide._element, f"{{{ns}}}transition", spd="med")
    if kind == "fade":
        etree.SubElement(tr, f"{{{ns}}}fade")
    elif kind == "push":
        etree.SubElement(tr, f"{{{ns}}}push", dir="u")
    elif kind == "wipe":
        etree.SubElement(tr, f"{{{ns}}}wipe", dir="r")

def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s.strip()

# ───────────────────────── speeches ─────────────────────────
SPEECH = {}
SPEECH[1] = """
[Speaker 1 opens]
Good morning everyone. We are team [team name], and our project is Handwriting Biometrics: who wrote this page?
In simple words, we teach a computer to recognise a person from their handwriting, the same way an expert compares handwriting in a document.
I will introduce the problem and our idea, my teammate will explain how the system works, and our third member will present the results, a live demo and our conclusions.
"""
SPEECH[2] = """
Biometrics means recognising a person from something they are or something they do. Fingerprints and faces are physical traits; handwriting is a behavioural trait — it comes from the way we have learned to move the pen.
Every writer has a personal style: the slant of the letters, the shape of each character, how hard and how fast the pen moves, and the spacing between words. These habits are hard to copy and stay fairly stable over time.
That is why handwriting is used in practice: forensic experts compare handwriting in disputed documents, banks check handwritten cheques and forms, exam boards look for answer scripts written by another person, and archives try to find who wrote old manuscripts.
Doing this by hand is slow and depends on the expert. Our goal was to automate it with machine learning.
"""
SPEECH[3] = """
Our project answers two questions. The first is identification: given one page, which of the 40 known writers wrote it? The second is verification: given two pages, were they written by the same person?
The key idea of the project is shown in this flow. A full page is about 1,200 by 1,600 pixels. If we shrink the whole page to the 224 by 224 input of a neural network, every pen stroke becomes one pixel thin and the style is lost.
So instead we cut the page into small squares of 224 by 224 pixels at full resolution. A pre-trained neural network describes each square, a classifier guesses the writer of each square, and finally the squares of a page vote together for one writer.
This gives us many more training samples and keeps the real shape of the handwriting.
"""
SPEECH[4] = """
Here is our data. We have 40 writers, and each writer wrote 5 pages, so 200 pages in total, photographed on ruled paper.
Five pages per writer is very little data for machine learning — that is exactly why the patch idea matters, as my teammate will show.
Our objectives were: first, build a complete pipeline from a raw page to a decision; second, compare many feature extractors and classifiers fairly; third, test honestly, without data leakage and without overfitting; fourth, add a verification method for writers the system has never seen; and finally, make the whole thing visible in a live web demo.
I now hand over to [Speaker 2], who will explain how the system works.
"""
SPEECH[5] = """
Thank you. I will explain the method in three steps, starting with how a page becomes patches.
On the left is a real page with our grid of 224 by 224 squares. We skip a 3 percent border, remove the printed ruled lines so they are not counted as handwriting, and then keep the 20 squares that contain the most ink. Green squares are kept, red ones are almost empty and are rejected.
On the right you see the difference this makes. The small image is the whole page squeezed to 224 pixels — you cannot read anything. The patches keep the handwriting at its real size, so the network sees the letter shapes and the stroke style.
From 200 pages we get 3,974 patches, about 99 per writer instead of 5. That is roughly twenty times more training data.
"""
SPEECH[6] = """
Next, each patch must become numbers that a classifier can use. We use convolutional neural networks pre-trained on ImageNet and keep them frozen — we do not retrain them, we only use them as feature extractors.
We compared five networks: AlexNet, VGG16, MobileNetV2, ResNet50 and EfficientNet. For AlexNet we take the FC7 layer, which gives 4,096 numbers per patch.
These features are standardised, reduced with PCA to between 32 and 128 components, and then classified. We tried 17 classifiers — from Logistic Regression and LDA to Random Forest, XGBoost, SVM, a neural network and stacking — each with four tuning methods: default settings, grid search, random search and Bayesian optimisation.
A very important detail: we split the data by page, 4 pages per writer for training and 1 for testing. All patches of a page stay on the same side, so the test pages are completely unseen. Otherwise the model would just recognise the page, not the writer.
"""
SPEECH[7] = """
The classifier gives, for every patch, 40 probabilities — one per writer — and the highest one is that patch's vote.
On its own, one patch is right only 62.8 percent of the time, because a small square contains just a few words.
But a page has about 20 patches. If we let each patch vote, the page is correct 92.5 percent of the time. If we average the 40 probabilities over all patches, the page is correct 95 percent of the time — 38 out of 40 unseen test pages.
The chart shows a real test page, writer AB: after averaging, AB clearly wins. The reason this works is simple: correct patches agree on the same writer, while the wrong patches scatter over many different writers.
Now [Speaker 3] will present our results.
"""
SPEECH[8] = """
Thank you. This chart shows the page accuracy on the 40 unseen test pages for the best classifier of each network.
AlexNet with Logistic Regression is the best at 95 percent, followed by MobileNetV2 at 92.5 percent, and the other three networks at 87.5 percent.
Because 40 test pages is a small number, we also used stratified group 5-fold cross-validation, where every page is tested once; AlexNet reaches 92 percent there, so the result is stable. Its ROC-AUC is 0.97.
We checked overfitting by comparing training and test accuracy, and the best models are a good fit.
We also built a meta model, a second model trained on the first model's probabilities. Its correct, out-of-fold version reached up to 94.8 percent, but on only 32 test pages the gain is within noise, so we keep the simpler patch model.
"""
SPEECH[9] = """
Identification only works for the 40 known writers. So we added a second method: verification, which answers whether two pages come from the same writer — even for people the system has never seen.
We trained it on 30 writers and kept 10 writers completely hidden. Each page becomes a fingerprint vector, the average of its patch fingerprints, and two pages are called the same writer when the cosine similarity of their fingerprints is above a threshold.
On the 10 unseen writers, over 1,225 page pairs, the ROC-AUC is 0.96 and the equal error rate is 11.9 percent: 7.2 percent of different-writer pairs are wrongly accepted and 17 percent of same-writer pairs are wrongly rejected.
Finally, we built a live web demo with two tabs, Identify and Compare. It runs the real model and animates every step — the patches, the neural network and the vote — and it shows its honest mistakes too.
"""
SPEECH[10] = """
To conclude: cutting each page into full-resolution patches and combining their votes gives reliable writer identification — 95 percent on unseen test pages and 92 percent in cross-validation — and our verification method also works for new writers.
We also want to be honest about the limits. The test set is small. Each writer probably used the same pen, paper and camera, which may help the model. Identification only knows 40 writers. And we tried many models, so we report the cross-validated result next to the test result.
In the future we would like a larger dataset with different pens and papers, fine-tuning the network on handwriting, and testing on public benchmarks.
The references on the right are the main papers and tools our work is built on. Thank you.
"""
SPEECH[11] = """
[All three speakers]
Thank you for your attention. We are happy to answer your questions, and we can also show the live demo again with any page you choose.
"""

# ───────────────────────── slides ─────────────────────────
def build():
    FIG.mkdir(exist_ok=True)
    make_background(FIG / "team_bg_title.jpg", 1.0)
    make_background(FIG / "team_bg_content.jpg", 0.55)
    crop_figures()
    BG_T, BG_C = FIG / "team_bg_title.jpg", FIG / "team_bg_content.jpg"

    # 1 — title
    s = prs.slides.add_slide(BLANK); bg(s, BG_T)
    text(s, 0.8, 1.35, 8, 0.35, "NEURAL NETWORK  ·  WRITER BIOMETRICS", size=14, color=CYAN, font=MONO, bold=True)
    text(s, 0.8, 1.85, 9.5, 2.2, [[("Handwriting Biometrics", {"color": TEXT})], [("Who wrote this page?", {"color": CYAN})]],
         size=50, bold=True, font=HEAD, spacing=1.0)
    text(s, 0.8, 4.15, 8.2, 0.9, "Writer identification and verification from handwritten pages with CNN patch features and machine learning",
         size=18, color=MUTED)
    for i, (n, r) in enumerate([("Team member 1", "Introduction & idea"), ("Team member 2", "Method"), ("Team member 3", "Results & conclusion")]):
        x = 0.8 + i * 2.95
        box(s, x, 5.45, 2.75, 0.95, fill=CARD, line=EDGE)
        text(s, x + 0.2, 5.55, 2.4, 0.4, n, size=16, bold=True, font=HEAD)
        text(s, x + 0.2, 5.95, 2.4, 0.35, r, size=13, color=MUTED)
    text(s, 0.8, 6.75, 9, 0.35, "[Course name]  ·  [Guide / faculty name]  ·  [Date]", size=13, color=MUTED, font=MONO)
    notes(s, SPEECH[1])

    # 2 — introduction
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 1, "Introduction", "Handwriting is a behavioural biometric", 1)
    text(s, 0.6, 1.75, 5.4, 1.2, "Biometrics recognises a person from what they are (face, fingerprint) or from what they do. "
         "Handwriting belongs to the second group: it is shaped by years of habit.", size=17, color=TEXT, spacing=1.1)
    bullets(s, 0.6, 3.15, 5.4, 3.5, [
        [("Slant", {"bold": True}), (" and size of the letters", {})],
        [("Letter shapes", {"bold": True}), (" — how each character is formed", {})],
        [("Stroke", {"bold": True}), (" — pressure, speed, thickness", {})],
        [("Spacing", {"bold": True}), (" between letters, words and lines", {})],
        [("Hard to imitate", {"bold": True}), (" and fairly stable over time", {})],
    ], size=16, after=10)
    uses = [("Forensics", "compare disputed or anonymous documents", CYAN), ("Banking", "check handwritten cheques and forms", BLUE),
            ("Examinations", "detect scripts written by someone else", GREEN), ("Archives", "find who wrote historical manuscripts", VIOLET)]
    for i, (t, d, col) in enumerate(uses):
        x, y = 6.55 + (i % 2) * 3.2, 1.8 + (i // 2) * 2.45
        numbered_card(s, x, y, 3.0, 2.2, i + 1, t, d, col)
    notes(s, SPEECH[2])

    # 3 — idea
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 2, "Idea of the project", "Let small squares of handwriting vote", 1)
    for i, (q, d, col) in enumerate([("Identify", "Which of the 40 known writers wrote this page?", CYAN),
                                     ("Verify", "Were these two pages written by the same person?", GREEN)]):
        x = 0.6 + i * 6.15
        box(s, x, 1.75, 5.95, 1.15)
        text(s, x + 0.3, 1.88, 1.7, 0.9, q, size=24, bold=True, color=col, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 2.0, 1.88, 3.75, 0.9, d, size=16, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    steps = [("Page", "≈1,200 × 1,600 px", CYAN), ("Patches", "224 × 224 squares at full size", "35CBEF"),
             ("CNN features", "pre-trained, frozen", BLUE), ("Classifier", "40 writer probabilities", GREEN), ("Page vote", "patches decide together", VIOLET)]
    w, gap = 2.05, 0.46
    for i, (t, d, col) in enumerate(steps):
        x = 0.6 + i * (w + gap)
        b = box(s, x, 3.35, w, 1.6, fill=CARD2, line=col, lw=1.5)
        text(s, x + 0.15, 3.5, w - 0.3, 0.5, t, size=18, bold=True, color=col, font=HEAD, align=PP_ALIGN.CENTER)
        text(s, x + 0.15, 4.05, w - 0.3, 0.8, d, size=13, color=MUTED, align=PP_ALIGN.CENTER)
        if i < len(steps) - 1:
            arrow(s, x + w + 0.04, 4.0, col=col)
    box(s, 0.6, 5.35, 12.1, 1.35, fill=CARD, line=EDGE)
    text(s, 0.9, 5.5, 11.5, 1.1, [[("Why not the whole page?  ", {"bold": True, "color": CORAL}),
         ("Squeezing a full page into the 224 × 224 input of a CNN makes every pen stroke about one pixel thin — the writing style disappears. "
          "Full-resolution patches keep the real stroke shapes and give ≈20× more training samples.", {})]], size=16, spacing=1.1, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, SPEECH[3])

    # 4 — dataset & objectives
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 3, "Dataset & objectives", "40 writers, 5 pages each", 1)
    for i, (v, l, col) in enumerate([("40", "writers (classes A … AN)", CYAN), ("5", "handwritten pages per writer", GREEN),
                                     ("200", "pages in total", BLUE), ("≈1.2 × 1.6 k", "pixels per page, ruled paper", VIOLET)]):
        x, y = 0.6 + (i % 2) * 2.95, 1.8 + (i // 2) * 2.15
        stat(s, x, y, 2.75, 1.9, v, l, col, vsize=34 if len(v) < 6 else 26)
    text(s, 6.75, 1.75, 6, 0.45, "Objectives", size=22, bold=True, font=HEAD, color=TEXT)
    bullets(s, 6.75, 2.35, 6, 4.4, [
        "Build a full pipeline: raw page → patches → features → writer",
        "Compare 5 CNNs × 17 classifiers × 4 tuning methods fairly",
        "Test honestly: split by page, no data leakage, check overfitting",
        "Add verification that works for writers never seen in training",
        "Show every step live in an interactive web demo",
    ], size=17, after=14)
    text(s, 0.6, 6.25, 5.6, 0.6, "5 pages per writer is very little data — the reason for the patch idea.", size=14, color=MUTED)
    notes(s, SPEECH[4])

    # 5 — page to patches
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 4, "Method · step 1", "From one page to 20 patches", 2)
    picture(s, FIG / "team_page_grid.png", 0.6, 1.7, h=5.2)
    bullets(s, 4.4, 1.8, 4.3, 3.6, [
        [("224 × 224", {"bold": True}), (" non-overlapping grid, no shrinking", {})],
        [("3%", {"bold": True}), (" page border skipped", {})],
        [("Ruled lines removed", {"bold": True}), (" before measuring ink", {})],
        [("20 most handwritten", {"bold": True}), (" squares kept (min 1% ink)", {})],
        [("Green", {"bold": True, "color": GREEN}), (" = kept · ", {}), ("red", {"bold": True, "color": CORAL}), (" = almost blank", {})],
    ], size=16, after=12)
    stat(s, 4.4, 5.2, 2.05, 1.7, "3,974", "patches from 200 pages", CYAN, vsize=28)
    stat(s, 6.6, 5.2, 2.1, 1.7, "≈99", "samples per writer (was 5)", GREEN, vsize=28)
    text(s, 9.1, 1.75, 3.6, 0.35, "Whole page squeezed to 224 px", size=13, color=CORAL, bold=True)
    picture(s, FIG / "team_whole_page_small.png", 9.1, 2.1, h=1.95, border=CORAL)
    text(s, 10.5, 2.3, 2.2, 1.6, "strokes ≈ 1 px — the style is lost", size=14, color=MUTED)
    text(s, 9.1, 4.3, 3.6, 0.35, "Patches at full resolution", size=13, color=GREEN, bold=True)
    picture(s, FIG / "team_patch1.png", 9.1, 4.65, w=1.75, border=GREEN)
    picture(s, FIG / "team_patch4.png", 10.95, 4.65, w=1.75, border=GREEN)
    notes(s, SPEECH[5])

    # 6 — features & classifiers
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 5, "Method · step 2", "Patch features and 17 classifiers", 2)
    flow = [("Pre-trained CNN", "ImageNet, frozen", CYAN), ("StandardScaler", "zero mean, unit variance", BLUE),
            ("PCA", "32 – 128 components", VIOLET), ("Classifier", "17 models compared", GREEN)]
    w, gap = 2.75, 0.37
    for i, (t, d, col) in enumerate(flow):
        x = 0.6 + i * (w + gap)
        box(s, x, 1.75, w, 1.05, fill=CARD2, line=col, lw=1.5)
        text(s, x + 0.15, 1.82, w - 0.3, 0.45, t, size=17, bold=True, color=col, font=HEAD, align=PP_ALIGN.CENTER)
        text(s, x + 0.15, 2.28, w - 0.3, 0.4, d, size=13, color=MUTED, align=PP_ALIGN.CENTER)
        if i < len(flow) - 1: arrow(s, x + w + 0.02, 2.13, w=0.33, col=col)
    # CNN table
    rows = [("CNN", "Layer", "Features"), ("AlexNet", "FC7", "4,096"), ("VGG16", "FC7", "4,096"), ("MobileNetV2", "avg pool", "1,280"),
            ("ResNet50", "avg pool", "2,048"), ("EfficientNet-B0", "avg pool", "1,280")]
    tb = s.shapes.add_table(len(rows), 3, Inches(0.6), Inches(3.2), Inches(5.6), Inches(3.4)).table
    for c, wd in enumerate([2.4, 1.6, 1.6]): tb.columns[c].width = Inches(wd)
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            cell = tb.cell(r, c); cell.text = v
            cell.fill.solid(); cell.fill.fore_color.rgb = C("12304A" if r == 0 else (CARD if r % 2 else CARD2))
            p = cell.text_frame.paragraphs[0]; f = p.runs[0].font
            f.size = Pt(14); f.name = BODY; f.bold = r == 0 or (r == 1 and c == 0); f.color.rgb = C(CYAN if r == 0 else TEXT)
            cell.margin_left = Inches(0.15)
    bullets(s, 6.75, 3.2, 6.0, 3.6, [
        [("17 classifiers: ", {"bold": True}), ("Logistic Regression, LDA, KNN, SVM, Naive Bayes, Decision Tree, Random Forest, "
          "Extra Trees, XGBoost, CatBoost, LightGBM, AdaBoost, Gradient Boosting, MLP, Perceptron, Voting, Stacking", {})],
        [("4 tunings: ", {"bold": True}), ("default · grid search · random search · Bayesian (Optuna)", {})],
        [("Split by page: ", {"bold": True}), ("160 training / 40 test pages, a page's patches never cross the split", {})],
        [("Validation: ", {"bold": True}), ("Stratified Group 5-fold, grouped by page", {})],
    ], size=15, after=10)
    notes(s, SPEECH[6])

    # 7 — page decision
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 6, "Method · step 3", "Twenty patches decide together", 2)
    for i, (v, l, col) in enumerate([("62.8%", "one patch alone\n501 / 798 test patches", BLUE),
                                     ("92.5%", "page · majority voting\n37 / 40 test pages", CYAN),
                                     ("95.0%", "page · probability averaging\n38 / 40 test pages", GREEN)]):
        stat(s, 0.6, 1.75 + i * 1.72, 4.6, 1.55, v, l, col, vsize=34)
    cd = CategoryChartData(); cd.categories = ["AB ✔", "AE", "AH", "X", "M"]; cd.add_series("avg", (0.253, 0.085, 0.079, 0.066, 0.052))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(5.7), Inches(2.15), Inches(7.0), Inches(3.6), cd)
    style_chart(gf.chart, [GREEN, "3A5570", "3A5570", "3A5570", "3A5570"], 0.3, pct=False)
    text(s, 5.7, 1.75, 7.0, 0.4, "Test page AB/page_4 — average probability over its 20 patches", size=15, color=TEXT, bold=True)
    box(s, 5.7, 5.95, 7.0, 0.85, fill=CARD, line=EDGE)
    text(s, 5.95, 6.0, 6.5, 0.75, "Correct patches agree on one writer; wrong patches scatter over many writers.", size=15,
         color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, SPEECH[7])

    # 8 — results
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 7, "Results", "AlexNet + Logistic Regression: 95% of pages", 3)
    cd = CategoryChartData(); cd.categories = ["AlexNet", "MobileNetV2", "EfficientNet-B0", "ResNet50", "VGG16"]
    cd.add_series("page", (95.0, 92.5, 87.5, 87.5, 87.5))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(2.15), Inches(7.2), Inches(4.6), cd)
    style_chart(gf.chart, [GREEN, CYAN, BLUE, BLUE, BLUE], 110)
    text(s, 0.6, 1.75, 7.2, 0.4, "Page accuracy on 40 unseen test pages (best classifier per CNN)", size=15, color=TEXT, bold=True)
    for i, (v, l, col) in enumerate([("92.0%", "Stratified Group 5-fold CV", CYAN), ("0.971", "ROC-AUC (patch level)", VIOLET),
                                     ("GOOD FIT", "train − test gap ≤ 10%", GREEN), ("94.8%", "best meta model (32 pages)", BLUE)]):
        x, y = 8.2 + (i % 2) * 2.3, 1.8 + (i // 2) * 2.1
        stat(s, x, y, 2.15, 1.85, v, l, col, vsize=26 if len(v) < 7 else 20)
    text(s, 8.2, 6.1, 4.5, 0.8, "Meta model = 2nd model on the 1st model's probabilities; its gain is within noise.", size=13, color=MUTED)
    notes(s, SPEECH[8])

    # 9 — verification & demo
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 8, "Verification & live demo", "Same writer or not — even for new people", 3)
    text(s, 0.6, 1.75, 6.1, 1.3, [[("Page fingerprint", {"bold": True, "color": CYAN}),
         (" = average of its patch fingerprints (AlexNet FC7 → PCA 256 → LDA). Two pages are the ", {}),
         ("same writer", {"bold": True}), (" if their cosine similarity ≥ 0.477.", {})]], size=16, spacing=1.1)
    for i, (v, l, col) in enumerate([("0.960", "ROC-AUC", CYAN), ("11.9%", "equal error rate", GREEN),
                                     ("7.2%", "FAR · different writers accepted", VIOLET), ("17.0%", "FRR · same writer rejected", CORAL)]):
        x, y = 0.6 + (i % 2) * 3.05, 3.2 + (i // 2) * 1.85
        stat(s, x, y, 2.9, 1.65, v, l, col, vsize=30)
    text(s, 0.6, 6.85, 6.1, 0.35, "Trained on 30 writers · tested on 10 unseen writers (1,225 page pairs)", size=13, color=MUTED)
    box(s, 7.15, 1.75, 5.55, 5.15, fill=CARD, line=CYAN, lw=1.25, radius=0.05)
    box(s, 7.45, 5.95, 4.95, 0.65, fill=CARD2, line=EDGE)
    text(s, 7.65, 5.95, 4.6, 0.65, [[("▶  ", {"color": GREEN}), ("demo_app/server.py → localhost:8765", {})]],
         size=13, font=MONO, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.45, 1.95, 5.0, 0.5, "Live web demo", size=22, bold=True, font=HEAD, color=CYAN)
    bullets(s, 7.45, 2.6, 5.0, 4.2, [
        [("Identify tab: ", {"bold": True}), ("upload pages and watch ink detection, the patch grid, AlexNet and the vote", {})],
        [("Compare tab: ", {"bold": True}), ("two pages → similarity gauge, fingerprint map and patch heat-map", {})],
        [("Real model: ", {"bold": True}), ("every number comes from the backend, mistakes included", {})],
        [("Animated neural network ", {"bold": True}), ("shows each patch's real FC7, PCA and writer outputs", {})],
    ], size=15, after=12)
    notes(s, SPEECH[9])

    # 10 — conclusion & references
    s = prs.slides.add_slide(BLANK); bg(s, BG_C)
    header(s, 9, "Conclusion & references", "What we learned", 3)
    text(s, 0.6, 1.75, 5.9, 0.4, "Conclusion", size=19, bold=True, font=HEAD, color=GREEN)
    bullets(s, 0.6, 2.2, 5.9, 2.0, [
        "Full-resolution patches + page voting identify the writer of 95% of unseen pages (92% cross-validated)",
        "Verification separates same / different writers for people never seen (AUC 0.96)",
    ], size=15, dot=GREEN, after=8)
    text(s, 0.6, 4.05, 5.9, 0.4, "Limitations & future work", size=19, bold=True, font=HEAD, color=CORAL)
    bullets(s, 0.6, 4.5, 5.9, 2.5, [
        "Small test set (40 pages); same pen, paper and camera per writer",
        "Identification knows only the 40 writers in the dataset",
        "Future: more writers and pens, fine-tune the CNN, public benchmarks",
    ], size=15, dot=CORAL, after=8)
    box(s, 6.95, 1.7, 5.8, 5.25, fill=CARD, line=EDGE, radius=0.05)
    text(s, 7.2, 1.85, 5.3, 0.4, "References", size=19, bold=True, font=HEAD, color=CYAN)
    refs = [
        "Krizhevsky, Sutskever, Hinton (2012). ImageNet classification with deep convolutional neural networks. NeurIPS.",
        "Simonyan, Zisserman (2015). Very deep convolutional networks for large-scale image recognition. ICLR.",
        "He, Zhang, Ren, Sun (2016). Deep residual learning for image recognition. CVPR.",
        "Sandler et al. (2018). MobileNetV2: inverted residuals and linear bottlenecks. CVPR.",
        "Tan, Le (2019). EfficientNet: rethinking model scaling for CNNs. ICML.",
        "Bulacu, Schomaker (2007). Text-independent writer identification and verification. IEEE TPAMI.",
        "Pedregosa et al. (2011). Scikit-learn: machine learning in Python. JMLR.",
        "Akiba et al. (2019). Optuna: a next-generation hyperparameter optimization framework. KDD.",
    ]
    text(s, 7.2, 2.35, 5.35, 4.5, [[(f"[{i + 1}]  ", {"color": CYAN, "bold": True, "font": MONO}), (r, {})] for i, r in enumerate(refs)],
         size=13, color=TEXT, after=6, spacing=1.0)
    notes(s, SPEECH[10])

    # 11 — thank you
    s = prs.slides.add_slide(BLANK); bg(s, BG_T)
    text(s, 0.8, 2.3, 10, 0.4, "NEURAL NETWORK  ·  WRITER BIOMETRICS", size=14, color=CYAN, font=MONO, bold=True)
    text(s, 0.8, 2.8, 10, 1.4, "Thank you", size=66, bold=True, font=HEAD, color=TEXT)
    text(s, 0.8, 4.25, 9, 0.6, "Questions?  We can also run the live demo on any page you choose.", size=20, color=MUTED)
    notes(s, SPEECH[11])

    # transitions: title / thank-you fade in, a new speaker's first slide pushes up, other slides wipe across
    for i, sl in enumerate(prs.slides, start=1):
        add_transition(sl, "fade" if i in (1, 11) else "push" if i in (2, 5, 8) else "wipe")
    prs.save(OUT)
    print("saved", OUT)

if __name__ == "__main__":
    build()
