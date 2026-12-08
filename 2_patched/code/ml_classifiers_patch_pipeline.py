"""
Patch-based ML Classification — 17 classifiers x 4 tuning strategies, tuned to reduce overfitting
(the normal-image version is 1_normal/code/ml_classifiers_pipeline.py)

Data        : 2_patched/features/alexnet_patch_features.npy  (3,974 patches x 4096, AlexNet FC7 no-ReLU)
              made by 2_patched/code/extract_alexnet_patches.py: each page cut into 224x224
              handwriting patches (~20 per page), labels = writer, groups = page
Split       : 80:20 BY PAGE — per writer 4 pages train, 1 page test (random, seed 42);
              all patches of a page stay on the same side (no leakage)
Validation  : Train-Test split, Group K-Fold (5), Stratified Group K-Fold (5)  [group = page]
Prediction  : per patch, and per PAGE by voting (mean class probability over its patches)
Classifiers : Logistic Regression, Perceptron, LDA, KNN, Decision Tree, Extra Trees,
              Random Forest, XGBoost (GPU), CatBoost (GPU), AdaBoost,
              Gradient Boosting (sklearn HistGradientBoosting), LightGBM, Voting, Stacking,
              SVM, Naive Bayes, Neural Network (MLP)
Tuning      : Default (baseline), Grid Search, Random Search, Bayesian Optimization (Optuna TPE)
              Every search picks the best validation accuracy among settings whose inner-CV
              train-val gap <= TARGET_GAP (overfitting-aware selection).
Metrics     : Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, Training Accuracy —
              at patch level and page level; train-test and CV gaps; Fit Status
Output      : 2_patched/results/ml_classifiers_patch_results.xlsx (rewritten after every classifier)

Usage (from the project folder):
  python 2_patched/code/ml_classifiers_patch_pipeline.py            # all 17
  python 2_patched/code/ml_classifiers_patch_pipeline.py LDA SVM    # only these,
                                                                  # merged into the existing xlsx
Env: N_JOBS (default 4), N_ITER (default 20, heavy models use fewer), RESULTS_XLSX,
     CNN = alexnet (default) | vgg16 | mobilenet | resnet50 | efficientnet
           -> features/<cnn>_patch_features.csv,
           results/ml_classifiers_patch_results.xlsx (alexnet) or ..._<cnn>.xlsx (others)
"""
import os
os.environ['PYTHONWARNINGS'] = 'ignore'   # also silence joblib worker processes
import sys
import shutil
import tempfile
import numpy as np, pandas as pd, time, warnings
from pathlib import Path
warnings.filterwarnings('ignore')

import optuna
from joblib import Memory, Parallel, delayed
from scipy.stats import loguniform, randint, uniform
from scipy.special import softmax
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.model_selection import (GroupKFold, StratifiedGroupKFold, StratifiedKFold,
                                     cross_validate, GridSearchCV, RandomizedSearchCV)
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

optuna.logging.set_verbosity(optuna.logging.WARNING)

RS = 42
N_JOBS = int(os.environ.get('N_JOBS', 4))
N_ITER = int(os.environ.get('N_ITER', 20))
TUNINGS = ['Default', 'Grid Search', 'Random Search', 'Bayesian Optimization']

MAX_GAP        = 0.20   # gap above this = HIGH overfitting
MODERATE_GAP   = 0.10   # gap above this = MODERATE overfitting
TARGET_GAP     = 0.15   # stricter gap used while tuning (inner-CV gap is only an estimate)
UNDERFIT_TRAIN = 0.50   # training accuracy below this = underfitting

CNN = os.environ.get('CNN', 'alexnet').lower()           # which CNN's FC7 features to use
CNN_NAME = {'alexnet': 'AlexNet', 'vgg16': 'VGG16', 'mobilenet': 'MobileNetV2',
            'resnet50': 'ResNet50', 'efficientnet': 'EfficientNet-B0'}[CNN]
CNN_LAYER = {'alexnet': 'FC7, no ReLU', 'vgg16': 'FC7, no ReLU', 'mobilenet': 'global avg-pool, 1280-D',
             'resnet50': 'global avg-pool, 2048-D', 'efficientnet': 'global avg-pool, 1280-D'}[CNN]

OUT_DIR = Path(__file__).resolve().parent
FEATURES_DIR = OUT_DIR.parent / 'features'
CACHE_DIR = Path(tempfile.gettempdir()) / f'ml_patch_pipeline_cache_{CNN}'   # scaler+PCA fits, reused
memory = Memory(str(CACHE_DIR), verbose=0)

# ── Load (same patches and row order for every CNN) ──
FEATURE_CSV = FEATURES_DIR / f'{CNN}_patch_features.csv'
if FEATURE_CSV.exists():   # Image_Name, Label, Page, Feature_1 ... _4096
    _df = pd.read_csv(FEATURE_CSV)
    X = _df.filter(like='Feature_').to_numpy(np.float32)
    y_raw, groups = _df['Label'].to_numpy(), _df['Page'].to_numpy()
    print(f"Features ({CNN_NAME} {CNN_LAYER}): {FEATURE_CSV}")
else:
    X = np.load(FEATURES_DIR / f'{CNN}_patch_features.npy')
    y_raw = np.load(FEATURES_DIR / 'alexnet_patch_labels.npy')    # labels/pages are shared by all CNNs
    groups = np.load(FEATURES_DIR / 'alexnet_patch_groups.npy')
