"""
Writer VERIFICATION model for the demo's "Compare two pages" tab: are two pages written by the same person?

Writer-independent: the verifier learns what makes handwriting differ between people, not who the 40 writers are.
  - 10 writers (random, seed 42) are held out completely: never used for training or tuning. Their 50 pages give
    the honest test numbers (100 same-writer pairs, 1,125 different-writer pairs) and the demo's "unseen" pages.
  - The other 30 writers train the fingerprint:
        AlexNet FC7 (no ReLU) patch features -> StandardScaler -> PCA -> LDA  (LDA keeps the directions that
        separate writers and ignores those that vary within one writer's handwriting)
  - Page fingerprint = mean of the page's unit-length patch fingerprints, scaled to unit length.
  - Two pages: cosine similarity of their fingerprints; >= threshold -> SAME writer.
  - PCA size, LDA shrinkage and the threshold are chosen by 3-fold writer-disjoint CV inside the 30 training writers
    (threshold = the point where FAR = FRR on held-out training writers).

    python demo_app/verify_store.py      # (re)train, evaluate on the 10 unseen writers, save
"""
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
from sklearn.decomposition import PCA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.preprocessing import StandardScaler

RS = 42
APP = Path(__file__).resolve().parent
FEATURES = APP.parent / '2_patched' / 'features'
MODEL_FILE = APP / 'model' / 'verifier.joblib'
N_HOLDOUT, N_INNER = 10, 3
GRID = [(64, None), (128, None), (256, None), (64, 'auto'), (128, 'auto'), (256, 'auto')]


def unit(Z):
    return Z / np.linalg.norm(Z, axis=-1, keepdims=True).clip(1e-12)


def fit(X, y, n_pca, shrink):
    sc = StandardScaler().fit(X)
    pca = PCA(n_components=n_pca, svd_solver='randomized', random_state=RS).fit(sc.transform(X))
    lda = (LinearDiscriminantAnalysis() if shrink is None
           else LinearDiscriminantAnalysis(solver='eigen', shrinkage=shrink)).fit(pca.transform(sc.transform(X)), y)
    return {'scaler': sc, 'pca': pca, 'lda': lda}


def embed(m, X):
    return unit(m['lda'].transform(m['pca'].transform(m['scaler'].transform(X))))


def page_fps(U, groups):
    pages = sorted(set(groups))
    return pages, unit(np.stack([U[groups == p].mean(0) for p in pages]))


def pair_scores(m, X, writers, groups, ws):
    r = np.isin(writers, ws)
    pages, E = page_fps(embed(m, X[r]), groups[r])
    pw = np.array([p.split('/')[0] for p in pages])
    ij = np.array(list(combinations(range(len(pages)), 2)))
    return np.sum(E[ij[:, 0]] * E[ij[:, 1]], 1), pw[ij[:, 0]] == pw[ij[:, 1]]


def eer(s, same):
    fpr, tpr, thr = roc_curve(same, s)
    i = np.nanargmin(np.abs((1 - tpr) - fpr))
    return float((fpr[i] + 1 - tpr[i]) / 2), float(thr[i])


def train_and_save():
    X = np.load(FEATURES / 'alexnet_patch_features.npy')
    writers = np.load(FEATURES / 'alexnet_patch_labels.npy')
    groups = np.load(FEATURES / 'alexnet_patch_groups.npy')
    all_w = np.array(sorted(set(writers)))
    perm = np.random.default_rng(RS).permutation(all_w)
    holdout, train_w = np.sort(perm[:N_HOLDOUT]), np.sort(perm[N_HOLDOUT:])

    inner = np.random.default_rng(RS + 1).permutation(train_w)
    folds = [np.sort(inner[k::N_INNER]) for k in range(N_INNER)]
    best = None
    for n_pca, shrink in GRID:
        parts = []
        for val in folds:
            fw = np.setdiff1d(train_w, val)
            r = np.isin(writers, fw)
            parts.append(pair_scores(fit(X[r], writers[r], n_pca, shrink), X, writers, groups, val))
        s, same = np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
        e, thr = eer(s, same)
        if best is None or e < best[0]:
            best = (e, thr, n_pca, shrink)
    cv_eer, thr, n_pca, shrink = best

    r = np.isin(writers, train_w)
    m = fit(X[r], writers[r], n_pca, shrink)
    s, same = pair_scores(m, X, writers, groups, holdout)
    acc_same = s >= thr
    far, frr = float(acc_same[~same].mean()), float((~acc_same[same]).mean())
    bins = np.linspace(-1, 1, 41)
    metrics = {'auc': float(roc_auc_score(same, s)), 'eer': eer(s, same)[0], 'far': far, 'frr': frr,
               'balanced_accuracy': 1 - (far + frr) / 2, 'genuine_pairs': int(same.sum()),
               'impostor_pairs': int((~same).sum()), 'cv_eer': cv_eer,
               'hist_bins': bins.tolist(), 'hist_genuine': np.histogram(s[same], bins)[0].tolist(),
               'hist_impostor': np.histogram(s[~same], bins)[0].tolist()}
    bundle = {**m, 'threshold': thr, 'n_pca': n_pca, 'shrinkage': shrink or 'none',
              'train_writers': train_w.tolist(), 'holdout_writers': holdout.tolist(),
              'holdout_pages': sorted(set(groups[np.isin(writers, holdout)])), 'metrics': metrics}
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_FILE)
    return bundle


def load_or_train():
    return joblib.load(MODEL_FILE) if MODEL_FILE.exists() else train_and_save()


if __name__ == '__main__':
    b = train_and_save()
    m = b['metrics']
    print(f"Saved {MODEL_FILE}\nPCA {b['n_pca']}, LDA shrinkage {b['shrinkage']}, threshold {b['threshold']:.4f} "
          f"(CV EER {m['cv_eer']:.3f} on training writers)")
    print(f"Unseen writers {b['holdout_writers']}: AUC {m['auc']:.3f} | EER {m['eer']:.3f} | FAR {m['far']:.3f} | "
          f"FRR {m['frr']:.3f} | balanced accuracy {m['balanced_accuracy']:.3f} "
          f"({m['genuine_pairs']} same + {m['impostor_pairs']} different pairs)")
