"""
Builds a cleaned, organised copy of every result workbook in 1_normal, 2_patched and 3_meta_model.

  * Each workbook is processed on its own; nothing is compared across files or folders.
  * Output mirrors the original folder structure and file names under organized_results/.
  * Originals are only read (from a temporary copy), never modified.

Run from the project folder:  venv\\Scripts\\python.exe organized_results\\organize_excel_files.py
"""
import re
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
FOLDERS = ("1_normal", "2_patched", "3_meta_model")

# ───────────────────────────── styles ─────────────────────────────
NAVY, GROUP_BG, BAND, LINE = "1F3864", "D9E1F2", "F7F9FC", "D0D7E2"
F_TITLE = Font(name="Calibri", size=16, bold=True, color=NAVY)
F_SUB = Font(name="Calibri", size=10, italic=True, color="595959")
F_HEAD = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
F_GROUP = Font(name="Calibri", size=10.5, bold=True, color=NAVY)
F_BODY = Font(name="Calibri", size=10.5)
F_BOLD = Font(name="Calibri", size=10.5, bold=True)
F_BLOCK = Font(name="Calibri", size=12, bold=True, color=NAVY)
F_LINK = Font(name="Calibri", size=10.5, color="0563C1", underline="single")
FILL = lambda c: PatternFill("solid", start_color=c, end_color=c)
THIN = Side(style="thin", color=LINE)
B_CELL = Border(bottom=THIN)
B_HEAD = Border(left=Side(style="thin", color="FFFFFF"), right=Side(style="thin", color="FFFFFF"))
STATUS = {"GOOD FIT": ("C6EFCE", "006100"), "GOOD FIT (moderate gap)": ("E2EFDA", "375623"),
          "OVERFITTING": ("FFC7CE", "9C0006"), "UNDERFITTING": ("FFEB9C", "9C5700"),
          "LOW": ("C6EFCE", "006100"), "MODERATE": ("FFF2CC", "7F6000"), "HIGH": ("FFC7CE", "9C0006")}
SELECTED_FILL, TEST_FILL = FILL("DDEBF7"), FILL("FCE4D6")
INT_COLS = {"Rank", "Epochs", "Epoch", "Best Epoch", "Pages", "Rows", "Images", "Patches",
            "Epochs (Training 2)", "Encoded"}


# ───────────────────────────── generic helpers ─────────────────────────────
def read_book(path):
    tmp = Path(tempfile.gettempdir()) / f"org_{path.parent.name}_{path.name}"
    shutil.copy(path, tmp)
    return pd.read_excel(tmp, sheet_name=None)


def na_clean(df):
    return df.replace({"N/A": np.nan, "n/a": np.nan, "": np.nan})


def is_subset(small, big, key):
    """True when every column of `small` exists in `big` with the same values (rows matched on key)."""
    if not set(small.columns) <= set(big.columns):
        return False
    m = small.merge(big[list(small.columns)], on=key, suffixes=("", "__b"), how="left")
    for c in small.columns:
        if c == key:
            continue
        a, b = m[c], m[c + "__b"]
        na, nb = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
        if na.notna().all() and nb.notna().all():
            if not np.allclose(na, nb, atol=1e-9):
                return False
        elif not (a.astype(str) == b.astype(str)).all():
            return False
    return True


def split_pm(df, src, mean_name, std_name, notes, tol=1.5e-4):
    """'0.5050 +/- 0.0640' text column -> numeric mean / std columns (mean checked against an existing column)."""
    parts = df[src].astype(str).str.extract(r"(-?[\d.]+)\s*\+/-\s*(-?[\d.]+)").astype(float)
    if mean_name in df:
        assert np.allclose(df[mean_name].astype(float), parts[0], atol=tol), f"{src} mean mismatch"
    else:
        df.insert(df.columns.get_loc(src), mean_name, parts[0])
    if std_name in df:
        assert np.allclose(df[std_name].astype(float), parts[1], atol=tol), f"{src} std mismatch"
    else:
        df.insert(df.columns.get_loc(src), std_name, parts[1])
    df.drop(columns=src, inplace=True)
    notes.add(f"Text column '{src}' (mean +/- std) replaced by numeric columns "
              f"'{mean_name}' and '{std_name}'.")


def drop_error_cols(df, pairs, notes):
    for err, acc in pairs:
        if err in df:
            assert np.allclose(df[err], 1 - df[acc], atol=2e-4), f"{err} is not 1 - {acc}"
            df.drop(columns=err, inplace=True)
            notes.add(f"Column '{err}' removed: it always equals 1 - '{acc}'.")


def ordered(df, groups):
    cols = [c for _, cs in groups for c in cs if c in df.columns]
    left = [c for c in df.columns if c not in cols]
    assert not left, f"columns not placed in a group: {left}"
    return df[cols]


def yes_no(df, cols):
    for c in cols:
        if c in df:
            df[c] = df[c].map(lambda v: "Yes" if v in (True, "True", 1) else ("No" if v in (False, "False", 0) else v))
    return df


def writer_sort_key(s):
    """Writers A..Z then AA..AN (as in the dataset), pages by number."""
    s = str(s)
    w, _, p = s.partition("/")
    n = re.findall(r"\d+", p)
    return (len(w), w, int(n[0]) if n else 0, p)