le = LabelEncoder(); y = le.fit_transform(y_raw)
n_classes = len(le.classes_)
print(f"Data: {X.shape[0]} patches, {X.shape[1]} features, {n_classes} writers, "
      f"{len(set(groups))} pages")

# ── Train/Test split 80:20 BY PAGE: one random test page per writer ──
rng = np.random.default_rng(RS)
test_pages = set()
for w in le.classes_:
    pages = sorted(set(groups[y_raw == w]))
    test_pages.add(pages[rng.integers(len(pages))])
test_mask = np.isin(groups, sorted(test_pages))
X_train, X_test = X[~test_mask], X[test_mask]
y_train, y_test = y[~test_mask], y[test_mask]
g_train, g_test = groups[~test_mask], groups[test_mask]
print(f"Train: {len(set(g_train))} pages / {len(y_train)} patches  |  "
      f"Test: {len(set(g_test))} pages / {len(y_test)} patches  |  N_JOBS={N_JOBS}\n")

# CV schemes (all grouped by page)
kf    = GroupKFold(n_splits=5, shuffle=True, random_state=RS)                    # full data
skf   = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RS)          # full data
inner = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=RS)          # tuning on train


class XGBAnyLabels(XGBClassifier):
    """XGBoost requires labels 0..k-1; a Group K-Fold training fold can miss a writer,
    so re-encode the labels seen in fit and map predictions back."""
    def fit(self, X, y, **kw):
        self.labels_, y = np.unique(y, return_inverse=True)
        return super().fit(X, y, **kw)

    def predict(self, X, **kw):
        return self.labels_[super().predict(X, **kw)]


def make_pipe(clf):
    # randomized PCA on ~3,300 x 4096 takes seconds; memory= caches it per fold & size
    return Pipeline([('scaler', StandardScaler()),
                     ('pca', PCA(n_components=128, svd_solver='randomized', random_state=RS)),
                     ('clf', clf)], memory=memory)


def base_learners(svm_proba=True):
    """Fast, diverse members shared by Voting and Stacking."""
    return [('lr',  LogisticRegression(C=0.01, max_iter=3000, random_state=RS)),
            ('lda', LinearDiscriminantAnalysis(solver='lsqr', shrinkage='auto')),
            ('svm', SVC(kernel='linear', C=0.01, probability=svm_proba, random_state=RS)),
            ('et',  ExtraTreesClassifier(n_estimators=200, min_samples_leaf=4, random_state=RS, n_jobs=1))]


