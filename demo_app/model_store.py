"""
The demo's writer-identification model = the best model in 2_patched
(2_patched/results/ml_classifiers_patch_results_alexnet.xlsx: Logistic Regression, Grid Search):

    AlexNet FC7 (no ReLU) patch features -> StandardScaler -> PCA(64, randomized) -> LogisticRegression(C=0.001)

trained on the 160 TRAINING pages with exactly the same split as 2_patched/code/ml_classifiers_patch_pipeline.py
(one random test page per writer, seed 42). The 40 test pages stay unseen, so they can be uploaded in the demo
as an honest live test. On first use the model is trained from 2_patched/features and saved; afterwards it is loaded.

    python demo_app/model_store.py      # (re)train, check and save the model
"""
from pathlib import Path

import joblib
import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler

RS = 42
APP = Path(__file__).resolve().parent
PROJECT = APP.parent
FEATURES = PROJECT / '2_patched' / 'features'
MODEL_FILE = APP / 'model' / 'writer_model.joblib'
SETTINGS = 'AlexNet FC7 (no ReLU) -> StandardScaler -> PCA 64 -> Logistic Regression (C = 0.001)'


def split_pages():
    """Writer labels, page ids and the 2_patched train/test page split (one random test page per writer)."""
    y_raw = np.load(FEATURES / 'alexnet_patch_labels.npy')
    groups = np.load(FEATURES / 'alexnet_patch_groups.npy')
    le = LabelEncoder().fit(y_raw)
    rng = np.random.default_rng(RS)
    test_pages = []
    for w in le.classes_:
        pages = sorted(set(groups[y_raw == w]))
        test_pages.append(pages[rng.integers(len(pages))])
    return y_raw, groups, le, sorted(test_pages)


def page_accuracy(P, y, groups):
    """Page accuracy by probability averaging, and by majority voting (ties count as not identified)."""
    avg_ok, vote_ok = 0, 0
    pages = sorted(set(groups))
    for p in pages:
        m = groups == p
        true = y[m][0]
        avg_ok += int(P[m].mean(0).argmax() == true)
        votes = np.bincount(P[m].argmax(1), minlength=P.shape[1])
        vote_ok += int(list(np.flatnonzero(votes == votes.max())) == [true])
    return avg_ok, vote_ok, len(pages)


def train_and_save():
    X = np.load(FEATURES / 'alexnet_patch_features.npy')
    y_raw, groups, le, test_pages = split_pages()
    y = le.transform(y_raw)
    te = np.isin(groups, test_pages)
    pipe = Pipeline([('scaler', StandardScaler()),
                     ('pca', PCA(n_components=64, svd_solver='randomized', random_state=RS)),
                     ('clf', LogisticRegression(C=0.001, max_iter=3000, random_state=RS))]).fit(X[~te], y[~te])
    P = pipe.predict_proba(X[te])
    avg_ok, vote_ok, n_pages = page_accuracy(P, y[te], groups[te])
    metrics = {'test_patch_accuracy': float((P.argmax(1) == y[te]).mean()),
               'test_patches': int(te.sum()), 'train_patches': int((~te).sum()),
               'test_page_accuracy_averaging': avg_ok / n_pages, 'test_pages_correct_averaging': avg_ok,
               'test_page_accuracy_voting': vote_ok / n_pages, 'test_pages_correct_voting': vote_ok,
               'test_pages': n_pages, 'train_pages': len(set(groups[~te]))}
    bundle = {'pipeline': pipe, 'writers': list(le.classes_), 'test_pages': test_pages,
              'train_pages': sorted(set(groups[~te])), 'metrics': metrics, 'settings': SETTINGS}
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_FILE)
    return bundle


def load_or_train():
    if MODEL_FILE.exists():
        return joblib.load(MODEL_FILE)
    return train_and_save()


if __name__ == '__main__':
    b = train_and_save()
    m = b['metrics']
    print(f"Saved {MODEL_FILE}\n{b['settings']}\ntrained on {m['train_pages']} pages / {m['train_patches']} patches")
    print(f"test: patches {m['test_patch_accuracy']:.1%} | pages (averaging) {m['test_pages_correct_averaging']}/{m['test_pages']}"
          f" | pages (voting) {m['test_pages_correct_voting']}/{m['test_pages']}")