# ───────────────────────────── workbook writer ─────────────────────────────
class Book:
    def __init__(self, rel_path):
        self.rel = rel_path
        self.wb = Workbook()
        self.contents = self.wb.active
        self.contents.title = "Contents"
        self.guide, self.notes, self.header_cells = [], set(), {"Contents": set()}

    def sheet(self, name, description, title=None, subtitle=None):
        assert len(name) <= 31, name
        ws = self.wb.create_sheet(name)
        self.guide.append((name, description))
        self.header_cells[name] = set()
        ws.sheet_view.showGridLines = False
        ws.cell(1, 1, title or name).font = F_TITLE
        if subtitle:
            ws.cell(2, 1, subtitle).font = F_SUB
        return ws

    # -- tables --
    def table(self, ws, df, row, groups=None, freeze_cols=0, autofilter=True, freeze=True, row_fill=None):
        cols = list(df.columns)
        if groups:
            gmap = {c: g for g, cs in groups for c in cs}
            c = 0
            while c < len(cols):
                g, c2 = gmap.get(cols[c], ""), c
                while c2 + 1 < len(cols) and gmap.get(cols[c2 + 1], "") == g:
                    c2 += 1
                for k in range(c, c2 + 1):
                    cell = ws.cell(row, k + 1)
                    cell.fill, cell.border = FILL(GROUP_BG), Border(left=THIN if k == c else None,
                                                                     right=THIN if k == c2 else None)
                ws.cell(row, c + 1, g).font = F_GROUP
                self.header_cells[ws.title].add((row, c + 1, "group"))   # not used for column widths
                ws.cell(row, c + 1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                if c2 > c:
                    ws.merge_cells(start_row=row, start_column=c + 1, end_row=row, end_column=c2 + 1)
                c = c2 + 1
            ws.row_dimensions[row].height = 30
            row += 1
        hdr = row
        for j, c in enumerate(cols, 1):
            cell = ws.cell(hdr, j, c)
            cell.font, cell.fill, cell.border = F_HEAD, FILL(NAVY), B_HEAD
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            self.header_cells[ws.title].add((hdr, j))
        ws.row_dimensions[hdr].height = 42
        fmts = [self._fmt(c, df[c]) for c in cols]
        for i, rec in enumerate(df.itertuples(index=False), start=1):
            r = hdr + i
            band = FILL(BAND) if i % 2 == 0 else None
            extra = row_fill(df.iloc[i - 1]) if row_fill else None
            for j, v in enumerate(rec, 1):
                cell = ws.cell(r, j, self._val(v))
                cell.font, cell.border, cell.number_format = F_BODY, B_CELL, fmts[j - 1]
                if isinstance(cell.value, str):
                    cell.alignment = Alignment(vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                if extra is not None:
                    cell.fill = extra
                elif band is not None:
                    cell.fill = band
                if isinstance(v, str) and v in STATUS:
                    bg, fg = STATUS[v]
                    cell.fill, cell.font = FILL(bg), Font(name="Calibri", size=10.5, bold=True, color=fg)
                    cell.alignment = Alignment(horizontal="center", vertical="center")
        last = hdr + len(df)
        if autofilter and len(df):
            ws.auto_filter.ref = f"A{hdr}:{get_column_letter(len(cols))}{last}"
        if freeze:
            ws.freeze_panes = ws.cell(hdr + 1, freeze_cols + 1)
        return last + 2

    @staticmethod
    def _val(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating,)):
            return float(v)
        if isinstance(v, (bool, np.bool_)):
            return "Yes" if v else "No"
        return v

    @staticmethod
    def _fmt(name, s):
        num = pd.to_numeric(s, errors="coerce")
        if s.dtype == object and num.notna().sum() < s.notna().sum():
            return "General"
        if name in INT_COLS or (num.dropna() % 1 == 0).all() and ("Lambda" not in name) and num.dropna().abs().max() > 1:
            return "0"
        if "Time" in name:
            return "0.0"
        if "Lambda" in name:
            return "General"
        return "0.0000"

    def kv(self, ws, df, row, title=None):
        if title:
            ws.cell(row, 1, title).font = F_BLOCK
            row += 1
        return self.table(ws, df, row, autofilter=False, freeze=False)

    def block(self, ws, row, title, df):
        ws.cell(row, 1, title).font = F_BLOCK
        return self.table(ws, df, row + 1, autofilter=False, freeze=False)

    # -- confusion matrix --
    def confusion(self, name, description, src, title, unit):
        lab_t = [str(v)[2:] if str(v).startswith("T:") else str(v) for v in src.iloc[:, 0]]
        lab_p = [str(c)[2:] if str(c).startswith("P:") else str(c) for c in src.columns[1:]]
        assert lab_t == lab_p, f"{name}: row/column labels differ"
        M = src.iloc[:, 1:].to_numpy(dtype=int)
        n, ok = int(M.sum()), int(np.trace(M))
        ws = self.sheet(name, description, title,
                        f"{n} {unit}  ·  correct (diagonal): {ok}  ·  rows = true writer, columns = predicted writer")
        K, hdr = len(lab_t), 4
        heads = ["True \\ Predicted"] + lab_p + ["Total", "Correct", "Recall"]
        for j, h in enumerate(heads, 1):
            c = ws.cell(hdr, j, h)
            c.font, c.fill, c.border = F_HEAD, FILL(NAVY), B_HEAD
            c.alignment = Alignment(horizontal="center", vertical="center", text_rotation=0)
        for i in range(K):
            r = hdr + 1 + i
            c = ws.cell(r, 1, lab_t[i]); c.font, c.fill = F_BOLD, FILL(GROUP_BG)
            c.alignment = Alignment(horizontal="center")
            for j in range(K):
                c = ws.cell(r, 2 + j, int(M[i, j]))
                c.alignment = Alignment(horizontal="center")
                c.font = F_BOLD if i == j else Font(name="Calibri", size=10, color="7F7F7F" if M[i, j] == 0 else "000000")
            tot, cor = int(M[i].sum()), int(M[i, i])
            for k, v in enumerate([tot, cor, (cor / tot) if tot else None]):
                c = ws.cell(r, 2 + K + k, v)
                c.font, c.fill, c.alignment = F_BODY, FILL(BAND), Alignment(horizontal="center")
                c.number_format = "0.00" if k == 2 else "0"
        rng = f"B{hdr + 1}:{get_column_letter(1 + K)}{hdr + K}"
        ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                          end_type="max", end_color="5B9BD5"))
        ws.column_dimensions["A"].width = 16
        for j in range(2, 2 + K):
            ws.column_dimensions[get_column_letter(j)].width = 5.2
        for j in range(2 + K, 5 + K):
            ws.column_dimensions[get_column_letter(j)].width = 9
        ws.freeze_panes = ws.cell(hdr + 1, 2)
        return ws

    # -- finishing --
    def autosize(self, ws, cap=55):
        if ws.title == "Contents" or ws.title.startswith("CM"):
            return
        widths = {}
        for row in ws.iter_rows(min_row=3):
            for c in row:
                if c.value is None or (c.row, c.column, "group") in self.header_cells.get(ws.title, ()):
                    continue
                if (c.row, c.column) in self.header_cells.get(ws.title, ()):
                    w = min(len(str(c.value)), 16) + 2
                elif isinstance(c.value, float):
                    w = 9
                else:
                    w = len(str(c.value)) + 2
                widths[c.column] = max(widths.get(c.column, 8), w)
        for col, w in widths.items():
            ws.column_dimensions[get_column_letter(col)].width = min(w, cap)

    def finish(self, about, glossary, out_path):
        ws = self.contents
        ws.sheet_view.showGridLines = False
        ws.cell(1, 1, Path(self.rel).name).font = F_TITLE
        ws.cell(2, 1, f"Cleaned and organised copy of: {self.rel.replace('/', chr(92))}").font = F_SUB
        ws.cell(4, 1, "About this workbook").font = F_BLOCK
        ws.cell(5, 1, about).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells("A5:B5"); ws.row_dimensions[5].height = 15 * (1 + len(about) // 120)
        r = 7
        ws.cell(r, 1, "Sheets").font = F_BLOCK
        r = self.table(ws, pd.DataFrame(self.guide, columns=["Sheet", "What it contains"]), r + 1,
                       autofilter=False, freeze=False)
        for i in range(len(self.guide)):
            c = ws.cell(r - 2 - len(self.guide) + 1 + i, 1)
            c.hyperlink, c.font = f"#'{c.value}'!A1", F_LINK
        ws.cell(r, 1, "Glossary").font = F_BLOCK
        r = self.table(ws, pd.DataFrame(glossary, columns=["Term", "Meaning"]), r + 1, autofilter=False, freeze=False)
        ws.cell(r, 1, "How this file was organised").font = F_BLOCK
        notes = sorted(self.notes)
        self.table(ws, pd.DataFrame({"#": range(1, len(notes) + 1), "Change": notes}), r + 1,
                   autofilter=False, freeze=False)
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 38, 120
        for row in ws.iter_rows(min_row=7):
            for c in row:
                if c.column == 2 or (c.column == 1 and isinstance(c.value, str) and len(c.value) > 38):
                    c.alignment = Alignment(wrap_text=True, vertical="top")
        for s in self.wb.worksheets:
            self.autosize(s)
            s.page_setup.orientation = "landscape"
            s.page_setup.fitToWidth, s.page_setup.fitToHeight = 1, 0
            s.sheet_properties.pageSetUpPr.fitToPage = True
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self.wb.save(out_path)


# ───────────────────────────── shared sheet builders ─────────────────────────────
def dataset_sheet(book, x, extra_title=None):
    ws = book.sheet("Dataset Info", "Dataset, split and method settings recorded with these results, "
                    "plus the encoding of the 40 writer labels.", "Dataset and method settings")
    r = book.kv(ws, x["Dataset Info"], 3)
    if "Class Labels" in x:
        lab = x["Class Labels"].rename(columns={"Original": "Writer"})
        book.kv(ws, lab, r, "Writer label encoding")
        book.notes.add("'Class Labels' sheet moved into 'Dataset Info' (writer label encoding table).")


def model_info_sheet(book, x):
    ws = book.sheet("Model Info", "Network architecture, frozen/trainable layers, loss, optimiser, "
                    "augmentation and selection rule.", "Model settings")
    book.kv(ws, x["Model Info"], 3)


def split_sheet(book, df, name="Train-Test Split", description=None, sizes=None, order=None):
    df = df.copy()
    lead = [c for c in ("Writer", "Page", "Set") if c in df]
    df = df[lead + [c for c in df.columns if c not in lead]]
    df = df.iloc[sorted(range(len(df)), key=lambda i: writer_sort_key(df["Page"].iloc[i]))].reset_index(drop=True)
    meta = sizes is not None
    ws = book.sheet(name, description or "Which pages are in the training and test sets "
                    "(test rows highlighted).", "Train / test assignment of every page",
                    "Highlighted rows = Testing 2 (meta test) pages." if meta else "Highlighted rows = test pages.")
    r = 3
    if sizes is not None:
        r = book.kv(ws, sizes, r, "Split sizes")
        ws.cell(r, 1, "Page assignment").font = F_BLOCK
        r += 1
    book.table(ws, df, r, freeze_cols=2,
               row_fill=lambda s: TEST_FILL if "Test" in str(s["Set"]) and "meta train" not in str(s["Set"]) else None)


# ───────────────────────────── layout: classifier results (1_normal / 2_patched) ─────────────────────────────
def groups_classifier(patch):
    model = ("Model", ["Rank", "Classifier", "Category", "Tuning Strategy", "Best Hyperparameters"])
    if not patch:
        return [model,
                ("Tuning search (inner CV on training set)", ["Inner CV Train Acc", "Inner CV Val Acc"]),
                ("Hold-out test split", ["Training Accuracy", "Test Accuracy", "Test Correct / Total",
                                         "Precision (Macro)", "Recall (Macro)", "F1-Score (Macro)",
                                         "ROC-AUC (Macro OvR)"]),
                ("Cross-validation (5-fold, all samples)", ["K-Fold Mean", "K-Fold Std", "Stratified K-Fold Mean",
                                                            "Stratified K-Fold Std", "SKF Train Acc"]),
                ("Fit diagnosis", ["Train-Test Gap", "SKF Train-Val Gap", "Overfitting Risk", "Fit Status"]),
                ("Runtime", ["Fit / Search Time (s)"])]
    return [model] + patch_groups() + [("Runtime", ["Fit / Search Time (s)"])]


def patch_groups(tuning=True):
    g = [("Tuning search (inner CV, patch level)", ["Inner CV Train Acc (patch)", "Inner CV Val Acc (patch)"])] if tuning else []
    return g + [
        ("Page level: hold-out test", ["Train Page Accuracy", "Test Page Accuracy", "Test Pages Correct",
                                       "Page Train-Test Gap"]),
        ("Page level: cross-validation", ["GKF Page Acc Mean", "SGKF Page Train Acc", "SGKF Page Acc Mean",
                                          "SGKF Page Acc Std", "SGKF Page Gap"]),
        ("Page level: fit", ["Overfitting Risk (page)", "Fit Status (page)"]),
        ("Patch level: hold-out test", ["Train Patch Accuracy", "Test Patch Accuracy", "Test Patches Correct",
                                        "Precision (Macro, patch)", "Recall (Macro, patch)", "F1-Score (Macro, patch)",
                                        "ROC-AUC (Macro OvR, patch)", "Patch Train-Test Gap"]),
        ("Patch level: cross-validation", ["GKF Patch Acc Mean", "GKF Patch Acc Std", "SGKF Patch Train Acc",
                                           "SGKF Patch Acc Mean", "SGKF Patch Acc Std", "SGKF Patch Gap"]),
        ("Patch level: fit", ["Overfitting Risk (patch)", "Fit Status (patch)"])]


RENAME_COMMON = {"Classifier Name": "Classifier", "Tuning": "Tuning Strategy",
                 "Inner CV Val Acc (Search)": "Inner CV Val Acc", "Training Accuracy *": "Training Accuracy",
                 "Confusion Matrix (Correct/Total)": "Test Correct / Total",
                 "Fit/Search Time (sec)": "Fit / Search Time (s)",
                 "Training Accuracy * (patch)": "Train Patch Accuracy", "Test Accuracy (patch)": "Test Patch Accuracy",
                 "Confusion Matrix (patch Correct/Total)": "Test Patches Correct"}


def prep_patch_metrics(df, notes):
    split_pm(df, "Group K-Fold CV (5, patch)", "GKF Patch Acc Mean", "GKF Patch Acc Std", notes)
    split_pm(df, "Stratified Group K-Fold CV (5, patch) *", "SGKF Patch Acc Mean", "SGKF Patch Acc Std", notes)


def prep_classifier_results(df, patch, notes):
    df = na_clean(df.copy())
    if patch:
        prep_patch_metrics(df, notes)
    else:
        split_pm(df, "K-Fold CV (5)", "K-Fold Mean", "K-Fold Std", notes)
        split_pm(df, "Stratified K-Fold CV (5) *", "Stratified K-Fold Mean", "Stratified K-Fold Std", notes)
        drop_error_cols(df, [("Training Error", "Training Accuracy *"), ("Test Error", "Test Accuracy")], notes)
    df = df.rename(columns=RENAME_COMMON)
    df["Best Hyperparameters"] = df["Best Hyperparameters"].replace({"default": "default (library settings)"})
    return ordered(df, groups_classifier(patch))


def classifier_book(rel, x, patch):
    book, notes = Book(rel), None
    notes = book.notes
    G = groups_classifier(patch)
    best = prep_classifier_results(x["Best per Classifier"], patch, notes)
    allr = prep_classifier_results(x["All Results"], patch, notes)
    unit_main = "page-level and patch-level" if patch else "hold-out and cross-validation"

    ws = book.sheet("Best per Classifier", "One row per classifier: the tuning strategy chosen for it, with all "
                    f"{unit_main} metrics, ranked.", "Best tuning strategy per classifier (ranked)",
                    "Ranking rule: see 'Ranking' in Dataset Info.")
    book.table(ws, best, 3, groups=G, freeze_cols=2)

    ws = book.sheet("All Results", "Every classifier under every tuning strategy (Default, Grid, Random, "
                    "Bayesian) with all metrics.", "All results: every classifier x tuning strategy")
    book.table(ws, allr, 3, groups=G, freeze_cols=3)   # 'All Results' has no Rank column

    oc = x.get("Overfitting Check")
    if oc is not None and is_subset(oc, x["Best per Classifier"], "Rank"):
        notes.add("Sheet 'Overfitting Check' removed: all of its columns are already in 'Best per Classifier'.")

    tun = [(n, s) for n, s in x.items() if n.startswith("Tuning - ")]
    labels = {"Test Accuracy": "Test Accuracy", "F1-Score": "F1-Score (Macro)",
              "Stratified K-Fold": "Stratified K-Fold Mean", "Training Accuracy": "Training Accuracy",
              "Train-Test Gap": "Train-Test Gap", "Fit Status": "Fit Status",
              "Test Page Acc": "Test Page Accuracy", "SGKF Page Acc": "SGKF Page Acc Mean",
              "Test Patch Acc": "Test Patch Accuracy", "F1 patch": "F1-Score (Macro, patch)",
              "Page Gap": "Page Train-Test Gap", "Patch Gap": "Patch Train-Test Gap",
              "Fit Status page": "Fit Status (page)", "Fit Status patch": "Fit Status (patch)"}
    ws = book.sheet("By Tuning Strategy", "One block per metric: each classifier's value under the four tuning "
                    "strategies side by side.", "Metrics by tuning strategy",
                    "Each block shows one metric; columns are the four tuning strategies.")
    r = 3
    for n, s in tun:
        key = n[len("Tuning - "):].strip()
        r = book.block(ws, r, labels.get(key, key), s.rename(columns={"Classifier Name": "Classifier"}))
    book.notes.add(f"The {len(tun)} 'Tuning - ...' sheets were combined into one sheet, 'By Tuning Strategy' "
                   "(one block per metric).")

    logs = na_clean(x["Search Logs"].copy()).rename(columns={
        "Search": "Search Strategy", "Params": "Hyperparameters", "Mean CV Acc": "Mean Val Acc",
        "Mean CV Acc (patch)": "Mean Val Acc", "Mean Train Acc (patch)": "Mean Train Acc",
        "Std CV Acc": "Std Val Acc"})
    logs = yes_no(logs, ["Within Gap Target", "Selected"])
    n0 = len(logs); logs = logs.drop_duplicates().reset_index(drop=True)
    if n0 != len(logs):
        notes.add(f"'Search Logs': {n0 - len(logs)} exact duplicate rows (identical setting and scores) removed.")
    lvl = " (patch)" if patch else ""
    LG = [("Setting", ["Classifier", "Search Strategy", "Hyperparameters"]),
          (f"Inner CV result{lvl}", ["Mean Train Acc", "Mean Val Acc", "Std Val Acc", "Train-Val Gap"]),
          ("Selection", ["Within Gap Target", "Selection Score", "Selected"])]
    ws = book.sheet("Search Logs", "Every hyperparameter setting tried by Grid, Random and Bayesian search, "
                    "with its inner-CV scores (selected settings highlighted).", "Hyperparameter search log",
                    "Highlighted rows = setting selected by that search.")
    book.table(ws, ordered(logs, LG), 3, groups=LG, freeze_cols=2,
               row_fill=lambda s: SELECTED_FILL if s["Selected"] == "Yes" else None)

    unit = "test patches" if patch else "test samples"
    for clf in best["Classifier"]:
        src = x.get(f"CM - {clf}")
        if src is None:
            continue
        book.confusion(f"CM - {clf}"[:31], f"Confusion matrix of {clf} (best tuning) on the {unit}.", src,
                       f"Confusion matrix: {clf}", unit)
    book.notes.add("Confusion-matrix sheets ordered by rank; 'T:'/'P:' label prefixes removed; per-writer Total, "
                   "Correct and Recall columns added.")
    if "Train-Test Split" in x:
        split_sheet(book, x["Train-Test Split"])
    dataset_sheet(book, x)
    book.notes.add("Column names cleaned (asterisks removed, consistent naming); 'N/A' entries left blank.")
    book.notes.add("Columns grouped under section headers; header rows frozen and filterable.")

    info = dict(zip(x["Dataset Info"].iloc[:, 0], x["Dataset Info"].iloc[:, 1]))
    if patch:
        about = (f"Writer identification with 17 classifiers on patch features ({info.get('Feature File')}). "
                 f"Each 224x224 handwriting patch is classified, and each page is assigned to a writer by averaging "
                 f"its patches' class probabilities. Split: {info.get('Split')}. Every classifier was run with "
                 f"default settings and tuned by Grid, Random and Bayesian search.")
    else:
        about = (f"Writer identification with 17 classifiers on {info.get('Total Samples')} page images "
                 f"({info.get('Feature File')}, {info.get('Num Classes')} writers). Split {info.get('Split Ratio')} "
                 f"({info.get('Train Size')} train / {info.get('Test Size')} test). Every classifier was run with "
                 f"default settings and tuned by Grid, Random and Bayesian search.")
    return book, about, classifier_glossary(patch, info)


def classifier_glossary(patch, info):
    g = [("Tuning Strategy", "Default = library default hyperparameters (no search); Grid Search; Random Search; "
                             "Bayesian Optimization (Optuna TPE)."),
         ("Best Hyperparameters", "Setting chosen by the search (pca__n_components = PCA size used before the classifier)."),
         ("Inner CV Train / Val Acc", f"Mean training / validation accuracy of the chosen setting in the tuning "
                                      f"cross-validation ({info.get('Tuning Inner CV')}); blank for Default.")]
    if patch:
        g += [("Page level", "Writer predicted per page: " + str(info.get("Page prediction"))),
              ("Patch level", "Prediction for a single 224x224 patch (stricter than page level)."),
              ("Test Pages / Patches Correct", "Correctly identified test pages (of 40) / test patches."),
              ("GKF", "Group K-Fold CV: " + str(info.get("Group K-Fold CV"))),
              ("SGKF", "Stratified Group K-Fold CV: " + str(info.get("Stratified Group K-Fold CV"))),
              ("... Train Acc / Gap (CV)", "Mean training accuracy inside the CV folds; gap = training minus "
                                           "validation accuracy.")]
    else:
        g += [("Training / Test Accuracy", "Accuracy on the training / test part of the hold-out split."),
              ("Test Correct / Total", "Correctly identified test samples / number of test samples."),
              ("K-Fold / Stratified K-Fold", f"5-fold cross-validation accuracy over all samples "
                                             f"(mean and standard deviation); stratified = each fold keeps the writer balance."),
              ("SKF Train Acc", "Mean training accuracy inside the stratified K-fold folds."),
              ("Train-Test Gap / SKF Train-Val Gap", "Training accuracy minus test (or validation) accuracy.")]
    g += [("Precision / Recall / F1 (Macro)", "Averaged equally over the 40 writers."),
          ("ROC-AUC (Macro OvR)", "Area under the ROC curve, one-vs-rest, averaged over writers."),
          ("Overfitting Risk", f"HIGH: {info.get('HIGH Overfitting')}; MODERATE: {info.get('MODERATE Overfitting')}; "
                               "LOW otherwise."),
          ("Fit Status", f"OVERFITTING = HIGH risk; UNDERFITTING = {info.get('Underfitting')}; GOOD FIT "
                         "(moderate gap) = MODERATE risk; GOOD FIT = LOW risk."),
          ("Search Logs: Within Gap Target", "Inner train-val gap within the tuning limit "
                                              f"({info.get('Tuning Objective')})."),
          ("Search Logs: Selection Score", "Score used to pick the setting (validation accuracy, penalised when "
                                           "the gap target is missed)."),
          ("Rank", str(info.get("Ranking")))]
    return g


# ───────────────────────────── layout: AlexNet fine-tuning (2_patched) ─────────────────────────────
def finetune_book(rel, x):
    book = Book(rel)
    notes = book.notes
    am = na_clean(x["All Metrics"].copy())
    if is_subset(x["Summary"], x["All Metrics"], "Rank"):
        notes.add("Sheet 'Summary' removed: all of its columns are already in 'Results by Variant'.")
    prep_patch_metrics(am, notes)
    am = am.rename(columns={**RENAME_COMMON, "Validation Acc (patch, selection)": "Validation Patch Acc (selection)",
                            "Time (sec)": "Training Time (s)"})
    G = [("Variant", ["Rank", "Variant", "Penalty", "Lambda", "Augmentation", "Epochs",
                      "Validation Patch Acc (selection)"])] + patch_groups(tuning=False) + [("Runtime", ["Training Time (s)"])]
    ws = book.sheet("Results by Variant", "One row per fine-tuning variant (regularisation / augmentation) with all "
                    "page-level and patch-level metrics, ranked.", "Fine-tuned AlexNet: results per variant")
    book.table(ws, ordered(am, G), 3, groups=G, freeze_cols=2)

    vs = yes_no(x["Validation Search"].copy().rename(columns={
        "variant": "Variant", "penalty": "Penalty", "lambda": "Lambda", "augmentation": "Augmentation",
        "best_epoch": "Best Epoch", "train_acc": "Train Patch Acc", "val_acc": "Val Patch Acc",
        "train_page_acc": "Train Page Acc", "val_page_acc": "Val Page Acc", "patch_gap": "Patch Gap",
        "page_gap": "Page Gap", "score": "Selection Score", "selected": "Selected"}), ["Augmentation", "Selected"])
    VG = [("Setting", ["Variant", "Penalty", "Lambda", "Augmentation", "Best Epoch"]),
          ("Patch level", ["Train Patch Acc", "Val Patch Acc", "Patch Gap"]),
          ("Page level", ["Train Page Acc", "Val Page Acc", "Page Gap"]),
          ("Selection", ["Selection Score", "Selected"])]
    ws = book.sheet("Validation Search", "Every lambda tried for each variant on the validation pages; the selected "
                    "setting per variant is highlighted.", "Lambda / epoch selection on validation pages",
                    "Highlighted rows = selected setting.")
    book.table(ws, ordered(vs, VG), 3, groups=VG, freeze_cols=1,
               row_fill=lambda s: SELECTED_FILL if s["Selected"] == "Yes" else None)

    ec = x["Epoch Curves"].copy().rename(columns={
        "variant": "Variant", "lambda": "Lambda", "epoch": "Epoch", "loss": "Loss", "train_acc": "Train Patch Acc",
        "val_acc": "Val Patch Acc", "train_page_acc": "Train Page Acc", "val_page_acc": "Val Page Acc"})
    EG = [("Setting", ["Variant", "Lambda", "Epoch"]), ("Training", ["Loss"]),
          ("Patch level", ["Train Patch Acc", "Val Patch Acc"]), ("Page level", ["Train Page Acc", "Val Page Acc"])]
    ws = book.sheet("Epoch Curves", "Loss and training / validation accuracy after every epoch, for every variant "
                    "and lambda tried.", "Training curves per epoch")
    book.table(ws, ordered(ec, EG), 3, groups=EG, freeze_cols=3)

    short = {"L1 + augmentation": "L1 + Aug", "L2 + augmentation": "L2 + Aug", "Augmentation only": "Aug Only",
             "No regularization, no augmentation": "No Reg, No Aug"}
    for v in am["Variant"]:
        for lvl, unit in (("page", "test pages"), ("patch", "test patches")):
            src = next(s for n, s in x.items() if n.startswith(f"CM {lvl} - ") and v.startswith(n[len(f"CM {lvl} - "):]))
            book.confusion(f"CM {lvl.title()} - {short.get(v, v)}", f"Confusion matrix of '{v}' on the {unit}.",
                           src, f"Confusion matrix ({lvl} level): {v}", unit)
    notes.add("Confusion-matrix sheets renamed with full variant names (originals were cut off) and ordered by rank; "
              "'T:'/'P:' prefixes removed; per-writer Total, Correct and Recall added.")
    notes.add("Lower-case column names in 'Validation Search' and 'Epoch Curves' renamed to readable headings.")
    split_sheet(book, x["Train-Test Split"])
    model_info_sheet(book, x)
    dataset_sheet(book, x)
    info = dict(zip(x["Dataset Info"].iloc[:, 0], x["Dataset Info"].iloc[:, 1]))
    about = ("Writer identification by fine-tuning AlexNet's last layer on 224x224 handwriting patches, in four "
             "variants (L1 or L2 weight penalty with augmentation, augmentation only, neither). "
             f"Split: {info.get('Split')}. Pages are predicted by {info.get('Page prediction')}.")
    gl = [("Variant", "Regularisation / augmentation setting of the fine-tuned output layer."),
          ("Penalty / Lambda", "Weight penalty on the new output layer (L1, L2 or none) and its strength."),
          ("Epochs", "Training epochs chosen on the validation pages."),
          ("Validation Patch Acc (selection)", f"Patch accuracy on the validation pages ({info.get('Validation (selection)')})."),
          ("Page level", "Writer predicted per page: " + str(info.get("Page prediction"))),
          ("Patch level", "Prediction for a single 224x224 patch."),
          ("GKF / SGKF", f"Group K-Fold ({info.get('Group K-Fold CV')}) / Stratified Group K-Fold "
                         f"({info.get('Stratified Group K-Fold CV')})."),
          ("Overfitting Risk / Fit Status", f"HIGH / OVERFITTING: {info.get('HIGH Overfitting')}; "
                                            f"UNDERFITTING: {info.get('Underfitting')}."),
          ("Selection Score / Selected", "Score used to choose lambda and epochs; 'Yes' marks the chosen setting.")]
    return book, about, gl


# ───────────────────────────── layout: meta model (3_meta_model) ─────────────────────────────
META_ORDER = ["Model", "OLD", "BASE", "META", "FIXED", "Repeated", "Diff", "Runtime"]


def meta_book(rel, x):
    book = Book(rel)
    notes = book.notes
    finetune = "Model Info" in x
    am = na_clean(x["All Metrics"].copy())
    if is_subset(x["Summary"], x["All Metrics"], "Rank"):
        notes.add("Sheet 'Summary' removed: all of its columns are already in 'Results'.")
    for c in list(am.columns):
        m = re.match(r"^(.*) Test2 Acc \((\d+) splits\)$", c)
        if m:
            p, n = m.groups()
            mean_c = f"{p} Test2 Mean"
            split_pm(am, c, mean_c, f"{p} Test2 Acc Std ({n} draws)", notes, tol=1.5e-4)
            am = am.rename(columns={mean_c: f"{p} Test2 Acc Mean ({n} draws)"})
    am = am.rename(columns={"Classifier Name": "Classifier", "FIXED minus (Test2 Mean)": "FIXED META minus META (Test2 mean)",
                            "FIXED minus META (Test2 Mean)": "FIXED META minus META (Test2 mean)",
                            "FIXED minus BASE (Test2 Mean)": "FIXED META minus BASE (Test2 mean)",
                            "Time (sec)": "Run Time (s)"})

    def grp(c):
        if c in ("Rank", "Classifier", "Base Model", "Category", "Penalty", "Lambda (Training 2)", "Epochs (Training 2)"):
            return "Model"
        if "Test2 Acc" in c: return "Repeated"
        if "minus" in c: return "Diff"
        for k in ("FIXED", "META", "BASE", "OLD"):
            if c.startswith(k): return k
        return "Runtime"
    label = {"Model": "Model", "OLD": "OLD single model (Training 1 -> Testing 1)",
             "BASE": "BASE model (Training 2 -> Testing 2)",
             "META": "META variant (base model predicts its own Training 2 pages)",
             "FIXED": "FIXED META variant (out-of-fold Training 2 predictions)",
             "Repeated": "Repeated Training 2 / Testing 2 draws (Testing 2 accuracy)",
             "Diff": "Differences between repeated-draw means", "Runtime": "Runtime"}
    pref = {"BASE": 0, "META": 1, "FIXED": 2}
    cols = sorted(am.columns, key=lambda c: (META_ORDER.index(grp(c)),
                                             pref.get(c.split()[0], 0) if grp(c) == "Repeated" else 0,
                                             list(am.columns).index(c)))
    am = am[cols]
    G = [(label[g], [c for c in cols if grp(c) == g]) for g in META_ORDER]
    ws = book.sheet("Results", "One row per base model: the single model (OLD), the base model, and both meta-model "
                    "variants (META and FIXED META), with repeated-draw accuracies, ranked.",
                    "Base model + meta model results", "Section headers explain each model; see the Glossary in Contents.")
    book.table(ws, am, 3, groups=G, freeze_cols=2)

    sizes = x["Split Sizes"].copy()
    order = ["Training 2", "Testing 1", "Testing 2"]
    sizes = sizes.iloc[sorted(range(len(sizes)), key=lambda i: next(k for k, o in enumerate(order)
                                                                    if str(sizes["Set"].iloc[i]).startswith(o)))]
    ds = x["Data Split"].copy()
    rc = "Rows (images/patches)"
    if rc in ds:
        ds = ds.rename(columns={rc: "Images" if (ds[rc] == 1).all() else "Patches"})
    if "Rows" in sizes and "Pages" in sizes and (sizes["Rows"] == sizes["Pages"]).all():
        sizes = sizes.drop(columns="Rows")
        notes.add("'Split Sizes': 'Rows' column removed (identical to 'Pages': one image per page).")
    elif "Rows" in sizes:
        sizes = sizes.rename(columns={"Rows": "Patches"})
    split_sheet(book, ds, name="Data Split", sizes=sizes.reset_index(drop=True),
                description="Split sizes and the set (Training 2 / Testing 1 / Testing 2) of every page.")
    notes.add("'Split Sizes' and 'Data Split' combined into one 'Data Split' sheet (sizes on top).")

    key = "Base Model" if finetune else "Classifier"
    for _, row in am.iterrows():
        if finetune:
            pen = row["Penalty"]
            pairs = [(f"CM - {pen} META", f"CM META - {pen}", "META"), (f"CM - {pen} FIXED META", f"CM FIXED - {pen}", "FIXED META")]
        else:
            c = row["Classifier"]
            pairs = [(f"CM FAC - {c}", f"CM META - {c}", "META"), (f"CM FIX - {c}", f"CM FIXED - {c}", "FIXED META")]
        for src_name, out_name, var in pairs:
            src = x.get(src_name[:31])
            if src is None:
                continue
            book.confusion(out_name[:31], f"Confusion matrix of the {var} variant for {row[key]} on Testing 2.",
                           src, f"Confusion matrix: {var} variant, {row[key]}", "Testing 2 pages")
    notes.add("Confusion-matrix sheets renamed: 'CM FAC' -> 'CM META' (FACULTY = META variant), 'CM FIX' -> "
              "'CM FIXED' (FIXED META variant); ordered by rank; per-writer Total, Correct and Recall added "
              "(blank recall = writer has no Testing 2 page).")
    if finetune:
        model_info_sheet(book, x)
    dataset_sheet(book, x)
    notes.add("'mean +/- std' text columns replaced by numeric mean / std columns; columns grouped by model "
              "(OLD, BASE, META, FIXED META) under section headers.")

    info = dict(zip(x["Dataset Info"].iloc[:, 0], x["Dataset Info"].iloc[:, 1]))
    feat = info.get("Features (AlexNet FC7, no ReLU)") or info.get("Images") or next(
        (v for k, v in info.items() if str(k).startswith("Features")), "")
    about = (f"Base model + meta model (blending) experiment. Data: {feat}. {info.get('Split 1')}; then "
             f"{info.get('Split 2')}. The meta model ({info.get('Meta model')}) learns from the base model's "
             f"{info.get('Meta features')}.")
    gl = [("Training 1 / Testing 1", str(info.get("Split 1"))),
          ("Training 2 / Testing 2", str(info.get("Split 2"))),
          ("OLD", "Single model trained on Training 1 and tested on Testing 1 (reference within this file)."),
          ("BASE", f"Base model trained on {info.get('Base model trains on')}, tested on Testing 2."),
          ("META", str(info.get("FACULTY variant") or info.get("META variant"))),
          ("FIXED META", str(info.get("FIXED variant") or info.get("FIXED META variant"))),
          ("Meta training set (168)", str(info.get("Meta model trains on") or info.get("Meta trains on"))),
          ("Meta Inner CV Train / Val Acc / Gap", str(info.get("Meta inner CV"))),
          ("Test2 Acc Mean / Std (N draws)", str(info.get("Repeats"))),
          ("... minus ... (Test2 mean)", "Difference between the repeated-draw mean accuracies on Testing 2."),
          ("Overfitting Risk / Fit Status", f"HIGH / OVERFITTING: {info.get('HIGH Overfitting')}; "
                                            f"UNDERFITTING: {info.get('Underfitting')}."),
          ("Precision / Recall / F1 (Macro)", "Averaged equally over the writers, on Testing 2.")]
    return book, about, gl


# ───────────────────────────── driver ─────────────────────────────
def main():
    sources = sorted(p for d in FOLDERS for p in (ROOT / d).rglob("*.xlsx") if not p.name.startswith("~$"))
    for src in sources:
        rel = src.relative_to(ROOT).as_posix()
        x = read_book(src)
        if "Epoch Curves" in x:
            book, about, gl = finetune_book(rel, x)
        elif "Split Sizes" in x:
            book, about, gl = meta_book(rel, x)
        else:
            book, about, gl = classifier_book(rel, x, patch="Test Page Accuracy" in x["All Results"].columns)
        out = OUT / rel
        book.finish(about, gl, out)
        print(f"{rel}: {len(x)} sheets -> {len(book.wb.sheetnames)} sheets")


if __name__ == "__main__":
    main()
