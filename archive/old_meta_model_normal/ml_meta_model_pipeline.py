"""
Base model + Meta model (faculty's blending scheme) for all 17 classifiers
(separate from the other pipelines; existing files are only read)

Data     : features/alexnet_features_no_relu.npy (200 samples x 4096, 40 writers x 5)

Splits   : 200 ──┬── Training 1 = 160 ──┬── Training 2 = 128   -> BASE model trains here
                 │                      └── Testing 2  = 32    -> final TEST (seen by nobody)
                 └── Testing 1  = 40

           META model training = base-model predictions on Training 2 (128) + Testing 1 (40) = 168
           META model testing  = base-model predictions on Testing 2 (32)

           Testing 2 holds one sample from each of 32 randomly chosen writers: a stratified
           32-sample split is impossible with 40 writers. Training 2 keeps >= 3 per writer.

Base     : each classifier with its default settings (same as the 'Default' rows of
           features/ml_classifiers_results.xlsx), inside StandardScaler + PCA(95%)
Meta     : Logistic Regression on the base model's 40 class probabilities
Compared : OLD way      base trained on Training 1 (160), tested on Testing 1 (40)
           BASE alone   base trained on Training 2 (128), tested on Testing 2 (32)
           BASE + META  meta trained on 168, tested on Testing 2 (32)
Repeats  : the Training 2 / Testing 2 split is redrawn N_REPEATS times (mean +/- std)
Output   : this folder: ml_meta_model_results.xlsx

Usage (from the project folder):
  python ml_classifiers_meta_model/ml_meta_model_pipeline.py
"""
import os
os.environ['PYTHONWARNINGS'] = 'ignore'
import numpy as np, pandas as pd, time, warnings
from pathlib import Path
warnings.filterwarnings('ignore')

from scipy.special import softmax
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)
from sklearn.linear_model import LogisticRegression, Perceptron
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (ExtraTreesClassifier, RandomForestClassifier, AdaBoostClassifier,
                              GradientBoostingClassifier, VotingClassifier, StackingClassifier)
from sklearn.svm import SVC
from sklearn.naive_bayes import GaussianNB
from sklearn.neural_network import MLPClassifier
from xgboost import XGBClassifier
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier

RS = 42
N_REPEATS = 5
TEST2_SIZE = 32                 # 20% of Training 1
MAX_GAP        = 0.20           # gap above this = HIGH overfitting
MODERATE_GAP   = 0.10           # gap above this = MODERATE overfitting
UNDERFIT_TRAIN = 0.50           # training accuracy below this = underfitting

OUT_DIR = Path(__file__).resolve().parent
FEATURES_DIR = OUT_DIR.parent / 'features'
OUT = OUT_DIR / 'ml_meta_model_results.xlsx'

# ── Load ──
X = np.load(FEATURES_DIR / 'alexnet_features_no_relu.npy')
y_raw = np.load(FEATURES_DIR / 'alexnet_labels_no_relu.npy')
le = LabelEncoder(); y = le.fit_transform(y_raw)
n_classes = len(le.classes_)
idx = np.arange(len(y))

# ── Split 1: Training 1 (160) / Testing 1 (40), stratified (same split as the earlier pipeline) ──
tr1, te1 = train_test_split(idx, test_size=0.20, random_state=RS, stratify=y)


def split2(seed):
    """Training 1 -> Training 2 (128) + Testing 2 (32): one sample from each of 32 random writers."""
    r = np.random.default_rng(seed)
    writers = r.choice(n_classes, size=TEST2_SIZE, replace=False)
    te2 = np.array([r.choice(tr1[y[tr1] == w]) for w in sorted(writers)])
    return np.setdiff1d(tr1, te2), te2


print(f"Data: {X.shape[0]} samples, {X.shape[1]} features, {n_classes} writers")
_tr2, _te2 = split2(RS)
print(f"Training 1: {len(tr1)} -> Training 2: {len(_tr2)} + Testing 2: {len(_te2)} | Testing 1: {len(te1)}")
print(f"Meta training: {len(_tr2)} + {len(te1)} = {len(_tr2) + len(te1)} | Meta testing: {len(_te2)}\n")


def make_pipe(clf):
    return Pipeline([('scaler', StandardScaler()),
                     ('pca', PCA(n_components=0.95, random_state=RS)),
                     ('clf', clf)])


