"""
Figures explaining the patch-based setup (for reports / presentations).

  outputs/figures/1_page_to_patches.png   how one page is cut into 224 x 224 patches
  outputs/figures/2_train_test_split.png  80:20 split BY PAGE + grouped 5-fold CV

Run after extract_alexnet_patches.py:
  python 2_patched/code/make_patch_figures.py [WRITER/PAGE]     e.g. B/page_1 (default)
"""
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pathlib import Path
from PIL import Image

STAGE_DIR = Path(__file__).resolve().parent.parent       # 2_patched
PROJECT_DIR = STAGE_DIR.parent                            # handwriting_biometric
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(str(PROJECT_DIR / "1_normal" / "code"))   # preprocess.py (whole-page pipeline)
from extract_alexnet_patches import PATCH, MARGIN, MAX_PATCHES, handwriting_mask
from preprocess import get_whole_page_image_pipeline

DATASET_PATH = PROJECT_DIR / "dataset" / "done"
FIG_DIR = STAGE_DIR / "results" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

KEEP, REJECT, TRAIN, TEST = "#1a9850", "#d73027", "#4575b4", "#f46d43"

index = pd.read_csv(STAGE_DIR / "features" / "alexnet_patch_index.csv")
page_id = sys.argv[1] if len(sys.argv) > 1 else "B/page_1"
writer, stem = page_id.split("/")
page_path = next((DATASET_PATH / writer).glob(stem + ".*"))
img = Image.open(page_path).convert("RGB")
W, H = img.size
kept = index[index["Page"] == page_id]
kept_pos = {(r.Left, r.Top): r.Patch for r in kept.itertuples()}

# ─────────────── Figure 1: page -> patches ───────────────
fig = plt.figure(figsize=(17, 9.5))
gs = fig.add_gridspec(2, 4, width_ratios=[1.35, 0.9, 0.9, 0.9], hspace=0.35, wspace=0.25)

ax = fig.add_subplot(gs[:, 0])
ax.imshow(img)
m = int(MARGIN * min(W, H))
ax.add_patch(Rectangle((m, m), W - 2 * m, H - 2 * m, fill=False, ls=":", lw=1.2, ec="grey"))
mask = handwriting_mask(np.asarray(img.convert("L")))
n_grid = 0
for top in range(m, H - PATCH - m + 1, PATCH):
    for left in range(m, W - PATCH - m + 1, PATCH):
        n_grid += 1
        k = kept_pos.get((left, top))
        ink = mask[top:top + PATCH, left:left + PATCH].mean()
        if k is not None:
            ax.add_patch(Rectangle((left, top), PATCH, PATCH, fill=True, fc=KEEP, alpha=0.12))
            ax.add_patch(Rectangle((left, top), PATCH, PATCH, fill=False, ec=KEEP, lw=2))
            ax.text(left + 8, top + 30, f"#{k + 1}", color=KEEP, fontsize=10, weight="bold")
        else:
            ax.add_patch(Rectangle((left, top), PATCH, PATCH, fill=True, fc=REJECT, alpha=0.18))
            ax.add_patch(Rectangle((left, top), PATCH, PATCH, fill=False, ec=REJECT, lw=2, ls="--"))
            ax.text(left + 8, top + 30, f"ink {ink:.0%}", color=REJECT, fontsize=8, weight="bold")
ax.set_title(f"① Original page {page_id}  ({W}×{H} px)\n"
             f"{n_grid} grid cells of 224×224  →  {len(kept)} kept (green), "
             f"{n_grid - len(kept)} rejected (red)", fontsize=11)
ax.axis("off")

# old input: whole page shrunk to 224
ax = fig.add_subplot(gs[0, 1])
ax.imshow(get_whole_page_image_pipeline()(img))
ax.set_title("② OLD input: whole page → 224×224\nstrokes shrink to ~1 px (style lost)", fontsize=10,
             color=REJECT)
ax.axis("off")

# zoom of the same small area, old vs new
x0, y0 = kept.iloc[0][["Left", "Top"]]
side = max(W, H)
s = 224 / side                                   # scale used by the old pipeline
ox, oy = (side - W) // 2, (side - H) // 2        # padding offsets
old_small = get_whole_page_image_pipeline()(img).crop(
    (int((x0 + ox) * s), int((y0 + oy) * s), int((x0 + ox + PATCH) * s), int((y0 + oy + PATCH) * s)))
ax = fig.add_subplot(gs[1, 1])
ax.imshow(old_small.resize((224, 224), Image.NEAREST))
ax.set_title(f"Same area in OLD input\n(only {old_small.width}×{old_small.height} px of information)",
             fontsize=10, color=REJECT)
ax.axis("off")

