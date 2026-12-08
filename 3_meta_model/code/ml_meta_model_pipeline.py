"""
Base model + Meta model (faculty's blending scheme) for all 17 classifiers, on AlexNet (or, patched, VGG16) features
of the NORMAL images (1 image per page) or the PATCHES (~20 per page).

  python 3_meta_model/code/ml_meta_model_pipeline.py --data normal
  python 3_meta_model/code/ml_meta_model_pipeline.py --data patched

A "sample" is one page: the normal image of the page, or (patched) all of its patches together,
so a page is never split between two sets.

Splits   : 200 ─┬─ Training 1 = 160 ─┬─ Training 2 = 128  -> BASE model trains here
                │                    └─ Testing 2  = 32   -> META model test (one page of 32 random writers)
                └─ Testing 1  = 40
           Split 1 is the same as in 1_normal (normal) / 2_patched (patched).
Base     : each classifier with default settings, inside StandardScaler + PCA
Meta     : StandardScaler + Logistic Regression on the base model's 40 class probabilities
           (patched: probabilities averaged over the page's patches = page-level meta features)
           META training = Training 2 (128) + Testing 1 (40) = 168   |   META testing = Testing 2 (32)
Variants : FACULTY - Training 2 meta features = base model's predictions on Training 2 itself
                     (the data it was trained on, so they are over-confident)
           FIXED   - Training 2 meta features are out-of-fold: 3-fold CV inside Training 2
                     (grouped by page); Testing 1 / Testing 2 features are identical in both variants
Also     : OLD (single model, Training 1 -> Testing 1) and BASE alone (Training 2 -> Testing 2)
Repeats  : Training 2 / Testing 2 redrawn N_REPEATS times (mean +/- std)
Output   : 3_meta_model/<data>/results/ml_meta_model_<data>_results.xlsx
           3_meta_model/<data>/features/meta_features_<data>.npz  (meta inputs of the main split)
"""
import os
os.environ['PYTHONWARNINGS'] = 'ignore'
import argparse, re, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')

from scipy.special import softmax
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.model_selection import (train_test_split, StratifiedKFold, StratifiedGroupKFold,
                                     cross_validate)
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)
from sklearn.linear_model import LogisticRegression, Perceptron
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (ExtraTreesClassifier, RandomForestClassifier, AdaBoostClassifier,
                              HistGradientBoostingClassifier, VotingClassifier, StackingClassifier)
from sklearn.svm import SVC
from sklearn.naive_bayes import GaussianNB
from sklearn.neural_network import MLPClassifier
from xgboost import XGBClassifier
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier

ap = argparse.ArgumentParser()
ap.add_argument('--data', choices=['normal', 'patched'], required=True)
ap.add_argument('--repeats', type=int, default=None, help='Training 2 / Testing 2 draws (default 5 normal, 3 patched)')
ap.add_argument('--cnn', choices=['alexnet', 'vgg16', 'mobilenet', 'resnet50', 'efficientnet'],
                default='alexnet',
                help='CNN features (vgg16 exists for --data patched only)')
args = ap.parse_args()
DATA = args.data
CNN = args.cnn
CNN_NAME = {'alexnet': 'AlexNet', 'vgg16': 'VGG16', 'mobilenet': 'MobileNetV2',
            'resnet50': 'ResNet50', 'efficientnet': 'EfficientNet-B0'}[CNN]
CNN_LAYER = {'alexnet': 'FC7, no ReLU', 'vgg16': 'FC7, no ReLU', 'mobilenet': 'global avg-pool, 1280-D',
             'resnet50': 'global avg-pool, 2048-D', 'efficientnet': 'global avg-pool, 1280-D'}[CNN]
if CNN != 'alexnet' and DATA == 'normal':
    ap.error(f'{CNN_NAME} features exist only for the patched data (--data patched)')
RUN = DATA if CNN == 'alexnet' else f'{DATA}_{CNN}'      # output folder / file tag