def base_learners():
    return [('lr',  LogisticRegression(max_iter=5000, random_state=RS)),
            ('lda', LinearDiscriminantAnalysis(solver='lsqr', shrinkage='auto')),
            ('svm', SVC(kernel='linear', probability=True, random_state=RS)),
            ('et',  ExtraTreesClassifier(n_estimators=300, random_state=RS, n_jobs=1))]


# Base models: default settings (CatBoost capped as in the main pipeline: its defaults take minutes)
classifiers = {
    'Logistic Regression':  (LogisticRegression(max_iter=5000, random_state=RS), 'Linear'),
    'Perceptron':           (Perceptron(max_iter=2000, random_state=RS), 'Linear'),
    'LDA':                  (LinearDiscriminantAnalysis(), 'Linear (Generative)'),
    'KNN':                  (KNeighborsClassifier(), 'Distance-Based'),
    'Decision Tree':        (DecisionTreeClassifier(random_state=RS), 'Tree-Based'),
    'Extra Trees':          (ExtraTreesClassifier(random_state=RS, n_jobs=2), 'Tree-Based (Ensemble)'),
    'Random Forest':        (RandomForestClassifier(random_state=RS, n_jobs=2), 'Ensemble (Bagging)'),
    'XGBoost':              (XGBClassifier(objective='multi:softprob', tree_method='hist', n_jobs=4,
                                           random_state=RS, verbosity=0), 'Ensemble (Gradient Boosting)'),
    'CatBoost':             (CatBoostClassifier(loss_function='MultiClass', iterations=200, depth=4,
                                                random_seed=RS, thread_count=6, verbose=0,
                                                allow_writing_files=False), 'Ensemble (Gradient Boosting)'),
    'AdaBoost':             (AdaBoostClassifier(estimator=DecisionTreeClassifier(max_depth=1), random_state=RS),
                             'Ensemble (Boosting)'),
    'Gradient Boosting':    (GradientBoostingClassifier(random_state=RS), 'Ensemble (Gradient Boosting)'),
    'LightGBM':             (LGBMClassifier(min_child_samples=2, n_jobs=4, random_state=RS, verbose=-1),
                             'Ensemble (Gradient Boosting)'),
    'Voting':               (VotingClassifier(estimators=base_learners(), voting='soft'),
                             'Ensemble (Voting: LR+LDA+SVM+ET)'),
    'Stacking':             (StackingClassifier(estimators=base_learners(),
                                                final_estimator=LogisticRegression(max_iter=5000, random_state=RS),
                                                cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=RS)),
                             'Ensemble (Stacking: LR+LDA+SVM+ET -> LR)'),
    'SVM':                  (SVC(probability=True, random_state=RS), 'Kernel-Based'),
    'Naive Bayes':          (GaussianNB(), 'Probabilistic'),
    'Neural Network (MLP)': (MLPClassifier(max_iter=2000, random_state=RS), 'Neural Network'),
}


def meta_model():
    return LogisticRegression(max_iter=5000, random_state=RS)


def class_scores(model, X_):
    """(n, 40) class probabilities (softmax of decision_function if no predict_proba)."""
    try:
        s = model.predict_proba(X_)
    except Exception:
        s = softmax(model.decision_function(X_), axis=1)
    full = np.zeros((len(X_), n_classes))
    full[:, np.asarray(model.classes_, dtype=int)] = s
    return full


def macro_auc(y_true, scores):
    """One-vs-rest ROC-AUC averaged over the writers present in y_true."""
    return float(np.mean([roc_auc_score((y_true == c).astype(int), scores[:, c]) for c in np.unique(y_true)]))


def run_scheme(base, tr2, te2, detail=False):
    b = clone(base).fit(X[tr2], y[tr2])
    S_tr2, S_te1, S_te2 = class_scores(b, X[tr2]), class_scores(b, X[te1]), class_scores(b, X[te2])
    M_X, M_y = np.vstack([S_tr2, S_te1]), np.concatenate([y[tr2], y[te1]])
    meta = meta_model().fit(M_X, M_y)
    P_te2 = class_scores(meta, S_te2)
    r = {'base_train': accuracy_score(y[tr2], S_tr2.argmax(1)),
         'base_test2': accuracy_score(y[te2], S_te2.argmax(1)),
         'meta_train': accuracy_score(M_y, meta.predict(M_X)),
         'meta_test2': accuracy_score(y[te2], P_te2.argmax(1))}
    if detail:
        cv = cross_validate(meta_model(), M_X, M_y, scoring='accuracy', return_train_score=True,
                            cv=StratifiedKFold(n_splits=4, shuffle=True, random_state=RS))
        pred = P_te2.argmax(1)
        r.update({'meta_cv_train': cv['train_score'].mean(), 'meta_cv_val': cv['test_score'].mean(),
                  'meta_cv_val_std': cv['test_score'].std(),
                  'prec': precision_score(y[te2], pred, average='macro', zero_division=0),
                  'rec': recall_score(y[te2], pred, average='macro', zero_division=0),
                  'f1': f1_score(y[te2], pred, average='macro', zero_division=0),
                  'auc': macro_auc(y[te2], P_te2), 'base_auc': macro_auc(y[te2], S_te2),
                  'cm': confusion_matrix(y[te2], pred, labels=np.arange(n_classes))})
    return r


