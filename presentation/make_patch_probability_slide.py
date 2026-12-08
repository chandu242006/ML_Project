"""
One slide that shows how patch probabilities become a page decision, with REAL numbers.

Model : the best patch classifier in 2_patched/results/ml_classifiers_patch_results_alexnet.xlsx
        (Logistic Regression, Grid Search: StandardScaler -> PCA 64 -> LogisticRegression C=0.001),
        rebuilt on 2_patched/features/alexnet_patch_features.npy with the same train/test pages
        (one random test page per writer, seed 42). Checks that it reproduces the saved 38/40.
Output: presentation/figures/patch_probabilities_explained.png

Run from the project folder:
  python presentation/make_patch_probability_slide.py
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler

RS = 42
PROJECT = Path(__file__).resolve().parents[1]
F = PROJECT / '2_patched' / 'features'
OUT = PROJECT / 'presentation' / 'figures' / 'patch_probabilities_explained.png'
GREEN, RED, BLUE, GREY = '#1a8a4a', '#c8372d', '#2b5ea7', '#9aa3b8'

# ── data + split (same as 2_patched/code/ml_classifiers_patch_pipeline.py) ──
X = np.load(F / 'alexnet_patch_features.npy')
y_raw, groups = np.load(F / 'alexnet_patch_labels.npy'), np.load(F / 'alexnet_patch_groups.npy')
idx = pd.read_csv(F / 'alexnet_patch_index.csv')
le = LabelEncoder(); y = le.fit_transform(y_raw); W = le.classes_
rng = np.random.default_rng(RS)
test_pages = set()
for w in W:
    pages = sorted(set(groups[y_raw == w]))
    test_pages.add(pages[rng.integers(len(pages))])
te = np.isin(groups, sorted(test_pages)); tr = ~te

# ── best model from the results file ──
model = Pipeline([('scaler', StandardScaler()),
                  ('pca', PCA(n_components=64, svd_solver='randomized', random_state=RS)),
                  ('clf', LogisticRegression(C=0.001, max_iter=3000, random_state=RS))]).fit(X[tr], y[tr])
P = model.predict_proba(X[te]); pred = P.argmax(1); yt = y[te]; gt = groups[te]
patch_acc = (pred == yt).mean()

pages_te = sorted(set(gt))
rows = []
for p in pages_te:
    m = gt == p; true = yt[m][0]
    avg = P[m].mean(0)
    votes = np.bincount(pred[m], minlength=len(W))
    top = np.flatnonzero(votes == votes.max())
    rows.append({'page': p, 'true': true, 'n': m.sum(), 'correct': int((pred[m] == true).sum()),
                 'avg_ok': avg.argmax() == true, 'vote_ok': list(top) == [true], 'vote_tie': len(top) > 1 and true in top})
R = pd.DataFrame(rows)
avg_correct, vote_correct, vote_ties = int(R.avg_ok.sum()), int(R.vote_ok.sum()), int(R.vote_tie.sum())
print(f"patch accuracy {patch_acc:.4f} | page (averaging) {avg_correct}/40 | page (voting) {vote_correct}/40, ties {vote_ties}")
assert avg_correct == 38, 'does not reproduce the saved 38/40 - check the settings'

# ── example page: correct both ways, about half of its patches right ──
R['frac'] = R.correct / R.n
cand = R[R.avg_ok & R.vote_ok].iloc[(R[R.avg_ok & R.vote_ok].frac - 0.5).abs().argsort()]
ex = cand.iloc[0]
m = gt == ex.page
Pe, pe = P[m], pred[m]
rows_e = np.flatnonzero(te)[m]
true_w = W[ex.true]
print(f"example page {ex.page}: {ex.correct}/{ex.n} patches correct")

# ── slide ──
fig = plt.figure(figsize=(19.2, 10.8))
gs = fig.add_gridspec(3, 4, height_ratios=[1, 1, 0.55], width_ratios=[1.15, 1, 1, 1], hspace=0.55, wspace=0.35)
fig.suptitle('How patch probabilities become a page decision', fontsize=26, weight='bold', y=0.985)
fig.text(0.5, 0.935, 'AlexNet patch features + Logistic Regression (best model in 2_patched) · real test page, never seen in training',
         ha='center', fontsize=14, color='#555')

# 1) the page and its patches
ax = fig.add_subplot(gs[0:2, 0])
writer, stem = ex.page.split('/')
src = next((PROJECT / 'dataset' / 'done' / writer).glob(stem + '.*'))
page = Image.open(src).convert('RGB')
ax.imshow(page)
for k, r in enumerate(rows_e):
    ok = pe[k] == ex.true
    ax.add_patch(Rectangle((idx.Left[r], idx.Top[r]), 224, 224, fill=True,
                           fc=(0.1, .55, .3, .18) if ok else (.8, .2, .2, .18), ec=GREEN if ok else RED, lw=2))
    ax.text(idx.Left[r] + 8, idx.Top[r] + 40, W[pe[k]], color=GREEN if ok else RED, fontsize=11, weight='bold')
ax.set_title(f'① Test page {ex.page}\ncut into {ex.n} patches of 224×224\n(label = each patch\'s top writer)', fontsize=13)
ax.axis('off')

# 2) one patch and its probabilities
k_show = int(np.argmax(np.where(pe == ex.true, Pe.max(1), -1)))      # a correct, fairly confident patch
r = rows_e[k_show]
ax = fig.add_subplot(gs[0, 1])
patch = Image.open(PROJECT / '2_patched' / 'processed_patches' / idx.Writer[r] / f"{idx.Page[r].split('/', 1)[1]}_p{idx.Patch[r]:02d}.png")
ax.imshow(patch); ax.set_xticks([]); ax.set_yticks([])
ax.set_title('② One patch goes through\nAlexNet + the classifier', fontsize=13)
ax = fig.add_subplot(gs[0, 2:])
top = np.argsort(Pe[k_show])[::-1][:6]
vals = list(Pe[k_show][top]) + [1 - Pe[k_show][top].sum()]
labs = [f'Writer {W[t]}' for t in top] + [f'other {len(W) - 6} writers']
cols = [GREEN if t == ex.true else GREY for t in top] + ['#d9d3c4']
ax.barh(labs[::-1], vals[::-1], color=cols[::-1])
for i, v in enumerate(vals[::-1]):
    ax.text(v + 0.005, i, f'{v:.3f}', va='center', fontsize=12)
ax.set_xlim(0, max(vals) * 1.25); ax.set_xlabel('probability (all 40 add up to 1)')
ax.set_title(f'This patch\'s probabilities for the writers → its vote = {W[top[0]]}', fontsize=13)

# 3) majority voting
ax = fig.add_subplot(gs[1, 1:3])
votes = pd.Series(W[pe]).value_counts()
vk = list(votes.index[:6]); vv = list(votes.values[:6])
if len(votes) > 6:
    vk.append(f'others ({len(votes) - 6})'); vv.append(int(votes.values[6:].sum()))
ax.bar(vk, vv, color=[GREEN if k == true_w else GREY for k in vk])
for i, v in enumerate(vv):
    ax.text(i, v + 0.15, str(v), ha='center', fontsize=12, weight='bold')
ax.set_ylabel('patches voting'); ax.set_ylim(0, max(vv) + 2)
ax.set_title(f'③ Method 1 · MAJORITY VOTING (no probabilities)\neach patch = 1 vote → most votes: {W[np.bincount(pe).argmax()]} ✔',
             fontsize=13, color=GREEN)

# 4) probability averaging
ax = fig.add_subplot(gs[1, 3])
avg = Pe.mean(0); ta = np.argsort(avg)[::-1][:5]
ax.barh([f'{W[t]}' for t in ta][::-1], avg[ta][::-1], color=[GREEN if t == ex.true else GREY for t in ta][::-1])
for i, v in enumerate(avg[ta][::-1]):
    ax.text(v + 0.003, i, f'{v:.3f}', va='center', fontsize=11)
ax.set_xlim(0, avg[ta].max() * 1.35); ax.set_xlabel('average over the page\'s patches')
ax.set_title(f'④ Method 2 · AVERAGING\nhighest average: {W[ta[0]]} ✔', fontsize=13, color=GREEN)

# 5) overall numbers
ax = fig.add_subplot(gs[2, :]); ax.axis('off')
cards = [('Single patch', f'{patch_acc:.1%}', f'{int((pred == yt).sum())} of {len(yt)} test patches correct', BLUE),
         ('Page · majority voting', f'{vote_correct / 40:.1%}', f'{vote_correct} of 40 test pages' + (f' (+{vote_ties} ties)' if vote_ties else ''), GREEN),
         ('Page · probability averaging', f'{avg_correct / 40:.1%}', f'{avg_correct} of 40 test pages', GREEN)]
for i, (k, v, d, c) in enumerate(cards):
    x0 = 0.04 + i * 0.32
    ax.add_patch(Rectangle((x0, 0.05), 0.28, 0.9, transform=ax.transAxes, fc='#fffdf8', ec=c, lw=2.5))
    ax.text(x0 + 0.14, 0.80, k, transform=ax.transAxes, ha='center', va='center', fontsize=15, color='#555')
    ax.text(x0 + 0.14, 0.48, v, transform=ax.transAxes, ha='center', va='center', fontsize=30, weight='bold', color=c)
    ax.text(x0 + 0.14, 0.17, d, transform=ax.transAxes, ha='center', va='center', fontsize=13)
fig.text(0.5, 0.012, 'Correct patches agree on the same writer while wrong patches are scattered, so combining ~20 patches '
         'identifies the page far more often than a single patch.', ha='center', fontsize=14, style='italic')

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, dpi=100, facecolor='white')
print(f"Saved {OUT}")