# ── Classifiers + search spaces (keys prefixed with clf__) ──
# 'model' = baseline; 'grid' -> GridSearchCV; 'rand' -> RandomizedSearchCV and Optuna TPE.
# Optional 'n_iter' / 'n_jobs' override the globals for slow or GPU models.
classifiers = {
    # ---------- Linear ----------
    'Logistic Regression': {
        'model': LogisticRegression(max_iter=3000, random_state=RS),
        'category': 'Linear',
        'grid': {'clf__C': [1e-3, 1e-2, 0.1, 1]},
        'rand': {'clf__C': loguniform(1e-4, 10)},
    },
    'Perceptron': {
        'model': Perceptron(max_iter=1000, random_state=RS),
        'category': 'Linear',
        'grid': {'clf__penalty': ['l2', 'elasticnet'], 'clf__alpha': [1e-4, 1e-3, 1e-2]},
        'rand': {'clf__penalty': [None, 'l2', 'l1', 'elasticnet'], 'clf__alpha': loguniform(1e-5, 1e-1),
                 'clf__eta0': loguniform(1e-3, 1)},
    },
    'LDA': {
        'model': LinearDiscriminantAnalysis(),
        'category': 'Linear (Generative)',
        'grid': [{'clf__solver': ['svd']},
                 {'clf__solver': ['lsqr'], 'clf__shrinkage': ['auto', 0.1, 0.3, 0.5, 0.7]}],
        'rand': {'clf__solver': ['lsqr', 'eigen'], 'clf__shrinkage': uniform(0, 1)},
    },
    # ---------- Distance-Based ----------
    'KNN': {
        'model': KNeighborsClassifier(),
        'category': 'Distance-Based',
        'grid': {'clf__n_neighbors': [5, 11, 21], 'clf__weights': ['uniform', 'distance'],
                 'clf__metric': ['euclidean', 'cosine']},
        'rand': {'clf__n_neighbors': randint(3, 41), 'clf__weights': ['uniform', 'distance'],
                 'clf__metric': ['euclidean', 'manhattan', 'cosine']},
    },
    # ---------- Tree-Based ----------
    'Decision Tree': {
        'model': DecisionTreeClassifier(random_state=RS),
        'category': 'Tree-Based',
        'grid': {'clf__max_depth': [5, 10, 20], 'clf__min_samples_leaf': [5, 20]},
        'rand': {'clf__criterion': ['gini', 'entropy'], 'clf__max_depth': randint(3, 25),
                 'clf__min_samples_leaf': randint(1, 50), 'clf__ccp_alpha': loguniform(1e-5, 1e-2)},
    },
    'Extra Trees': {
        'model': ExtraTreesClassifier(random_state=RS, n_jobs=2),
        'category': 'Tree-Based (Ensemble)',
        'grid': {'clf__n_estimators': [200], 'clf__max_depth': [6, 10], 'clf__min_samples_leaf': [8, 30]},
        'rand': {'clf__n_estimators': randint(100, 400), 'clf__max_depth': [4, 6, 10, 15],
                 'clf__min_samples_leaf': randint(5, 60), 'clf__max_features': ['sqrt', 'log2']},
        'n_iter': 12,
    },
    # ---------- Ensemble Learning ----------
    'Random Forest': {
        'model': RandomForestClassifier(random_state=RS, n_jobs=2),
        'category': 'Ensemble (Bagging)',
        'grid': {'clf__n_estimators': [200], 'clf__max_depth': [6, 10], 'clf__min_samples_leaf': [8, 30]},
        'rand': {'clf__n_estimators': randint(100, 400), 'clf__max_depth': [4, 6, 10, 15],
                 'clf__min_samples_leaf': randint(5, 60), 'clf__max_features': ['sqrt', 'log2'],
                 'clf__max_samples': uniform(0.2, 0.6)},
        'n_iter': 12,
    },
    # GPU boosters: one fit at a time (4 GB GPU), so no outer parallelism.
    'XGBoost': {
        'model': XGBAnyLabels(objective='multi:softprob', tree_method='hist', device='cuda',
                               eval_metric='mlogloss', random_state=RS, verbosity=0),
        'category': 'Ensemble (Gradient Boosting, GPU)',
        'grid': {'clf__n_estimators': [100], 'clf__learning_rate': [0.05],
                 'clf__max_depth': [1, 2], 'clf__reg_lambda': [10, 100]},
        'rand': {'clf__n_estimators': randint(30, 200), 'clf__learning_rate': loguniform(1e-2, 0.2),
                 'clf__max_depth': randint(1, 4), 'clf__min_child_weight': loguniform(1, 50),
                 'clf__reg_lambda': loguniform(1, 300), 'clf__gamma': loguniform(0.1, 10),
                 'clf__subsample': uniform(0.4, 0.5), 'clf__colsample_bytree': uniform(0.2, 0.6)},
        'n_iter': 10, 'n_jobs': 1,
    },
    # CatBoost's defaults (1000 trees, depth 6) are needlessly slow here; capped baseline.
    'CatBoost': {
        'model': CatBoostClassifier(loss_function='MultiClass', iterations=200, depth=4, task_type='GPU',
                                    devices='0', random_seed=RS, verbose=0, allow_writing_files=False),
        'category': 'Ensemble (Gradient Boosting, GPU)',
        'grid': {'clf__iterations': [150], 'clf__learning_rate': [0.05],
                 'clf__depth': [2, 3], 'clf__l2_leaf_reg': [30, 200]},
        'rand': {'clf__iterations': randint(50, 300), 'clf__learning_rate': loguniform(1e-2, 0.2),
                 'clf__depth': randint(1, 5), 'clf__l2_leaf_reg': loguniform(3, 500)},
        'n_iter': 10, 'n_jobs': 1,
    },
    'AdaBoost': {
        'model': AdaBoostClassifier(estimator=DecisionTreeClassifier(max_depth=1), random_state=RS),
        'category': 'Ensemble (Boosting)',
        'grid': {'clf__n_estimators': [100], 'clf__learning_rate': [0.1, 0.5],
                 'clf__estimator__max_depth': [1, 3]},
        'rand': {'clf__n_estimators': randint(30, 250), 'clf__learning_rate': loguniform(1e-2, 1),
                 'clf__estimator__max_depth': randint(1, 5), 'clf__estimator__min_samples_leaf': randint(1, 30)},
        'n_iter': 12,
    },
    # sklearn's GradientBoostingClassifier needs ~95 s for 20 trees on this data;
    # HistGradientBoosting is sklearn's fast implementation of the same algorithm (uses all cores).
    'Gradient Boosting': {
        'model': HistGradientBoostingClassifier(early_stopping=False, random_state=RS),
        'category': 'Ensemble (Gradient Boosting, Hist)',
        'grid': {'clf__max_iter': [60], 'clf__learning_rate': [0.05],
                 'clf__max_depth': [2, 3], 'clf__l2_regularization': [10.0],
                 'clf__min_samples_leaf': [50]},
        'rand': {'clf__max_iter': randint(30, 120), 'clf__learning_rate': loguniform(1e-2, 0.2),
                 'clf__max_depth': randint(1, 4), 'clf__l2_regularization': loguniform(1, 100),
                 'clf__min_samples_leaf': randint(20, 200)},
        'n_iter': 8, 'n_jobs': 1,
    },
    'LightGBM': {
        'model': LGBMClassifier(n_jobs=6, random_state=RS, verbose=-1),
        'category': 'Ensemble (Gradient Boosting)',
        'grid': {'clf__n_estimators': [100], 'clf__learning_rate': [0.05], 'clf__num_leaves': [2, 4],
                 'clf__min_child_samples': [40], 'clf__reg_lambda': [10, 100]},
        'rand': {'clf__n_estimators': randint(30, 200), 'clf__learning_rate': loguniform(1e-2, 0.2),
                 'clf__num_leaves': randint(2, 8), 'clf__min_child_samples': randint(20, 150),
                 'clf__subsample': uniform(0.4, 0.5), 'clf__subsample_freq': [1],
                 'clf__colsample_bytree': uniform(0.2, 0.6), 'clf__reg_lambda': loguniform(1, 300)},
        'n_iter': 10, 'n_jobs': 2,
    },
    'Voting': {
        'model': VotingClassifier(estimators=base_learners(), voting='soft'),
        'category': 'Ensemble (Voting: LR+LDA+SVM+ET)',
        'grid': {'clf__lr__C': [1e-3, 1e-2], 'clf__svm__C': [1e-3, 1e-2]},
        'rand': {'clf__lr__C': loguniform(1e-4, 1), 'clf__svm__C': loguniform(1e-4, 1),
                 'clf__lda__shrinkage': uniform(0, 1), 'clf__et__min_samples_leaf': randint(1, 20)},
        'n_iter': 10,
    },
    # SVM without probabilities here (stacking uses its decision_function) to keep fits fast.
    'Stacking': {
        'model': StackingClassifier(estimators=base_learners(svm_proba=False),
                                    final_estimator=LogisticRegression(C=0.1, max_iter=3000, random_state=RS),
                                    cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=RS)),
        'category': 'Ensemble (Stacking: LR+LDA+SVM+ET -> LR)',
        'grid': {'clf__final_estimator__C': [0.01, 0.1]},
        'rand': {'clf__final_estimator__C': loguniform(1e-3, 1), 'clf__lr__C': loguniform(1e-4, 1),
                 'clf__svm__C': loguniform(1e-4, 1)},
        'n_iter': 6,
    },
    # ---------- SVM ----------
    'SVM': {
        'model': SVC(probability=True, random_state=RS),
        'category': 'Kernel-Based',
        'grid': [{'clf__kernel': ['linear'], 'clf__C': [1e-3, 1e-2, 0.1]},
                 {'clf__kernel': ['rbf'], 'clf__C': [1, 10], 'clf__gamma': ['scale']}],
        'rand': {'clf__kernel': ['linear', 'rbf'], 'clf__C': loguniform(1e-4, 100),
                 'clf__gamma': loguniform(1e-4, 1e-1)},
        'n_iter': 12,
    },
    # ---------- Naive Bayes ----------
    'Naive Bayes': {
        'model': GaussianNB(),
        'category': 'Probabilistic',
        'grid': {'clf__var_smoothing': [1e-9, 1e-5, 1e-3, 1e-2, 0.1, 1]},
        'rand': {'clf__var_smoothing': loguniform(1e-9, 10)},
    },
    # ---------- Neural Networks ----------
    'Neural Network (MLP)': {
        'model': MLPClassifier(max_iter=300, random_state=RS),
        'category': 'Neural Network',
        'grid': {'clf__hidden_layer_sizes': [(128,), (256,)], 'clf__alpha': [1, 10]},
        'rand': {'clf__hidden_layer_sizes': [(64,), (128,), (256,), (256, 128)],
                 'clf__alpha': loguniform(1e-2, 100), 'clf__learning_rate_init': loguniform(1e-4, 1e-2),
                 'clf__max_iter': [50, 150, 300], 'clf__activation': ['relu', 'tanh']},
        'n_iter': 12,
    },
}