def risk(gap):
    return 'HIGH' if gap > MAX_GAP else ('MODERATE' if gap > MODERATE_GAP else 'LOW')


def fit_status(train_acc, gap):
    if gap > MAX_GAP:
        return 'OVERFITTING'
    if train_acc < UNDERFIT_TRAIN:
        return 'UNDERFITTING'
    return 'GOOD FIT' if gap <= MODERATE_GAP else 'GOOD FIT (moderate gap)'


rows, cms = [], {}
t_all = time.time()
for name, (clf, category) in classifiers.items():
    t0 = time.time()
    base = make_pipe(clf)

    # OLD way: base on Training 1 (160) -> Testing 1 (40)
    old = clone(base).fit(X[tr1], y[tr1])
    old_tr, old_te = accuracy_score(y[tr1], old.predict(X[tr1]).ravel()), accuracy_score(y[te1], old.predict(X[te1]).ravel())

    # NEW scheme, main split (seed 42) with full metrics, then repeats with new Training 2 / Testing 2 draws
    main = run_scheme(base, *split2(RS), detail=True)
    reps = pd.DataFrame([main] + [run_scheme(base, *split2(RS + k)) for k in range(1, N_REPEATS)])
    cms[name] = main['cm']

    gap = main['meta_train'] - main['meta_test2']
    cv_gap = main['meta_cv_train'] - main['meta_cv_val']
    worst = max(gap, cv_gap)
    status = fit_status(main['meta_train'], worst)
    print(f"{name:21s} OLD train {old_tr:.3f} test {old_te:.3f} | BASE(128) test2 {main['base_test2']:.3f} | "
          f"META train {main['meta_train']:.3f} innerCV train {main['meta_cv_train']:.3f} val {main['meta_cv_val']:.3f} "
          f"test2 {main['meta_test2']:.3f} | {N_REPEATS}x test2 base {reps['base_test2'].mean():.3f} "
          f"meta {reps['meta_test2'].mean():.3f} | {status} ({time.time() - t0:.0f}s)", flush=True)

    rows.append({
        'Classifier Name': name, 'Category': category,
        # old way
        'OLD Train Acc (160)': round(old_tr, 4), 'OLD Test Acc (Testing 1, 40)': round(old_te, 4),
        'OLD Gap': round(old_tr - old_te, 4), 'OLD Overfitting Risk': risk(old_tr - old_te),
        # base alone on the new split
        'BASE Train Acc (Training 2, 128)': round(main['base_train'], 4),
        'BASE Test Acc (Testing 2, 32)': round(main['base_test2'], 4),
        'BASE ROC-AUC (Testing 2)': round(main['base_auc'], 4),
        # meta model
        'META Train Acc (168)': round(main['meta_train'], 4),
        'META Inner CV Train Acc': round(main['meta_cv_train'], 4),
        'META Inner CV Val Acc': round(main['meta_cv_val'], 4),
        'META Inner CV (4-fold)': f"{main['meta_cv_val']:.4f} +/- {main['meta_cv_val_std']:.4f}",
        'META Test Acc (Testing 2, 32)': round(main['meta_test2'], 4),
        'META Precision (Macro)': round(main['prec'], 4),
        'META Recall (Macro)': round(main['rec'], 4),
        'META F1-Score (Macro)': round(main['f1'], 4),
        'META ROC-AUC (Macro OvR)': round(main['auc'], 4),
        'META Confusion Matrix (Correct/Total)': f"{np.trace(main['cm'])}/{main['cm'].sum()}",
        'META Train-Test Gap': round(gap, 4), 'META Inner CV Gap': round(cv_gap, 4),
        'META Overfitting Risk': risk(worst), 'META Fit Status': status,
        # repeats
        f'BASE Test2 Acc ({N_REPEATS} splits)': f"{reps['base_test2'].mean():.4f} +/- {reps['base_test2'].std():.4f}",
        f'META Test2 Acc ({N_REPEATS} splits)': f"{reps['meta_test2'].mean():.4f} +/- {reps['meta_test2'].std():.4f}",
        'BASE Test2 Mean': round(reps['base_test2'].mean(), 4),
        'META Test2 Mean': round(reps['meta_test2'].mean(), 4),
        'META minus BASE (Test2 Mean)': round(reps['meta_test2'].mean() - reps['base_test2'].mean(), 4),
        'Time (sec)': round(time.time() - t0, 1),
    })