RS = 42
N_REPEATS = args.repeats or (5 if DATA == 'normal' else 3)
TEST2_SIZE = 32                 # 20% of Training 1
OOF_FOLDS = 3                   # writers keep 3-4 samples in Training 2
MAX_GAP, MODERATE_GAP, UNDERFIT_TRAIN = 0.20, 0.10, 0.50
VARIANTS = ['FACULTY', 'FIXED']

PROJECT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT / '3_meta_model' / RUN
(OUT_DIR / 'results').mkdir(parents=True, exist_ok=True)
(OUT_DIR / 'features').mkdir(parents=True, exist_ok=True)
OUT_XLSX = OUT_DIR / 'results' / f'ml_meta_model_{RUN}_results.xlsx'
OUT_NPZ = OUT_DIR / 'features' / f'meta_features_{RUN}.npz'

# ── Load AlexNet features: rows = images (normal) or patches (patched) ──
if DATA == 'normal':
    F = PROJECT / '1_normal' / 'features'
    _df = pd.read_csv(F / 'alexnet_features_no_relu.csv')          # Image_Name, Label, Feature_1 ... _4096
    X, y_raw = _df.filter(like='Feature_').to_numpy(np.float32), _df['Label'].to_numpy()
    page_of_row = np.arange(len(y_raw))                  # every image is its own page
    feature_file = '1_normal/features/alexnet_features_no_relu.csv'
else:
    F = PROJECT / '2_patched' / 'features'
    _df = pd.read_csv(F / f'{CNN}_patch_features.csv')             # Image_Name, Label, Page, Feature_1 ... _4096
    X = _df.filter(like='Feature_').to_numpy(np.float32)
    y_raw, groups = _df['Label'].to_numpy(), _df['Page'].to_numpy()
    page_names = np.array(sorted(set(groups)))
    page_of_row = np.searchsorted(page_names, groups)
    feature_file = f'2_patched/features/{CNN}_patch_features.csv'
le = LabelEncoder(); y_row = le.fit_transform(y_raw)
n_classes = len(le.classes_)
n_pages = page_of_row.max() + 1
y_page = np.zeros(n_pages, int); y_page[page_of_row] = y_row
page_label = (np.array([f"{le.classes_[y_page[p]]}/{p}" for p in range(n_pages)]) if DATA == 'normal'
              else page_names)
pages = np.arange(n_pages)

# ── Split 1: Training 1 (160 pages) / Testing 1 (40 pages), same as the main pipelines ──
if DATA == 'normal':
    tr1, te1 = train_test_split(pages, test_size=0.20, random_state=RS, stratify=y_page)
else:
    rng = np.random.default_rng(RS)
    te1 = []
    for w in le.classes_:
        ps = sorted(set(groups[y_raw == w]))
        te1.append(np.searchsorted(page_names, ps[rng.integers(len(ps))]))
    te1 = np.array(sorted(te1)); tr1 = np.setdiff1d(pages, te1)


def split2(seed):
    """Training 1 -> Training 2 (128) + Testing 2 (32): one page from each of 32 random writers."""
    r = np.random.default_rng(seed)
    writers = r.choice(n_classes, size=TEST2_SIZE, replace=False)
    te2 = np.array([r.choice(tr1[y_page[tr1] == w]) for w in sorted(writers)])
    return np.setdiff1d(tr1, te2), te2


def rows_of(pg):
    return np.flatnonzero(np.isin(page_of_row, pg))


class XGBAnyLabels(XGBClassifier):
    """XGBoost needs labels 0..k-1; re-encode the labels seen in fit and map predictions back."""
    def fit(self, X, y, **kw):
        self.labels_, y = np.unique(y, return_inverse=True)
        return super().fit(X, y, **kw)

    def predict(self, X, **kw):
        return self.labels_[super().predict(X, **kw)]


def make_pipe(clf):
    pca = (PCA(n_components=0.95, random_state=RS) if DATA == 'normal'
           else PCA(n_components=128, svd_solver='randomized', random_state=RS))
    return Pipeline([('scaler', StandardScaler()), ('pca', pca), ('clf', clf)])