# Fewer PCA components = less capacity to memorise; tune it for every classifier.
# A few fixed sizes (not a continuous range) so the cached PCA fits get reused.
for cfg in classifiers.values():
    grids = cfg['grid'] if isinstance(cfg['grid'], list) else [cfg['grid']]
    cfg['grid'] = [{**g, 'pca__n_components': [64, 128]} for g in grids]
    cfg['rand'] = {**cfg['rand'], 'pca__n_components': [32, 64, 96, 128]}


# ── Overfitting-aware selection ──
def fit_score(val, train):
    """Rank settings: any setting within TARGET_GAP beats every setting outside it.
    Inside: highest validation accuracy (small gap breaks ties).
    Outside: validation accuracy minus the excess gap, shifted below all passing settings."""
    gap = train - val
    if gap <= TARGET_GAP:
        return val - 0.01 * max(gap, 0)
    return val - (gap - TARGET_GAP) - 1.0


def pick_best(cv_results):
    """refit= callable for Grid/RandomizedSearchCV."""
    return int(np.argmax([fit_score(v, t) for v, t in
                          zip(cv_results['mean_test_score'], cv_results['mean_train_score'])]))


# ── Bayesian Optimization: Optuna TPE over the same space as Random Search ──
def suggest(trial, name, space):
    """Map a RandomizedSearchCV entry (list or frozen scipy distribution) to an Optuna suggestion."""
    if isinstance(space, list):
        # Optuna categoricals must be primitives, so index tuples like hidden_layer_sizes
        idx = trial.suggest_categorical(name, list(range(len(space)))) \
            if any(isinstance(v, tuple) for v in space) else None
        return space[idx] if idx is not None else trial.suggest_categorical(name, space)
    dist, args = space.dist.name, space.args
    if dist in ('loguniform', 'reciprocal'):
        return trial.suggest_float(name, args[0], args[1], log=True)
    if dist == 'uniform':
        return trial.suggest_float(name, args[0], args[0] + args[1])
    if dist == 'randint':
        return trial.suggest_int(name, args[0], args[1] - 1)
    raise ValueError(f"No Optuna mapping for {name}: {dist}")