df = pd.DataFrame(rows).sort_values(['META Test2 Mean', 'META Test Acc (Testing 2, 32)'], ascending=False)
df.insert(0, 'Rank', range(1, len(df) + 1))

tr2, te2 = split2(RS)
split_df = pd.DataFrame({'Sample': idx, 'Writer': y_raw,
                         'Set': np.select([np.isin(idx, tr2), np.isin(idx, te2), np.isin(idx, te1)],
                                          ['Training 2 (base train, meta train)', 'Testing 2 (final test)',
                                           'Testing 1 (meta train)'], default='')})
summary_cols = ['Rank', 'Classifier Name', 'OLD Train Acc (160)', 'OLD Test Acc (Testing 1, 40)', 'OLD Gap',
                'BASE Test Acc (Testing 2, 32)', 'META Train Acc (168)', 'META Inner CV Train Acc',
                'META Inner CV Val Acc', 'META Test Acc (Testing 2, 32)', 'META Train-Test Gap',
                'META Fit Status', f'BASE Test2 Acc ({N_REPEATS} splits)', f'META Test2 Acc ({N_REPEATS} splits)',
                'META minus BASE (Test2 Mean)']

with pd.ExcelWriter(OUT, engine='openpyxl') as w:
    df[summary_cols].to_excel(w, sheet_name='Summary', index=False)
    df.to_excel(w, sheet_name='All Metrics', index=False)
    split_df.to_excel(w, sheet_name='Data Split', index=False)
    split_df['Set'].value_counts().rename_axis('Set').reset_index(name='Samples') \
        .to_excel(w, sheet_name='Split Sizes', index=False)
    for name in df['Classifier Name']:
        pd.DataFrame(cms[name], index=[f"T:{c}" for c in le.classes_], columns=[f"P:{c}" for c in le.classes_]) \
          .to_excel(w, sheet_name=f"CM - {name}"[:31])
    pd.DataFrame({
        'Property': ['Feature File', 'Samples', 'Writers', 'Split 1', 'Split 2', 'Base model trains on',
                     'Meta model trains on', 'Meta model tested on', 'Meta model', 'Meta features',
                     'Base settings', 'Meta inner CV', 'Repeats', 'HIGH Overfitting', 'Underfitting', 'Random State'],
        'Value': ['alexnet_features_no_relu.npy', len(y), n_classes,
                  '200 -> Training 1 (160) + Testing 1 (40), stratified',
                  'Training 1 (160) -> Training 2 (128) + Testing 2 (32: one sample from each of 32 random writers)',
                  'Training 2 (128)', 'base predictions on Training 2 (128) + Testing 1 (40) = 168',
                  'base predictions on Testing 2 (32)', 'Logistic Regression',
                  "base model's 40 class probabilities",
                  'classifier defaults, inside StandardScaler + PCA(95%)', 'Stratified 4-fold on the 168 meta samples',
                  f'{N_REPEATS} different Training 2 / Testing 2 draws (mean +/- std)',
                  f'Meta train-test gap or inner CV gap > {MAX_GAP}', f'Meta training accuracy < {UNDERFIT_TRAIN}', RS]
    }).to_excel(w, sheet_name='Dataset Info', index=False)
    pd.DataFrame({'Encoded': range(n_classes), 'Original': le.classes_}).to_excel(w, sheet_name='Class Labels', index=False)
    for sn in w.sheets:
        ws = w.sheets[sn]
        for c in ws.columns:
            ws.column_dimensions[c[0].column_letter].width = min(max(len(str(x.value or '')) for x in c) + 3, 45)

print("\n========== Ranking (by META Test2 mean over splits) ==========")
print(df[summary_cols].to_string(index=False))
print(f"\n[DONE] {time.time() - t_all:.0f}s. Saved: {OUT}")