def base_learners(svm_proba=True):
    return [('lr',  LogisticRegression(max_iter=3000, random_state=RS)),
            ('lda', LinearDiscriminantAnalysis(solver='lsqr', shrinkage='auto')),
            ('svm', SVC(kernel='linear', probability=svm_proba, random_state=RS)),
            ('et',  ExtraTreesClassifier(n_estimators=200, random_state=RS, n_jobs=2))]


# Base models: defaults (same set for normal and patched). Gradient Boosting = sklearn's fast
# HistGradientBoosting; CatBoost capped (its 1000-tree default takes minutes); boosters on GPU.
classifiers = {
    'Logistic Regression':  (LogisticRegression(max_iter=3000, random_state=RS), 'Linear'),
    'Perceptron':           (Perceptron(max_iter=1000, random_state=RS), 'Linear'),
    'LDA':                  (LinearDiscriminantAnalysis(), 'Linear (Generative)'),
    'KNN':                  (KNeighborsClassifier(), 'Distance-Based'),
    'Decision Tree':        (DecisionTreeClassifier(random_state=RS), 'Tree-Based'),
    'Extra Trees':          (ExtraTreesClassifier(random_state=RS, n_jobs=4), 'Tree-Based (Ensemble)'),
    'Random Forest':        (RandomForestClassifier(random_state=RS, n_jobs=4), 'Ensemble (Bagging)'),
    'XGBoost':              (XGBAnyLabels(objective='multi:softprob', tree_method='hist', device='cuda',
                                          random_state=RS, verbosity=0), 'Ensemble (Gradient Boosting, GPU)'),
    'CatBoost':             (CatBoostClassifier(loss_function='MultiClass', iterations=200, depth=4, task_type='GPU',
                                                devices='0', random_seed=RS, verbose=0, allow_writing_files=False),
                             'Ensemble (Gradient Boosting, GPU)'),
    'AdaBoost':             (AdaBoostClassifier(estimator=DecisionTreeClassifier(max_depth=1), random_state=RS),
                             'Ensemble (Boosting)'),
    'Gradient Boosting':    (HistGradientBoostingClassifier(early_stopping=False, random_state=RS),
                             'Ensemble (Gradient Boosting, Hist)'),
    'LightGBM':             (LGBMClassifier(min_child_samples=2 if DATA == 'normal' else 20, n_jobs=6,
                                            random_state=RS, verbose=-1), 'Ensemble (Gradient Boosting)'),
    'Voting':               (VotingClassifier(estimators=base_learners(), voting='soft'),
                             'Ensemble (Voting: LR+LDA+SVM+ET)'),
    'Stacking':             (StackingClassifier(estimators=base_learners(svm_proba=False),
                                                final_estimator=LogisticRegression(max_iter=3000, random_state=RS),
                                                cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=RS)),
                             'Ensemble (Stacking: LR+LDA+SVM+ET -> LR)'),
    'SVM':                  (SVC(probability=True, random_state=RS), 'Kernel-Based'),
    'Naive Bayes':          (GaussianNB(), 'Probabilistic'),
    'Neural Network (MLP)': (MLPClassifier(max_iter=300 if DATA == 'patched' else 2000, random_state=RS),
                             'Neural Network'),
}


def meta_model():
    """Meta model: StandardScaler + Logistic Regression. The scaler matters: class probabilities are tiny
    numbers (~0.025 for 40 writers) and a plain L2-regularised LR underfits them."""
    return Pipeline([('scaler', StandardScaler()), ('lr', LogisticRegression(max_iter=5000, random_state=RS))])


def class_scores(model, X_):
    """(n, 40) class scores: probabilities, or softmax of decision_function, aligned to all writers."""
    try:
        s = model.predict_proba(X_)
    except Exception:
        s = softmax(model.decision_function(X_), axis=1)
    last = model[-1] if isinstance(model, Pipeline) else model
    cls = last.labels_ if hasattr(last, 'labels_') else model.classes_
    full = np.zeros((len(X_), n_classes)); full[:, np.asarray(cls, dtype=int)] = s
    return full