def bayes_search(base, space, n_iter, n_jobs):
    def objective(trial):
        params = {k: suggest(trial, k, v) for k, v in space.items()}
        cv = cross_validate(clone(base).set_params(**params), X_train, y_train, groups=g_train,
                            cv=inner, scoring='accuracy', return_train_score=True, n_jobs=n_jobs)
        val, tr = cv['test_score'].mean(), cv['train_score'].mean()
        trial.set_user_attr('params', params)
        trial.set_user_attr('val', val); trial.set_user_attr('std', cv['test_score'].std())
        trial.set_user_attr('train', tr)
        return fit_score(val, tr)
    study = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=RS))
    study.optimize(objective, n_trials=n_iter)
    bt = study.best_trial
    model = clone(base).set_params(**bt.user_attrs['params']).fit(X_train, y_train)
    log = [{'params': t.user_attrs['params'], 'val': t.user_attrs['val'], 'std': t.user_attrs['std'],
            'train': t.user_attrs['train'], 'score': t.value} for t in study.trials]
    return model, bt.user_attrs['params'], bt.user_attrs['val'], bt.user_attrs['train'], log


# ── Scores, page voting, grouped CV ──
def class_scores(model, X_):
    """(n, n_classes) class scores: probabilities, or softmax of decision_function,
    with columns aligned to all writers even if the model never saw some of them."""
    if hasattr(model, 'predict_proba'):
        try:
            s = model.predict_proba(X_)
        except Exception:
            s = softmax(model.decision_function(X_), axis=1)
    else:
        s = softmax(model.decision_function(X_), axis=1)
    clf = model[-1]
    cls = clf.labels_ if hasattr(clf, 'labels_') else model.classes_
    full = np.zeros((len(X_), n_classes))
    full[:, np.asarray(cls, dtype=int)] = s
    return full


def page_vote(scores, y_, g_):
    """Writer per page = class with the highest mean score over the page's patches."""
    df = pd.DataFrame(scores); df['_g'] = g_
    agg = df.groupby('_g').mean()
    truth = pd.Series(y_, index=g_).groupby(level=0).first().loc[agg.index].to_numpy()
    pred = agg.to_numpy().argmax(1)
    return (pred == truth).mean(), pred, truth


def eval_fold(est, X_, y_, g_, tr, va):
    m = clone(est).fit(X_[tr], y_[tr])
    s_tr, s_va = class_scores(m, X_[tr]), class_scores(m, X_[va])
    return {'patch_tr': accuracy_score(y_[tr], s_tr.argmax(1)),
            'patch_va': accuracy_score(y_[va], s_va.argmax(1)),
            'page_tr': page_vote(s_tr, y_[tr], g_[tr])[0],
            'page_va': page_vote(s_va, y_[va], g_[va])[0]}


def run_cv(est, cv, n_jobs):
    folds = Parallel(n_jobs=n_jobs)(delayed(eval_fold)(est, X, y, groups, tr, va)
                                    for tr, va in cv.split(X, y, groups))
    return pd.DataFrame(folds)


def fmt_params(p):
    return ', '.join(f"{k.replace('clf__', '')}={round(v, 5) if isinstance(v, float) else v}"
                     for k, v in sorted(p.items())) if p else 'default'


def risk(gap):
    return 'HIGH' if gap > MAX_GAP else ('MODERATE' if gap > MODERATE_GAP else 'LOW')


def fit_status(train_acc, worst_gap):
    if worst_gap > MAX_GAP:
        return 'OVERFITTING'
    if train_acc < UNDERFIT_TRAIN:
        return 'UNDERFITTING'
    return 'GOOD FIT' if worst_gap <= MODERATE_GAP else 'GOOD FIT (moderate gap)'


# ── Optional: run only the classifiers named on the command line, merge with existing xlsx ──
(OUT_DIR.parent / 'results').mkdir(exist_ok=True)
_suffix = '' if CNN == 'alexnet' else f'_{CNN}'
out = os.environ.get('RESULTS_XLSX', str(OUT_DIR.parent / 'results' / f'ml_classifiers_patch_results{_suffix}.xlsx'))
only = sys.argv[1:]
unknown = [n for n in only if n not in classifiers]
if unknown:
    sys.exit(f"Unknown classifier(s): {unknown}. Choose from: {list(classifiers)}")
def wait_until_writable(path):
    """If the results workbook is open in Excel, wait (instead of crashing) until it is closed."""
    warned = False
    while os.path.exists(path):
        try:
            open(path, 'a').close()
            return
        except PermissionError:
            if not warned:
                print(f"  [WAITING] {path} is open in Excel - close it and the run continues.", flush=True)
                warned = True
            time.sleep(20)


def replace_when_free(src, dst):
    wait_until_writable(dst)
    while True:
        try:
            os.replace(src, dst); return
        except PermissionError:
            wait_until_writable(dst); time.sleep(5)


wait_until_writable(out)
prev_df, prev_logs, prev_cms = pd.DataFrame(), pd.DataFrame(), {}
if only and os.path.exists(out):
    old = pd.read_excel(out, sheet_name=None, keep_default_na=False, na_values=[''])
    prev_df = old['All Results'][~old['All Results']['Classifier Name'].isin(only)]
    prev_logs = old['Search Logs'][~old['Search Logs']['Classifier'].isin(only)]
    prev_cms = {sn[5:]: sh.iloc[:, 1:].to_numpy() for sn, sh in old.items()
                if sn.startswith('CM - ') and sn[5:] not in only}
    print(f"Running only {only}; keeping {prev_df['Classifier Name'].nunique()} classifiers from {out}\n")
to_run = {n: classifiers[n] for n in (only or classifiers)}


