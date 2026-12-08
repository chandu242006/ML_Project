"""
Step 1 of the presentation: figures + numbers from the existing results (read-only).

  presentation/figures/heatmap.png           classifier x metric heatmap (patch-based final run)
  presentation/figures/confusion_matrix.png  best model (Logistic Regression), test patches
  presentation/deck_data.json                table rows, ROC points, learning curve, before/after, meta

Run with the project venv:  venv\\Scripts\\python.exe presentation\\make_figures.py
"""
import json, re, shutil, tempfile, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, LabelEncoder, label_binarize
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_curve, roc_auc_score, accuracy_score
warnings.filterwarnings("ignore")

RS = 42
PROJ = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
FIG = OUT / "figures"; FIG.mkdir(parents=True, exist_ok=True)
INK, BLUE, RED, GREY = "#1C2B39", "#2E86AB", "#D1495B", "#8A97A6"
plt.rcParams.update({"font.family": "Calibri", "font.size": 11, "axes.edgecolor": GREY,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})


def read_xlsx(path, **kw):
    """Read a copy, so a workbook open in Excel is never locked or touched."""
    tmp = Path(tempfile.gettempdir()) / ("deck_" + Path(path).name)
    shutil.copy(path, tmp)
    return pd.read_excel(tmp, **kw)


patch = read_xlsx(PROJ / "ml_classifiers_patch_based/ml_classifiers_patch_results.xlsx", sheet_name=None)
best = patch["Best per Classifier"]
before = read_xlsx(PROJ / "outputs/ml_classifiers_results_before_regularization.xlsx",
                   sheet_name="Best per Classifier")
meta = read_xlsx(PROJ / "ml_classifiers_meta_model/ml_meta_model_results.xlsx", sheet_name="Summary")
num = lambda s: pd.to_numeric(s, errors="coerce")

# ── 1. Results table ──
table = [{"rank": int(r["Rank"]), "clf": r["Classifier Name"], "tuning": r["Tuning"],
          "train_page": float(r["Train Page Accuracy"]), "test_page": float(r["Test Page Accuracy"]),
          "page_gap": float(r["Page Train-Test Gap"]), "train_patch": float(r["Training Accuracy * (patch)"]),
          "test_patch": float(r["Test Accuracy (patch)"]), "f1": float(r["F1-Score (Macro, patch)"]),
          "auc": float(num(pd.Series([r["ROC-AUC (Macro OvR, patch)"]]))[0]),
          "status_page": r["Fit Status (page)"], "status_patch": r["Fit Status (patch)"]}
         for _, r in best.iterrows()]

# ── 2. Heatmap ──
cols = {"Train Page Accuracy": "Train acc\n(page)", "Test Page Accuracy": "Test acc\n(page)",
        "SGKF Page Acc Mean": "5-fold CV acc\n(page)", "Training Accuracy * (patch)": "Train acc\n(patch)",
        "Test Accuracy (patch)": "Test acc\n(patch)", "F1-Score (Macro, patch)": "F1\n(patch)",
        "ROC-AUC (Macro OvR, patch)": "ROC-AUC\n(patch)"}
H = best.set_index("Classifier Name")[list(cols)].apply(num)
cmap = LinearSegmentedColormap.from_list("ink", ["#FFFFFF", "#BFDCEB", BLUE, INK])
fig, ax = plt.subplots(figsize=(8.6, 7.4))
ax.imshow(H.values, cmap=cmap, vmin=0, vmax=1, aspect="auto")
for i in range(H.shape[0]):
    for j in range(H.shape[1]):
        v = H.values[i, j]
        ax.text(j, i, "–" if np.isnan(v) else f"{v:.2f}", ha="center", va="center", fontsize=10,
                color="white" if v > 0.6 else INK)
ax.set_xticks(range(H.shape[1]), list(cols.values()), fontsize=10)
ax.set_yticks(range(H.shape[0]), H.index, fontsize=10.5)
ax.xaxis.tick_top()
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "heatmap.png", dpi=200, transparent=True)
plt.close(fig)

# ── 3. Confusion matrix (best model, test patches) ──
cm = patch["CM - Logistic Regression"].set_index(patch["CM - Logistic Regression"].columns[0])
labels = [c[2:] for c in cm.columns]
M = cm.to_numpy(float)
Mn = M / M.sum(1, keepdims=True)
fig, ax = plt.subplots(figsize=(7.2, 6.6))
im = ax.imshow(Mn, cmap=cmap, vmin=0, vmax=1)
# Calibri below 8 pt renders blank in matplotlib here, so 8 pt is the floor
ax.set_xticks(range(len(labels)), labels, fontsize=8, rotation=90)
ax.set_yticks(range(len(labels)), labels, fontsize=8)
ax.set_xlabel("Predicted writer", fontsize=11); ax.set_ylabel("True writer", fontsize=11)
ax.tick_params(length=0)
cb = fig.colorbar(im, fraction=0.046, pad=0.03); cb.ax.tick_params(labelsize=9); cb.outline.set_visible(False)
cb.set_label("Share of the writer's test patches", fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "confusion_matrix.png", dpi=200, transparent=True)
plt.close(fig)