def page_scores(S_rows, rows):
    """Average the row scores of each page (identity for normal images). Returns (pages, scores)."""
    pg = page_of_row[rows]
    uniq, inv = np.unique(pg, return_inverse=True)
    out = np.zeros((len(uniq), n_classes)); np.add.at(out, inv, S_rows)
    return uniq, out / np.bincount(inv)[:, None]


def fit_scores(base, train_pages, pred_pages):
    m = clone(base).fit(X[rows_of(train_pages)], y_row[rows_of(train_pages)])
    out = {}
    for key, pg in pred_pages.items():
        r = rows_of(pg); S = class_scores(m, X[r])
        out[key] = (page_scores(S, r), (r, S))
    return out


def oof_page_scores(base, train_pages):
    """Out-of-fold page scores for Training 2: 3-fold, stratified by writer, grouped by page."""
    S_out = np.zeros((len(train_pages), n_classes))
    cv = StratifiedGroupKFold(n_splits=OOF_FOLDS, shuffle=True, random_state=RS)
    for a, b in cv.split(train_pages, y_page[train_pages], groups=train_pages):
        res = fit_scores(base, train_pages[a], {'held': train_pages[b]})
        (pg, S), _ = res['held']
        S_out[np.searchsorted(train_pages, pg)] = S
    return train_pages, S_out


def macro_auc(y_true, scores):
    return float(np.mean([roc_auc_score((y_true == c).astype(int), scores[:, c]) for c in np.unique(y_true)]))


def risk(gap):
    return 'HIGH' if gap > MAX_GAP else ('MODERATE' if gap > MODERATE_GAP else 'LOW')


def fit_status(train_acc, gap):
    if gap > MAX_GAP: return 'OVERFITTING'
    if train_acc < UNDERFIT_TRAIN: return 'UNDERFITTING'
    return 'GOOD FIT' if gap <= MODERATE_GAP else 'GOOD FIT (moderate gap)'


def run_scheme(base, tr2, te2, detail=False):
    res = fit_scores(base, tr2, {'tr2': tr2, 'te1': te1, 'te2': te2})
    (p_tr2, S_tr2_in), (rows_tr2, _) = res['tr2']
    (p_te1, S_te1), _ = res['te1']
    (p_te2, S_te2), (rows_te2, Srow_te2) = res['te2']
    r = {'base_train': accuracy_score(y_page[p_tr2], S_tr2_in.argmax(1)),
         'base_test2': accuracy_score(y_page[p_te2], S_te2.argmax(1))}
    if DATA == 'patched':
        r['base_test2_patch'] = accuracy_score(y_row[rows_te2], Srow_te2.argmax(1))
    S_tr2_variant = {'FACULTY': S_tr2_in, 'FIXED': oof_page_scores(base, tr2)[1]}
    store = {}
    for v in VARIANTS:
        M_X = np.vstack([S_tr2_variant[v], S_te1]); M_y = np.concatenate([y_page[p_tr2], y_page[p_te1]])
        meta = meta_model().fit(M_X, M_y)
        P = class_scores(meta, S_te2); pred = P.argmax(1); yt = y_page[p_te2]
        r[f'{v}_train'] = accuracy_score(M_y, meta.predict(M_X))
        r[f'{v}_test2'] = accuracy_score(yt, pred)
        if detail:
            cv = cross_validate(meta_model(), M_X, M_y, scoring='accuracy',
                                return_train_score=True, cv=StratifiedKFold(n_splits=4, shuffle=True, random_state=RS))
            r.update({f'{v}_cv_train': cv['train_score'].mean(), f'{v}_cv_val': cv['test_score'].mean(),
                      f'{v}_cv_val_std': cv['test_score'].std(),
                      f'{v}_prec': precision_score(yt, pred, average='macro', zero_division=0),
                      f'{v}_rec': recall_score(yt, pred, average='macro', zero_division=0),
                      f'{v}_f1': f1_score(yt, pred, average='macro', zero_division=0),
                      f'{v}_auc': macro_auc(yt, P),
                      f'{v}_cm': confusion_matrix(yt, pred, labels=np.arange(n_classes))})
            store[v] = {'meta_train_X': M_X, 'meta_train_y': M_y, 'meta_test_X': S_te2, 'meta_test_y': yt}
    if detail:
        r['base_auc'] = macro_auc(y_page[p_te2], S_te2)
        r['store'] = store
    return r