# new: example kept patches at full resolution
for i, r in enumerate(kept.sort_values("Patch").head(4).itertuples()):
    ax = fig.add_subplot(gs[i // 2, 2 + i % 2])
    ax.imshow(img.crop((r.Left, r.Top, r.Left + PATCH, r.Top + PATCH)))
    ax.set_title(f"③ NEW input: patch #{r.Patch + 1}  (224×224)\nhandwriting ink {r[6]:.0%}"
                 if i == 0 else f"patch #{r.Patch + 1}  (ink {r[6]:.0%})", fontsize=10,
                 color=KEEP)
    for sp in ax.spines.values():
        sp.set_edgecolor(KEEP); sp.set_linewidth(3)
    ax.set_xticks([]); ax.set_yticks([])

fig.suptitle("How each handwritten page is divided for AlexNet", fontsize=15, weight="bold", y=0.995)
fig.text(0.5, 0.01,
         "Rules: 224×224 = AlexNet's input size  •  non-overlapping grid  •  3% page border skipped  •  "
         f"ruled lines removed before measuring ink  •  keep the {MAX_PATCHES} most handwritten patches "
         "(min 1% ink)\nResult: 200 pages → 3,974 patches (≈20 per page, ≈99 per writer instead of 5)",
         ha="center", fontsize=10.5, bbox=dict(fc="#f7f7f7", ec="grey"))
f1 = FIG_DIR / "1_page_to_patches.png"
fig.savefig(f1, dpi=130, bbox_inches="tight")
plt.close(fig)

# ─────────────── Figure 2: 80:20 split by page + grouped CV ───────────────
writers = sorted(index["Writer"].unique())
pages_per_writer = index.groupby("Writer")["Page"].nunique()
rng = np.random.default_rng(42)
test_page = {w: rng.integers(5) for w in writers}   # illustration: one random page per writer
n_show = 8
patches_per_page = index.groupby("Page").size()

fig, axes = plt.subplots(1, 3, figsize=(20, 8), gridspec_kw={"width_ratios": [1.05, 1, 1.05], "wspace": 0.12})

# (a) correct: split by page
ax = axes[0]
for i, w in enumerate(writers[:n_show]):
    for p in range(5):
        is_test = p == test_page[w]
        ax.add_patch(Rectangle((p, n_show - 1 - i), 0.92, 0.85, fc=TEST if is_test else TRAIN))
        ax.text(p + 0.46, n_show - 1 - i + 0.42, f"page {p + 1}", ha="center", va="center",
                color="white", fontsize=8.5, weight="bold")
    ax.text(-0.15, n_show - 1 - i + 0.42, f"Writer {w}", ha="right", va="center", fontsize=9)
ax.text(2.5, -0.55, f"… and {len(writers) - n_show} more writers (40 in total)   •   each page ≈ 20 patches",ha="center", fontsize=9,
        style="italic")
n_test_patches = sum(patches_per_page[f"{w}/page_{test_page[w] + 1}"]
                     for w in writers if f"{w}/page_{test_page[w] + 1}" in patches_per_page)
ax.set_title(f"✔ CORRECT: 80:20 split BY PAGE\nper writer: 4 pages train | 1 page test\n"
             f"Train: 160 pages ≈ {len(index) - n_test_patches:,} patches\n"
             f"Test: 40 pages ≈ {n_test_patches:,} patches", fontsize=10.5, color=KEEP)
ax.set_xlim(-1.6, 5.1); ax.set_ylim(-0.9, n_show + 0.1); ax.axis("off")
ax.legend(handles=[Rectangle((0, 0), 1, 1, fc=TRAIN), Rectangle((0, 0), 1, 1, fc=TEST)],
          labels=["Train (80%)", "Test (20%)"], loc="upper center", bbox_to_anchor=(0.5, 0.0),
          ncol=2, frameon=False)

# (b) wrong: random patch split
ax = axes[1]
pr = np.random.default_rng(7)
for i in range(n_show):
    for p in range(5):
        for j in range(20):
            c = TEST if pr.random() < 0.2 else TRAIN
            ax.add_patch(Rectangle((p + (j % 5) * 0.18, n_show - 1 - i + (j // 5) * 0.21), 0.16, 0.19, fc=c))
ax.set_title("✘ WRONG: random 80:20 split of PATCHES\npatches of the SAME page land in train AND test\n"
             "→ leakage: model recognises the page, not the writer\n(fake high accuracy)",
             fontsize=10.5, color=REJECT)
ax.set_xlim(-0.2, 5.1); ax.set_ylim(-0.9, n_show + 0.1); ax.axis("off")

# (c) grouped 5-fold CV
ax = axes[2]
for f in range(5):
    for p in range(5):
        ax.add_patch(Rectangle((p, 4 - f), 0.92, 0.85, fc=TEST if p == f else TRAIN))
        ax.text(p + 0.46, 4 - f + 0.42, f"page {p + 1}", ha="center", va="center", color="white",
                fontsize=8.5, weight="bold")
    ax.text(-0.15, 4 - f + 0.42, f"Fold {f + 1}", ha="right", va="center", fontsize=10)
ax.text(2.5, -0.45, "(shown for one writer; StratifiedGroupKFold does this for all 40,\n"
        "and shuffles which page goes to which fold)", ha="center", fontsize=9, style="italic")
ax.set_title("Stratified GROUP 5-Fold CV (group = page)\neach fold validates on 1 unseen page per writer\n"
             "every page is used for validation exactly once\n ", fontsize=10.5)
ax.set_xlim(-1.3, 5.1); ax.set_ylim(-0.9, 5.1); ax.axis("off")

fig.suptitle("How the data is split for training and testing", fontsize=15, weight="bold", y=1.04)
fig.text(0.5, -0.02,
         "Prediction for a test page = vote (average probability) over its ~20 patches  →  "
         "writer identified per PAGE, the same unit as the old 200-image setup",
         ha="center", fontsize=10.5, bbox=dict(fc="#f7f7f7", ec="grey"))
f2 = FIG_DIR / "2_train_test_split.png"
fig.savefig(f2, dpi=130, bbox_inches="tight")
plt.close(fig)
print(f"Saved:\n  {f1}\n  {f2}")