def pick_best_rows(df):
    """Best variant per classifier: fewest problems first (HIGH overfitting at page level,
    HIGH overfitting at patch level, underfitting), then Stratified Group K-Fold page accuracy,
    then test page accuracy."""
    d = df.assign(_ok=(df['Overfitting Risk (page)'] != 'HIGH').astype(int)
                      + (df['Overfitting Risk (patch)'] != 'HIGH').astype(int)
                      + (df['Fit Status (page)'] != 'UNDERFITTING').astype(int))
    keys = ['_ok', 'SGKF Page Acc Mean', 'Test Page Accuracy']
    best = (d.sort_values(keys, ascending=False)
             .groupby('Classifier Name', sort=False).head(1)
             .sort_values(keys, ascending=False)
             .drop(columns='_ok').reset_index(drop=True))
    best.insert(0, 'Rank', range(1, len(best) + 1))
    return best


split_df = (pd.DataFrame({'Page': groups, 'Writer': y_raw, 'Set': np.where(test_mask, 'Test', 'Train')})
              .groupby(['Writer', 'Page', 'Set']).size().rename('Patches').reset_index())


def save_excel(df, logs, conf_mats):
    best = pick_best_rows(df)
    order = [n for n in classifiers if n in set(df['Classifier Name'])]
    check_cols = ['Rank', 'Classifier Name', 'Tuning',
                  'Train Page Accuracy', 'Test Page Accuracy', 'Page Train-Test Gap',
                  'SGKF Page Train Acc', 'SGKF Page Acc Mean', 'SGKF Page Gap',
                  'Overfitting Risk (page)', 'Fit Status (page)',
                  'Training Accuracy * (patch)', 'Test Accuracy (patch)', 'Patch Train-Test Gap',
                  'SGKF Patch Gap', 'Overfitting Risk (patch)', 'Fit Status (patch)']

    tmp_out = out[:-5] + '.saving.xlsx'   # write next to it first; swap in when Excel is not holding it
    with pd.ExcelWriter(tmp_out, engine='openpyxl') as w:
        best.to_excel(w, sheet_name='Best per Classifier', index=False)
        best[check_cols].to_excel(w, sheet_name='Overfitting Check', index=False)
        df.to_excel(w, sheet_name='All Results', index=False)
        for metric, sheet in [('Test Page Accuracy', 'Test Page Acc'), ('SGKF Page Acc Mean', 'SGKF Page Acc'),
                              ('Test Accuracy (patch)', 'Test Patch Acc'), ('F1-Score (Macro, patch)', 'F1 patch'),
                              ('Page Train-Test Gap', 'Page Gap'), ('Patch Train-Test Gap', 'Patch Gap'),
                              ('Fit Status (page)', 'Fit Status page'), ('Fit Status (patch)', 'Fit Status patch')]:
            df.pivot(index='Classifier Name', columns='Tuning', values=metric) \
              .reindex(index=order, columns=TUNINGS) \
              .to_excel(w, sheet_name=f"Tuning - {sheet}")
        logs.to_excel(w, sheet_name='Search Logs', index=False)
        for _, r in best.iterrows():
            cm = conf_mats.get((r['Classifier Name'], r['Tuning']), prev_cms.get(r['Classifier Name']))
            pd.DataFrame(cm, index=[f"T:{c}" for c in le.classes_], columns=[f"P:{c}" for c in le.classes_]) \
              .to_excel(w, sheet_name=f"CM - {r['Classifier Name']}"[:31])
        split_df.to_excel(w, sheet_name='Train-Test Split', index=False)
        pd.DataFrame({
            'Property': ['Feature File', 'Samples', 'Sample', 'Original Dims', 'Writers (classes)', 'Pages',
                         'Patches per page', 'Train', 'Test', 'Split', 'Group K-Fold CV',
                         'Stratified Group K-Fold CV', 'Tuning Inner CV', 'Search iterations',
                         'Bayesian Optimization', 'Tuning Objective', 'Page prediction',
                         'HIGH Overfitting', 'MODERATE Overfitting', 'Underfitting', 'Fit Status (page)',
                         'Fit Status (patch)', 'PCA', 'Leakage Control', 'Ranking', 'Random State'],
            'Value': [f'{CNN}_patch_features.csv ({CNN_NAME} {CNN_LAYER})', X.shape[0],
                      '224x224 handwriting patch cut from a full-resolution page', X.shape[1], n_classes,
                      len(set(groups)), f"{split_df['Patches'].min()}-{split_df['Patches'].max()}",
                      f"{len(set(g_train))} pages / {len(y_train)} patches",
                      f"{len(set(g_test))} pages / {len(y_test)} patches",
                      '80:20 BY PAGE (4 train + 1 test page per writer, random, seed 42)',
                      '5-fold, grouped by page', '5-fold, grouped by page, stratified by writer',
                      'Stratified Group 4-fold on training pages',
                      f'{N_ITER} (slow models: see n_iter in code)',
                      'Optuna TPE, same space as Random Search',
                      f'Best val accuracy among settings with inner train-val gap <= {TARGET_GAP} (patch level)',
                      "Mean class probability over the page's patches (vote)",
                      f'Train-Test gap or Stratified Group K-Fold train-val gap > {MAX_GAP}',
                      f'Gap > {MODERATE_GAP}', f'Training accuracy < {UNDERFIT_TRAIN}',
                      'Writer per page (the real task)', 'Single 224x224 patch (stricter)',
                      'Tuned: 32/64/96/128 components (randomized), fitted per fold',
                      'Split + every CV grouped by page; scaler+PCA inside Pipeline',
                      'Not-HIGH page overfitting first, then SGKF page accuracy, then test page accuracy', RS]
        }).to_excel(w, sheet_name='Dataset Info', index=False)
        pd.DataFrame({'Encoded': range(n_classes), 'Original': le.classes_}) \
          .to_excel(w, sheet_name='Class Labels', index=False)
        for sn in w.sheets:
            ws = w.sheets[sn]
            for c in ws.columns:
                ws.column_dimensions[c[0].column_letter].width = min(max(len(str(x.value or '')) for x in c) + 3, 50)
    replace_when_free(tmp_out, out)
    return best