print(f"Data: {DATA} | {X.shape[0]} rows x {X.shape[1]} {CNN_NAME} features | {n_pages} pages | {n_classes} writers")
_tr2, _te2 = split2(RS)
print(f"Training 1: {len(tr1)} pages -> Training 2: {len(_tr2)} + Testing 2: {len(_te2)} | Testing 1: {len(te1)}"
      + (f"  (patches: {len(rows_of(_tr2))} / {len(rows_of(_te2))} / {len(rows_of(te1))})" if DATA == 'patched' else ''))
print(f"Meta training: {len(_tr2)} + {len(te1)} = {len(_tr2) + len(te1)} | Meta testing: {len(_te2)} | "
      f"repeats: {N_REPEATS}\n", flush=True)

rows, cms, npz = [], {}, {'pages_training1': tr1, 'pages_testing1': te1, 'pages_training2': _tr2,
                         'pages_testing2': _te2, 'page_names': page_label, 'writers': le.classes_}
t_all = time.time()
for name, (clf, category) in classifiers.items():
    t0 = time.time()
    try:
        base = make_pipe(clf)
        old = fit_scores(base, tr1, {'tr1': tr1, 'te1': te1})
        (pt, St), _ = old['tr1']; (pe, Se), (re1, Sre1) = old['te1']
        old_tr, old_te = accuracy_score(y_page[pt], St.argmax(1)), accuracy_score(y_page[pe], Se.argmax(1))
        main = run_scheme(base, *split2(RS), detail=True)
        reps = pd.DataFrame([{k: v for k, v in main.items() if not isinstance(v, (dict, np.ndarray))}] +
                            [run_scheme(base, *split2(RS + k)) for k in range(1, N_REPEATS)])
    except Exception as e:
        print(f"{name:21s} [FAILED] {type(e).__name__}: {e}", flush=True)
        continue
    key = re.sub(r'\W+', '_', name).strip('_')
    for v in VARIANTS:
        cms[(name, v)] = main[f'{v}_cm']
        for k_, arr in main['store'][v].items():
            npz[f'{key}__{v}__{k_}'] = arr
    row = {'Classifier Name': name, 'Category': category,
           'OLD Train Acc (Training 1, 160)': round(old_tr, 4), 'OLD Test Acc (Testing 1, 40)': round(old_te, 4),
           'OLD Gap': round(old_tr - old_te, 4), 'OLD Overfitting Risk': risk(old_tr - old_te),
           'BASE Train Acc (Training 2, 128)': round(main['base_train'], 4),
           'BASE Test Acc (Testing 2, 32)': round(main['base_test2'], 4),
           'BASE ROC-AUC (Testing 2)': round(main['base_auc'], 4)}
    if DATA == 'patched':
        row['OLD Test Acc per patch (Testing 1)'] = round(accuracy_score(y_row[re1], Sre1.argmax(1)), 4)
        row['BASE Test Acc per patch (Testing 2)'] = round(main['base_test2_patch'], 4)
    msg = []
    for v in VARIANTS:
        gap, cv_gap = main[f'{v}_train'] - main[f'{v}_test2'], main[f'{v}_cv_train'] - main[f'{v}_cv_val']
        worst = max(gap, cv_gap); st = fit_status(main[f'{v}_train'], worst)
        row.update({f'{v} META Train Acc (168)': round(main[f'{v}_train'], 4),
                    f'{v} META Inner CV Train Acc': round(main[f'{v}_cv_train'], 4),
                    f'{v} META Inner CV Val Acc': round(main[f'{v}_cv_val'], 4),
                    f'{v} META Test Acc (Testing 2, 32)': round(main[f'{v}_test2'], 4),
                    f'{v} META Precision (Macro)': round(main[f'{v}_prec'], 4),
                    f'{v} META Recall (Macro)': round(main[f'{v}_rec'], 4),
                    f'{v} META F1-Score (Macro)': round(main[f'{v}_f1'], 4),
                    f'{v} META ROC-AUC (Macro OvR)': round(main[f'{v}_auc'], 4),
                    f'{v} META Confusion Matrix (Correct/Total)': f"{np.trace(main[f'{v}_cm'])}/{main[f'{v}_cm'].sum()}",
                    f'{v} META Train-Test Gap': round(gap, 4), f'{v} META Inner CV Gap': round(cv_gap, 4),
                    f'{v} META Overfitting Risk': risk(worst), f'{v} META Fit Status': st,
                    f'{v} META Test2 Acc ({N_REPEATS} splits)':
                        f"{reps[f'{v}_test2'].mean():.4f} +/- {reps[f'{v}_test2'].std():.4f}",
                    f'{v} META Test2 Mean': round(reps[f'{v}_test2'].mean(), 4)})
        msg.append(f"{v} train {main[f'{v}_train']:.3f} test2 {main[f'{v}_test2']:.3f} ({st})")
    row.update({f'BASE Test2 Acc ({N_REPEATS} splits)': f"{reps['base_test2'].mean():.4f} +/- {reps['base_test2'].std():.4f}",
                'BASE Test2 Mean': round(reps['base_test2'].mean(), 4),
                'FIXED minus FACULTY (Test2 Mean)': round(reps['FIXED_test2'].mean() - reps['FACULTY_test2'].mean(), 4),
                'FIXED minus BASE (Test2 Mean)': round(reps['FIXED_test2'].mean() - reps['base_test2'].mean(), 4),
                'Time (sec)': round(time.time() - t0, 1)})
    rows.append(row)
    print(f"{name:21s} OLD test {old_te:.3f} | BASE test2 {main['base_test2']:.3f} | " + " | ".join(msg) +
          f" | {N_REPEATS}x test2: base {reps['base_test2'].mean():.3f} faculty {reps['FACULTY_test2'].mean():.3f} "
          f"fixed {reps['FIXED_test2'].mean():.3f} ({time.time() - t0:.0f}s)", flush=True)