# ── 4. Refit the best model (Logistic Regression, Grid Search) on the same split ──
FEAT = PROJ / "features"
X = np.load(FEAT / "alexnet_patch_features.npy")
y_raw = np.load(FEAT / "alexnet_patch_labels.npy")
groups = np.load(FEAT / "alexnet_patch_groups.npy")
le = LabelEncoder(); y = le.fit_transform(y_raw); K = len(le.classes_)
rng = np.random.default_rng(RS)                       # identical to the patch pipeline's split
test_pages = set()
for w in le.classes_:
    pages = sorted(set(groups[y_raw == w]))
    test_pages.add(pages[rng.integers(len(pages))])
te = np.isin(groups, sorted(test_pages)); tr = ~te

lr_row = best[best["Classifier Name"] == "Logistic Regression"].iloc[0]
params = dict(re.findall(r"(\w+)=([\w.]+)", lr_row["Best Hyperparameters"]))
C, ncomp = float(params.get("C", 1.0)), int(params.get("pca__n_components", 128))


def make_lr():
    return Pipeline([("scaler", StandardScaler()),
                     ("pca", PCA(n_components=ncomp, svd_solver="randomized", random_state=RS)),
                     ("clf", LogisticRegression(C=C, max_iter=3000, random_state=RS))])


def page_scores(S, y_, g_):
    df = pd.DataFrame(S); df["_g"] = g_
    agg = df.groupby("_g").mean()
    truth = pd.Series(y_, index=g_).groupby(level=0).first().loc[agg.index].to_numpy()
    return agg.to_numpy(), truth


m = make_lr().fit(X[tr], y[tr])
S = m.predict_proba(X[te])
patch_acc = accuracy_score(y[te], S.argmax(1))
P, pt = page_scores(S, y[te], groups[te])
page_acc = (P.argmax(1) == pt).mean()
print(f"Refit LR (C={C}, PCA={ncomp}): test patch acc {patch_acc:.4f} (xlsx {lr_row['Test Accuracy (patch)']:.4f}), "
      f"test page acc {page_acc:.3f} (xlsx {lr_row['Test Page Accuracy']:.3f})")

grid = np.unique(np.r_[np.linspace(0, 0.1, 41), np.linspace(0.1, 1, 46)])
Yb = label_binarize(y[te], classes=range(K)); Pb = label_binarize(pt, classes=range(K))
f1_, t1_, _ = roc_curve(Yb.ravel(), S.ravel())
f2_, t2_, _ = roc_curve(Pb.ravel(), P.ravel())
roc = {"fpr": grid.round(4).tolist(),
       "tpr_patch": np.interp(grid, f1_, t1_).round(4).tolist(),
       "tpr_page": np.interp(grid, f2_, t2_).round(4).tolist(),
       "auc_patch_micro": float(roc_auc_score(Yb.ravel(), S.ravel())),
       "auc_patch_macro": float(roc_auc_score(y[te], S, multi_class="ovr", average="macro")),
       "auc_page_micro": float(roc_auc_score(Pb.ravel(), P.ravel()))}

# ── 5. Training/testing curve: accuracy vs training pages per writer ──
train_pages = {w: sorted(set(groups[tr & (y_raw == w)])) for w in le.classes_}
curve = []
for k in range(1, 5):
    keep = np.isin(groups, [p for w in le.classes_ for p in train_pages[w][:k]])
    mk = make_lr().fit(X[keep], y[keep])
    St, Se = mk.predict_proba(X[keep]), mk.predict_proba(X[te])
    Pe, pe_t = page_scores(Se, y[te], groups[te])
    Ptr, ptr_t = page_scores(St, y[keep], groups[keep])
    curve.append({"pages": k, "patches": int(keep.sum()),
                  "train_patch": accuracy_score(y[keep], St.argmax(1)), "test_patch": accuracy_score(y[te], Se.argmax(1)),
                  "train_page": float((Ptr.argmax(1) == ptr_t).mean()), "test_page": float((Pe.argmax(1) == pe_t).mean())})
    print(f"  {k} train pages/writer: {curve[-1]}")

# ── 6. Before (whole-page 224x224, 200 samples) vs after (patches) ──
b = before.set_index("Classifier Name"); a = best.set_index("Classifier Name")
order = list(a.index)
before_after = [{"clf": c, "before_train": float(b.loc[c, "Training Accuracy *"]), "before_test": float(b.loc[c, "Test Accuracy"]),
                 "after_train": float(a.loc[c, "Train Page Accuracy"]), "after_test": float(a.loc[c, "Test Page Accuracy"])}
                for c in order if c in b.index]

# ── 7. Base + meta model experiment (faculty's blending scheme) ──
mm = meta.set_index("Classifier Name")
meta_rows = [{"clf": c, "old_test": float(mm.loc[c, "OLD Test Acc (Testing 1, 40)"]),
              "meta_inner_train": float(mm.loc[c, "META Inner CV Train Acc"]),
              "meta_test": float(mm.loc[c, "META Test Acc (Testing 2, 32)"]),
              "base_test2": float(mm.loc[c, "BASE Test Acc (Testing 2, 32)"])} for c in mm.index]

json.dump({"table": table, "roc": roc, "curve": curve, "before_after": before_after, "meta": meta_rows,
           "lr": {"C": C, "pca": ncomp, "patch_acc": patch_acc, "page_acc": page_acc}},
          open(OUT / "deck_data.json", "w"), indent=1)
print("Saved figures and deck_data.json")
