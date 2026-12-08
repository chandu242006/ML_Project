"""
Builds presentation/Patch_to_Page_Voting.xlsx: how page accuracy is obtained from the patches,
with the real test patches of the best model in 2_patched/results/ml_classifiers_patch_results_alexnet.xlsx
(rank 1: Logistic Regression, Grid Search, C=0.001, pca__n_components=64).

Every step after the model output is an Excel formula (patch prediction, page average, page decision,
accuracies), so the calculation can be inspected cell by cell.

Run:  venv\\Scripts\\python.exe presentation\\make_voting_workbook.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler

RS = 42
PROJ = Path(__file__).resolve().parent.parent
FEAT = PROJ / "2_patched" / "features"
OUT = Path(__file__).resolve().parent / "Patch_to_Page_Voting.xlsx"
C_VALUE, N_PCA = 0.001, 64

# ── model output (same split and settings as the rank-1 row of the AlexNet patch workbook) ──
X = np.load(FEAT / "alexnet_patch_features.npy")
y_raw = np.load(FEAT / "alexnet_patch_labels.npy")
groups = np.load(FEAT / "alexnet_patch_groups.npy")
patch_no = pd.read_csv(FEAT / "alexnet_patch_index.csv")["Patch"].to_numpy()
le = LabelEncoder(); y = le.fit_transform(y_raw); W = list(le.classes_); K = len(W)
rng = np.random.default_rng(RS)
test_pages = set()
for w in W:
    pages = sorted(set(groups[y_raw == w]))
    test_pages.add(pages[rng.integers(len(pages))])
te = np.isin(groups, sorted(test_pages)); tr = ~te
model = Pipeline([("scaler", StandardScaler()),
                  ("pca", PCA(n_components=N_PCA, svd_solver="randomized", random_state=RS)),
                  ("clf", LogisticRegression(C=C_VALUE, max_iter=3000, random_state=RS))]).fit(X[tr], y[tr])
P = model.predict_proba(X[te])
pg, yt, pn = groups[te], y_raw[te], patch_no[te]
patch_ok = (P.argmax(1) == y[te])
pages = sorted(test_pages, key=lambda p: (W.index(p.split("/")[0]), p))
avg = pd.DataFrame(P).groupby(pg).mean().loc[pages]
page_true = pd.Series(yt, index=pg).groupby(level=0).first().loc[pages]
page_ok = (avg.to_numpy().argmax(1) == le.transform(page_true))
print(f"Python check: patches {patch_ok.sum()}/{len(patch_ok)} = {patch_ok.mean():.4f}, "
      f"pages {page_ok.sum()}/{len(page_ok)} = {page_ok.mean():.4f}")

# ── styles ──
F = "Arial"
NAVY, LIGHT, BAND = "1F3864", "D9E1F2", "F7F9FC"
f_title = Font(name=F, size=15, bold=True, color=NAVY)
f_sub = Font(name=F, size=10, italic=True, color="595959")
f_head = Font(name=F, size=10, bold=True, color="FFFFFF")
f_block = Font(name=F, size=12, bold=True, color=NAVY)
f_body = Font(name=F, size=10)
f_bold = Font(name=F, size=10, bold=True)
f_input = Font(name=F, size=10, color="0000FF")        # model output (data)
f_link = Font(name=F, size=10, color="008000")         # link to another sheet
fill = lambda c: PatternFill("solid", start_color=c, end_color=c)
thin = Side(style="thin", color="D0D7E2")
GREEN, RED = fill("C6EFCE"), fill("FFC7CE")

wb = Workbook()


def sheet(name, title, sub):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"], ws["A2"] = title, sub
    ws["A1"].font, ws["A2"].font = f_title, f_sub
    return ws


def header(ws, row, labels, col=1):
    for j, h in enumerate(labels):
        c = ws.cell(row, col + j, h)
        c.font, c.fill = f_head, fill(NAVY)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def ok_format(ws, rng):
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Yes"'], fill=GREEN))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"No"'], fill=RED))


# ════════ Patch Probabilities (model output, 798 x 40) ════════
pp = sheet("Patch Probabilities", "Step 1 - Model output: probability of each writer for every test patch",
           "Blue numbers = output of the trained model (Logistic Regression on AlexNet patch features). "
           "Each row sums to 1.")
HR = 4                                   # header row
N = len(P); R0, R1 = HR + 1, HR + len(P)
header(pp, HR, ["Patch", "Page", "True Writer"] + W)
for i in range(N):
    r = R0 + i
    pp.cell(r, 1, f"{pg[i]} #{int(pn[i]) + 1}").font = f_body
    pp.cell(r, 2, pg[i]).font = f_body
    pp.cell(r, 3, yt[i]).font = f_body
    for j in range(K):
        c = pp.cell(r, 4 + j, float(P[i, j])); c.font, c.number_format = f_input, "0.000"
PC0, PC1 = L(4), L(3 + K)                # probability columns D .. AQ
pp.conditional_formatting.add(f"{PC0}{R0}:{PC1}{R1}", ColorScaleRule(
    start_type="num", start_value=0, start_color="FFFFFF", end_type="max", end_color="5B9BD5"))
pp.freeze_panes = pp.cell(R0, 4)
pp.column_dimensions["A"].width, pp.column_dimensions["B"].width, pp.column_dimensions["C"].width = 18, 14, 8
for j in range(K):
    pp.column_dimensions[L(4 + j)].width = 6.5
WROW = f"'Patch Probabilities'!${PC0}${HR}:${PC1}${HR}"      # writer names (header)

# ════════ Patch Predictions (formulas) ════════
pr = sheet("Patch Predictions", "Step 2 - Each patch on its own: predicted writer = writer with the highest probability",
           "Predicted Writer = INDEX(writer names, MATCH(MAX(probabilities), probabilities, 0)).  "
           "Correct = Yes if Predicted Writer = True Writer.")
header(pr, HR, ["Patch", "Page", "True Writer", "Predicted Writer", "Highest Probability",
                "Probability of True Writer", "Correct?"])
for i in range(N):
    r = R0 + i
    row = f"'Patch Probabilities'!${PC0}${r}:${PC1}${r}"
    pr.cell(r, 1, f"='Patch Probabilities'!A{r}").font = f_link
    pr.cell(r, 2, f"='Patch Probabilities'!B{r}").font = f_link
    pr.cell(r, 3, f"='Patch Probabilities'!C{r}").font = f_link
    pr.cell(r, 4, f"=INDEX({WROW},MATCH(MAX({row}),{row},0))").font = f_bold
    c = pr.cell(r, 5, f"=MAX({row})"); c.font, c.number_format = f_body, "0.000"
    c = pr.cell(r, 6, f"=INDEX({row},MATCH(C{r},{WROW},0))"); c.font, c.number_format = f_body, "0.000"
    pr.cell(r, 7, f'=IF(D{r}=C{r},"Yes","No")').font = f_bold
    for k in range(1, 8):
        pr.cell(r, k).alignment = Alignment(horizontal="center")
ok_format(pr, f"G{R0}:G{R1}")
pr.freeze_panes = pr.cell(R0, 2)
for col, w in zip("ABCDEFG", (18, 14, 12, 14, 14, 16, 11)):
    pr.column_dimensions[col].width = w

# ════════ Page Average Probabilities (formulas, 40 x 40) ════════
pa = sheet("Page Average Probabilities",
           "Step 3 - Voting: average each writer's probability over all patches of the page",
           "Each cell = AVERAGEIF(page column, this page, that writer's probabilities) over the page's 14-20 patches.")
header(pa, HR, ["Page", "Patches"] + W)
PR0, PR1 = HR + 1, HR + len(pages)
for i, p in enumerate(pages):
    r = PR0 + i
    pa.cell(r, 1, p).font = f_bold
    pa.cell(r, 2, f"=COUNTIF('Patch Probabilities'!$B${R0}:$B${R1},$A{r})").font = f_body
    for j in range(K):
        col = L(4 + j)
        c = pa.cell(r, 3 + j, f"=AVERAGEIF('Patch Probabilities'!$B${R0}:$B${R1},$A{r},"
                                f"'Patch Probabilities'!{col}${R0}:{col}${R1})")
        c.font, c.number_format = f_body, "0.000"
AC0, AC1 = L(3), L(2 + K)
pa.conditional_formatting.add(f"{AC0}{PR0}:{AC1}{PR1}", ColorScaleRule(
    start_type="num", start_value=0, start_color="FFFFFF", end_type="max", end_color="5B9BD5"))
pa.freeze_panes = pa.cell(PR0, 3)
pa.column_dimensions["A"].width, pa.column_dimensions["B"].width = 14, 9
for j in range(K):
    pa.column_dimensions[L(3 + j)].width = 6.5
AWROW = f"'Page Average Probabilities'!${AC0}${HR}:${AC1}${HR}"

# ════════ Page Voting (formulas) ════════
pv = sheet("Page Voting", "Step 4 - Page decision: writer with the highest average probability",
           "Patch-level and page-level result for each of the 40 test pages.")
header(pv, HR, ["Page", "True Writer", "Patches", "Patches Correct", "Patch Accuracy (this page)",
                "Page Prediction (vote)", "Avg Probability of Predicted", "Avg Probability of True Writer",
                "Page Correct?"])
for i, p in enumerate(pages):
    r = PR0 + i
    arow = f"'Page Average Probabilities'!${AC0}${r}:${AC1}${r}"
    pv.cell(r, 1, f"='Page Average Probabilities'!A{r}").font = f_link
    pv.cell(r, 2, f"=INDEX('Patch Probabilities'!$C${R0}:$C${R1},"
                  f"MATCH(A{r},'Patch Probabilities'!$B${R0}:$B${R1},0))").font = f_link
    pv.cell(r, 3, f"='Page Average Probabilities'!B{r}").font = f_link
    pv.cell(r, 4, f"=COUNTIFS('Patch Predictions'!$B${R0}:$B${R1},A{r},"
                  f"'Patch Predictions'!$G${R0}:$G${R1},\"Yes\")").font = f_body
    c = pv.cell(r, 5, f"=D{r}/C{r}"); c.font, c.number_format = f_body, "0%"
    pv.cell(r, 6, f"=INDEX({AWROW},MATCH(MAX({arow}),{arow},0))").font = f_bold
    c = pv.cell(r, 7, f"=MAX({arow})"); c.font, c.number_format = f_body, "0.000"
    c = pv.cell(r, 8, f"=INDEX({arow},MATCH(B{r},{AWROW},0))"); c.font, c.number_format = f_body, "0.000"
    pv.cell(r, 9, f'=IF(F{r}=B{r},"Yes","No")').font = f_bold
    for k in range(1, 10):
        pv.cell(r, k).alignment = Alignment(horizontal="center")
ok_format(pv, f"I{PR0}:I{PR1}")
pv.conditional_formatting.add(f"E{PR0}:E{PR1}", ColorScaleRule(
    start_type="num", start_value=0, start_color="F8696B", mid_type="num", mid_value=0.5,
    mid_color="FFEB84", end_type="num", end_value=1, end_color="63BE7B"))
pv.freeze_panes = pv.cell(PR0, 2)
for col, w in zip("ABCDEFGHI", (14, 11, 9, 10, 14, 14, 14, 14, 11)):
    pv.column_dimensions[col].width = w
tot = PR1 + 2
pv.cell(tot, 1, "Total").font = f_bold
pv.cell(tot, 3, f"=SUM(C{PR0}:C{PR1})").font = f_bold
pv.cell(tot, 4, f"=SUM(D{PR0}:D{PR1})").font = f_bold
c = pv.cell(tot, 5, f"=D{tot}/C{tot}"); c.font, c.number_format = f_bold, "0.0%"
pv.cell(tot, 8, "Pages correct:").font = f_bold
pv.cell(tot, 9, f'=COUNTIF(I{PR0}:I{PR1},"Yes")&" / {len(pages)}"').font = f_bold

# ════════ Example Page (walk-through) ════════
# a page that is decided correctly although many of its patches are wrong, and a page decided wrongly
acc_by_page = pd.Series(patch_ok, index=pg).groupby(level=0).mean().loc[pages]
ex_ok = acc_by_page[page_ok].idxmin()
ex_bad = acc_by_page[~page_ok].index[0] if (~page_ok).any() else None
ex = sheet("Example Page", "Worked example: how one page's patches vote",
           "Columns show the true writer and the writers that won any patch of this page. Values link to the other sheets.")


def example_block(row, page, note):
    rows = [R0 + i for i in range(N) if pg[i] == page]
    true_w = page_true[page]
    winners = [W[k] for k in P[[i for i in range(N) if pg[i] == page]].argmax(1)]
    shown = [true_w] + [w for w in dict.fromkeys(winners) if w != true_w]
    shown = shown[:6]
    ex.cell(row, 1, f"Page {page}  (true writer: {true_w})").font = f_block
    ex.cell(row + 1, 1, note).font = f_sub
    h = row + 2
    header(ex, h, ["Patch"] + [f"P(writer {w})" for w in shown] + ["Patch Prediction (all 40 writers)", "Correct?"])
    for k, r in enumerate(rows):
        rr = h + 1 + k
        ex.cell(rr, 1, f"='Patch Probabilities'!A{r}").font = f_link
        for j, w in enumerate(shown):
            col = L(4 + W.index(w))
            c = ex.cell(rr, 2 + j, f"='Patch Probabilities'!{col}{r}"); c.font, c.number_format = f_link, "0.000"
        ex.cell(rr, 2 + len(shown), f"='Patch Predictions'!D{r}").font = f_link
        ex.cell(rr, 3 + len(shown), f"='Patch Predictions'!G{r}").font = f_link
        for j in range(1, 4 + len(shown)):
            ex.cell(rr, j).alignment = Alignment(horizontal="center")
    last = h + len(rows)
    ok_format(ex, f"{L(3 + len(shown))}{h + 1}:{L(3 + len(shown))}{last}")
    a = last + 1
    ex.cell(a, 1, "Page average").font = f_bold
    for j in range(len(shown)):
        c = ex.cell(a, 2 + j, f"=AVERAGE({L(2 + j)}{h + 1}:{L(2 + j)}{last})")
        c.font, c.number_format, c.fill = f_bold, "0.000", fill(LIGHT)
        c.alignment = Alignment(horizontal="center")
    prow = PR0 + pages.index(page)
    s = a + 2
    lines = [("Patches on this page", f"=COUNTA(A{h + 1}:A{last})", "0"),
             ("Patches correct", f'=COUNTIF({L(3 + len(shown))}{h + 1}:{L(3 + len(shown))}{last},"Yes")', "0"),
             ("Patch accuracy on this page", f"=B{s + 1}/B{s}", "0%"),
             ("Page decision (highest average of all 40 writers)", f"='Page Voting'!F{prow}", "@"),
             ("Page correct?", f"='Page Voting'!I{prow}", "@")]
    for k, (lab, fml, fmt) in enumerate(lines):
        ex.cell(s + k, 1, lab).font = f_bold
        c = ex.cell(s + k, 2, fml); c.font, c.number_format = f_bold, fmt
        c.alignment = Alignment(horizontal="center")
    ok_format(ex, f"B{s + 4}")
    return s + len(lines) + 2


r = example_block(4, ex_ok, "Many single patches are wrong, but the correct writer still has the highest page average.")
if ex_bad is not None:
    example_block(r, ex_bad, "A failure: enough patches point to the same wrong writer that its average wins.")
ex.column_dimensions["A"].width = 44
for j in range(2, 12):
    ex.column_dimensions[L(j)].width = 14

# ════════ How It Works (first sheet) ════════
hw = wb.active; hw.title = "How It Works"; wb.move_sheet(hw, offset=-(len(wb.sheetnames) - 1))
hw.sheet_view.showGridLines = False
hw["A1"], hw["A2"] = "How page accuracy is obtained from the patches", \
    ("Model: AlexNet FC7 patch features + Logistic Regression (Grid Search: C = 0.001, 64 PCA components) - "
     "rank 1 in 2_patched/results/ml_classifiers_patch_results_alexnet.xlsx. 40 test pages, 798 test patches.")
hw["A1"].font, hw["A2"].font = f_title, f_sub
steps = [
    ("1", "Patch Probabilities", "The trained model gives every test patch a probability for each of the 40 writers (each row sums to 1)."),
    ("2", "Patch Predictions", "Each patch alone: the writer with the highest probability is its prediction. Patch accuracy = correct patches / all patches."),
    ("3", "Page Average Probabilities", "Voting: for each page, average each writer's probability over the page's 14-20 patches."),
    ("4", "Page Voting", "The writer with the highest average is the page's prediction. Page accuracy = correct pages / all pages."),
    ("-", "Example Page", "A worked example of one page (and one page that fails)."),
]
header(hw, 4, ["Step", "Sheet", "What happens"])
for k, (n, s_, d) in enumerate(steps):
    r = 5 + k
    hw.cell(r, 1, n).font = f_bold
    c = hw.cell(r, 2, s_); c.hyperlink, c.font = f"#'{s_}'!A1", Font(name=F, size=10, color="0563C1", underline="single")
    hw.cell(r, 3, d).font = f_body
    hw.cell(r, 3).alignment = Alignment(wrap_text=True, vertical="top")
    hw.cell(r, 1).alignment = Alignment(horizontal="center", vertical="top")
s0 = 5 + len(steps) + 1
hw.cell(s0, 1, "Result").font = f_block
header(hw, s0 + 1, ["", "Patch level (each patch alone)", "Page level (after voting)"])
res = [("Test samples", f"=COUNTA('Patch Predictions'!A{R0}:A{R1})", f"=COUNTA('Page Voting'!A{PR0}:A{PR1})", "0"),
       ("Correct", f"=COUNTIF('Patch Predictions'!G{R0}:G{R1},\"Yes\")",
        f"=COUNTIF('Page Voting'!I{PR0}:I{PR1},\"Yes\")", "0"),
       ("Accuracy", f"=B{s0 + 3}/B{s0 + 2}", f"=C{s0 + 3}/C{s0 + 2}", "0.0%")]
for k, (lab, f1, f2, fmt) in enumerate(res):
    r = s0 + 2 + k
    hw.cell(r, 1, lab).font = f_bold
    for col, fml in ((2, f1), (3, f2)):
        c = hw.cell(r, col, fml); c.font, c.number_format = f_bold, fmt
        c.alignment = Alignment(horizontal="center")
        if lab == "Accuracy":
            c.fill, c.font = fill(LIGHT), Font(name=F, size=12, bold=True, color=NAVY)
k0 = s0 + 6
hw.cell(k0, 1, "Why page accuracy is higher").font = f_block
why = ["One patch holds only a few words, so single patches are often wrong.",
       "The wrong patches usually point to different writers, while most patches support the true writer.",
       "Averaging the probabilities (soft voting) lets the consistent, confident evidence win, so the page is still identified correctly.",
       "Page accuracy is not a formula of the patch-accuracy number: it is counted directly from the voted page decisions (see Page Voting)."]
for k, t in enumerate(why):
    hw.cell(k0 + 1 + k, 1, "-").font = f_body
    hw.cell(k0 + 1 + k, 2, t).font = f_body
    hw.merge_cells(start_row=k0 + 1 + k, start_column=2, end_row=k0 + 1 + k, end_column=3)
hw.cell(k0 + 6, 1, "Colour key").font = f_block
hw.cell(k0 + 7, 1, "0.123").font = f_input
hw.cell(k0 + 7, 2, "Blue = model output (data)").font = f_body
hw.cell(k0 + 8, 1, "0.123").font = f_link
hw.cell(k0 + 8, 2, "Green = linked from another sheet").font = f_body
hw.cell(k0 + 9, 1, "0.123").font = f_bold
hw.cell(k0 + 9, 2, "Black = calculated by a formula in this sheet").font = f_body
hw.column_dimensions["A"].width, hw.column_dimensions["B"].width, hw.column_dimensions["C"].width = 30, 34, 95
hw.cell(s0 + 4, 3).comment = Comment("Matches 'Test Pages Correct' 38/40 and 'Confusion Matrix (patch Correct/Total)' "
                                     "501/798 for Logistic Regression (Grid Search) in "
                                     "ml_classifiers_patch_results_alexnet.xlsx.", "chandu242006")
wb.save(OUT)
print("Saved", OUT, "| example pages:", ex_ok, ex_bad)