df = pd.DataFrame(rows).sort_values(['FIXED META Test2 Mean', 'FIXED META Test Acc (Testing 2, 32)'], ascending=False)
df.insert(0, 'Rank', range(1, len(df) + 1))
summary_cols = (['Rank', 'Classifier Name', 'OLD Train Acc (Training 1, 160)', 'OLD Test Acc (Testing 1, 40)', 'OLD Gap',
                 'BASE Test Acc (Testing 2, 32)']
                + [f'{v} META {c}' for v in VARIANTS for c in ('Train Acc (168)', 'Inner CV Train Acc',
                                                                'Inner CV Val Acc', 'Test Acc (Testing 2, 32)',
                                                                'Train-Test Gap', 'Fit Status')]
                + [f'BASE Test2 Acc ({N_REPEATS} splits)'] + [f'{v} META Test2 Acc ({N_REPEATS} splits)' for v in VARIANTS]
                + ['FIXED minus FACULTY (Test2 Mean)'])

tr2, te2 = split2(RS)
set_of = np.select([np.isin(pages, tr2), np.isin(pages, te2), np.isin(pages, te1)],
                   ['Training 2 (base train, meta train)', 'Testing 2 (meta test)', 'Testing 1 (meta train)'], '')
split_df = pd.DataFrame({'Page': page_label, 'Writer': le.classes_[y_page], 'Set': set_of,
                         'Rows (images/patches)': np.bincount(page_of_row, minlength=n_pages)})