results, conf_mats, search_logs, failed = [], {}, [], []
t_all = time.time()

for name, cfg in to_run.items():
    print(f"========== {name} ==========", flush=True)
    t_clf = time.time()
    n_iter, n_jobs = min(cfg.get('n_iter', N_ITER), N_ITER), cfg.get('n_jobs', N_JOBS)
    try:
        base = make_pipe(cfg['model'])
        variants = {}

        # Default (baseline)
        t0 = time.time(); m = clone(base).fit(X_train, y_train)
        variants['Default'] = (m, {}, np.nan, np.nan, time.time() - t0)

        # Grid Search
        t0 = time.time()
        gs = GridSearchCV(clone(base), cfg['grid'], cv=inner, scoring='accuracy', n_jobs=n_jobs,
                          return_train_score=True, refit=pick_best)
        gs.fit(X_train, y_train, groups=g_train)
        i = gs.best_index_
        variants['Grid Search'] = (gs.best_estimator_, gs.best_params_, gs.cv_results_['mean_test_score'][i],
                                   gs.cv_results_['mean_train_score'][i], time.time() - t0)

        # Random Search
        t0 = time.time()
        rs = RandomizedSearchCV(clone(base), cfg['rand'], n_iter=n_iter, cv=inner, scoring='accuracy',
                                n_jobs=n_jobs, random_state=RS, return_train_score=True, refit=pick_best)
        rs.fit(X_train, y_train, groups=g_train)
        i = rs.best_index_
        variants['Random Search'] = (rs.best_estimator_, rs.best_params_, rs.cv_results_['mean_test_score'][i],
                                     rs.cv_results_['mean_train_score'][i], time.time() - t0)

        # Bayesian Optimization
        t0 = time.time()
        bm, bp, bval, btr, blog = bayes_search(base, cfg['rand'], n_iter, n_jobs)
        variants['Bayesian Optimization'] = (bm, bp, bval, btr, time.time() - t0)

        clf_logs = []
        for sname, search in [('Grid Search', gs), ('Random Search', rs)]:
            cvr = search.cv_results_
            for j, (p, mu, sd, tr) in enumerate(zip(cvr['params'], cvr['mean_test_score'],
                                                    cvr['std_test_score'], cvr['mean_train_score'])):
                clf_logs.append({'Classifier': name, 'Search': sname, 'Params': fmt_params(p),
                                 'Mean Train Acc (patch)': round(tr, 4), 'Mean CV Acc (patch)': round(mu, 4),
                                 'Std CV Acc': round(sd, 4), 'Train-Val Gap': round(tr - mu, 4),
                                 'Within Gap Target': tr - mu <= TARGET_GAP,
                                 'Selection Score': round(fit_score(mu, tr), 4),
                                 'Selected': j == search.best_index_})
        best_b = int(np.argmax([t['score'] for t in blog]))
        for j, t in enumerate(blog):
            clf_logs.append({'Classifier': name, 'Search': 'Bayesian Optimization',
                             'Params': fmt_params(t['params']), 'Mean Train Acc (patch)': round(t['train'], 4),
                             'Mean CV Acc (patch)': round(t['val'], 4), 'Std CV Acc': round(t['std'], 4),
                             'Train-Val Gap': round(t['train'] - t['val'], 4),
                             'Within Gap Target': t['train'] - t['val'] <= TARGET_GAP,
                             'Selection Score': round(t['score'], 4), 'Selected': j == best_b})

        clf_rows = []
        for tuning, (m, params, inner_val, inner_tr, t_fit) in variants.items():
            s_tr, s_te = class_scores(m, X_train), class_scores(m, X_test)
            ytr_p, yte_p = s_tr.argmax(1), s_te.argmax(1)
            tr_acc, te_acc = accuracy_score(y_train, ytr_p), accuracy_score(y_test, yte_p)
            prec = precision_score(y_test, yte_p, average='macro', zero_division=0)
            rec  = recall_score(y_test, yte_p, average='macro', zero_division=0)
            f1   = f1_score(y_test, yte_p, average='macro', zero_division=0)
            try:
                roc = roc_auc_score(y_test, s_te / s_te.sum(1, keepdims=True), multi_class='ovr',
                                    average='macro', labels=np.arange(n_classes))
            except Exception:
                roc = np.nan
            cm = confusion_matrix(y_test, yte_p, labels=np.arange(n_classes))
            conf_mats[(name, tuning)] = cm
            pg_tr = page_vote(s_tr, y_train, g_train)[0]
            pg_te, pg_pred, pg_truth = page_vote(s_te, y_test, g_test)

            final = clone(m)   # same hyperparameters (incl. PCA size), unfitted
            kcv, scv = run_cv(final, kf, n_jobs), run_cv(final, skf, n_jobs)
            gap, cv_gap = tr_acc - te_acc, scv['patch_tr'].mean() - scv['patch_va'].mean()
            pg_gap, pg_cv_gap = pg_tr - pg_te, scv['page_tr'].mean() - scv['page_va'].mean()
            worst_patch, worst_page = max(gap, cv_gap), max(pg_gap, pg_cv_gap)
            st_patch, st_page = fit_status(tr_acc, worst_patch), fit_status(pg_tr, worst_page)

            print(f"  [{tuning:21s}] PAGE train {pg_tr:.3f} test {pg_te:.3f} SGKF {scv['page_va'].mean():.3f} "
                  f"gap {worst_page:+.3f} {st_page:12s} | patch train {tr_acc:.3f} test {te_acc:.3f} "
                  f"gap {worst_patch:+.3f} {st_patch}", flush=True)

            clf_rows.append({
                'Classifier Name': name,
                'Category': cfg['category'],
                'Tuning': tuning,
                'Best Hyperparameters': fmt_params(params),
                'Inner CV Train Acc (patch)': round(inner_tr, 4) if not np.isnan(inner_tr) else 'N/A',
                'Inner CV Val Acc (patch)': round(inner_val, 4) if not np.isnan(inner_val) else 'N/A',
                # page level (writer identified per page by voting)
                'Train Page Accuracy': round(pg_tr, 4),
                'Test Page Accuracy': round(pg_te, 4),
                'Test Pages Correct': f"{int((pg_pred == pg_truth).sum())}/{len(pg_truth)}",
                'Page Train-Test Gap': round(pg_gap, 4),
                'GKF Page Acc Mean': round(kcv['page_va'].mean(), 4),
                'SGKF Page Train Acc': round(scv['page_tr'].mean(), 4),
                'SGKF Page Acc Mean': round(scv['page_va'].mean(), 4),
                'SGKF Page Acc Std': round(scv['page_va'].std(), 4),
                'SGKF Page Gap': round(pg_cv_gap, 4),
                'Overfitting Risk (page)': risk(worst_page),
                'Fit Status (page)': st_page,
                # patch level (single 224x224 patch)
                'Training Accuracy * (patch)': round(tr_acc, 4),
                'Test Accuracy (patch)': round(te_acc, 4),
                'Precision (Macro, patch)': round(prec, 4),
                'Recall (Macro, patch)': round(rec, 4),
                'F1-Score (Macro, patch)': round(f1, 4),
                'ROC-AUC (Macro OvR, patch)': round(roc, 4) if not np.isnan(roc) else 'N/A',
                'Confusion Matrix (patch Correct/Total)': f"{np.trace(cm)}/{cm.sum()}",
                'Group K-Fold CV (5, patch)': f"{kcv['patch_va'].mean():.4f} +/- {kcv['patch_va'].std():.4f}",
                'Stratified Group K-Fold CV (5, patch) *': f"{scv['patch_va'].mean():.4f} +/- {scv['patch_va'].std():.4f}",
                'SGKF Patch Train Acc': round(scv['patch_tr'].mean(), 4),
                'SGKF Patch Acc Mean': round(scv['patch_va'].mean(), 4),
                'Patch Train-Test Gap': round(gap, 4),
                'SGKF Patch Gap': round(cv_gap, 4),
                'Overfitting Risk (patch)': risk(worst_patch),
                'Fit Status (patch)': st_patch,
                'Fit/Search Time (sec)': round(t_fit, 2),
            })
    except Exception as e:   # keep going; rerun just this one later with its name as argument
        print(f"  [FAILED] {type(e).__name__}: {e}\n", flush=True)
        failed.append(name)
        continue

    results += clf_rows; search_logs += clf_logs
    df = pd.concat([prev_df, pd.DataFrame(results)], ignore_index=True)
    logs = pd.concat([prev_logs, pd.DataFrame(search_logs)], ignore_index=True)
    best = save_excel(df, logs, conf_mats)
    print(f"  ({time.time() - t_clf:.0f}s, saved)\n", flush=True)

if results:
    print("========== Ranking (best variant per classifier) ==========")
    print(best[['Rank', 'Classifier Name', 'Tuning', 'Train Page Accuracy', 'Test Page Accuracy',
                'SGKF Page Acc Mean', 'Overfitting Risk (page)', 'Fit Status (page)',
                'Training Accuracy * (patch)', 'Test Accuracy (patch)', 'Overfitting Risk (patch)']]
          .to_string(index=False))
    for level in ['page', 'patch']:
        hi = best.loc[best[f'Overfitting Risk ({level})'] == 'HIGH', 'Classifier Name'].tolist()
        uf = best.loc[best[f'Fit Status ({level})'] == 'UNDERFITTING', 'Classifier Name'].tolist()
        print(f"\nStill HIGH overfitting ({level} level) : {hi or 'none'}")
        print(f"Underfitting ({level} level)          : {uf or 'none'}")
if failed:
    print(f"\n[FAILED] {failed} - rerun with: python 2_patched/code/ml_classifiers_patch_pipeline.py " +
          ' '.join(f'"{n}"' for n in failed))
shutil.rmtree(CACHE_DIR, ignore_errors=True)
print(f"\n[DONE] {time.time() - t_all:.0f}s total. Saved: {out}")