with pd.ExcelWriter(OUT_XLSX, engine='openpyxl') as w:
    df[summary_cols].to_excel(w, sheet_name='Summary', index=False)
    df.to_excel(w, sheet_name='All Metrics', index=False)
    split_df.to_excel(w, sheet_name='Data Split', index=False)
    split_df.groupby('Set').agg(Pages=('Page', 'size'), Rows=('Rows (images/patches)', 'sum')).reset_index() \
        .to_excel(w, sheet_name='Split Sizes', index=False)
    for name in df['Classifier Name'].head(8):
        for v in VARIANTS:
            pd.DataFrame(cms[(name, v)], index=[f"T:{c}" for c in le.classes_], columns=[f"P:{c}" for c in le.classes_]) \
              .to_excel(w, sheet_name=f"CM {v[:3]} - {name}"[:31])
    pd.DataFrame({
        'Property': [f'Features ({CNN_NAME} {CNN_LAYER})', 'Rows', 'Pages', 'Writers', 'Split 1', 'Split 2',
                     'Base model trains on', 'Meta model trains on', 'Meta model tested on', 'Meta model',
                     'Meta features', 'FACULTY variant', 'FIXED variant', 'Base settings', 'Meta inner CV',
                     'Repeats', 'HIGH Overfitting', 'Underfitting', 'Random State'],
        'Value': [feature_file, X.shape[0], n_pages, n_classes,
                  '200 pages -> Training 1 (160) + Testing 1 (40)' +
                  (' (stratified, as 1_normal)' if DATA == 'normal' else ' (1 random test page per writer, as 2_patched)'),
                  'Training 1 (160) -> Training 2 (128) + Testing 2 (32: one page from each of 32 random writers)',
                  'Training 2 (128 pages' + (')' if DATA == 'normal' else f', {len(rows_of(tr2))} patches)'),
                  'base predictions for Training 2 (128) + Testing 1 (40) = 168 pages',
                  'base predictions for Testing 2 (32 pages)', 'StandardScaler + Logistic Regression',
                  "base model's 40 class probabilities" + ('' if DATA == 'normal' else ', averaged over the page\'s patches'),
                  'Training 2 features = base model predicting its own training data (as specified by faculty)',
                  f'Training 2 features = out-of-fold predictions ({OOF_FOLDS}-fold CV inside Training 2, grouped by page)',
                  'classifier defaults inside StandardScaler + ' + ('PCA(95%)' if DATA == 'normal' else 'PCA(128, randomized)'),
                  'Stratified 4-fold on the 168 meta samples',
                  f'{N_REPEATS} different Training 2 / Testing 2 draws (mean +/- std)',
                  f'Meta train-test gap or inner CV gap > {MAX_GAP}', f'Meta training accuracy < {UNDERFIT_TRAIN}', RS]
    }).to_excel(w, sheet_name='Dataset Info', index=False)
    pd.DataFrame({'Encoded': range(n_classes), 'Original': le.classes_}).to_excel(w, sheet_name='Class Labels', index=False)
    for sn in w.sheets:
        ws = w.sheets[sn]
        for c in ws.columns:
            ws.column_dimensions[c[0].column_letter].width = min(max(len(str(x.value or '')) for x in c) + 3, 45)
np.savez_compressed(OUT_NPZ, **npz)
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_meta_csv import export; export(RUN)   # same meta inputs as CSV

print("\n========== Ranking (by FIXED meta test accuracy, mean over splits) ==========")
print(df[['Rank', 'Classifier Name', 'OLD Test Acc (Testing 1, 40)', 'BASE Test Acc (Testing 2, 32)',
          'FACULTY META Train Acc (168)', 'FACULTY META Test Acc (Testing 2, 32)',
          'FIXED META Train Acc (168)', 'FIXED META Test Acc (Testing 2, 32)',
          f'FACULTY META Test2 Acc ({N_REPEATS} splits)', f'FIXED META Test2 Acc ({N_REPEATS} splits)']].to_string(index=False))
print(f"\n[DONE] {time.time() - t_all:.0f}s. Saved: {OUT_XLSX}\n       and {OUT_NPZ}")
