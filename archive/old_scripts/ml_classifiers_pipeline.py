"""
ML Classification — 10 Classifiers with Grid Search & Random Search tuning
Classifiers : Logistic Regression, Perceptron, LDA, KNN, Decision Tree,
              Extra Trees, AdaBoost, SVM, XGBoost, CatBoost
Tuning      : Default, GridSearchCV, RandomizedSearchCV
Evaluation  : Train-Test Split (80/20 stratified), K-Fold CV, Stratified K-Fold CV
Metrics     : Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, Training Accuracy
Dataset     : alexnet_features_no_relu.npy (200 x 4096)
Output      : ml_classifiers_results.xlsx

Scaler + PCA live inside the sklearn Pipeline, so they are fitted on the
training fold only (no test-data leakage).

Usage:
  python ml_classifiers_pipeline.py                     # run all 10, rewrite the xlsx
  python ml_classifiers_pipeline.py XGBoost CatBoost    # run only these and merge into the
                                                        # existing xlsx (other rows kept)
Set N_JOBS (env var, default 2) to control parallel workers / memory use.
"""
import os
os.environ['PYTHONWARNINGS'] = 'ignore'   # also silence joblib worker processes
import sys
import numpy as np, pandas as pd, time, warnings
warnings.filterwarnings('ignore')

from scipy.stats import loguniform, randint, uniform
from scipy.special import softmax
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.model_selection import (train_test_split, KFold, StratifiedKFold,
                                     cross_val_score, GridSearchCV, RandomizedSearchCV)
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)
from sklearn.linear_model import LogisticRegression, Perceptron
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import ExtraTreesClassifier, AdaBoostClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier
from catboost import CatBoostClassifier

RS = 42
N_JOBS = int(os.environ.get('N_JOBS', 2))   # -1 = all cores (needs a lot of RAM)

# ── Load ──
script_dir = os.path.dirname(os.path.abspath(__file__))
X = np.load(os.path.join(script_dir, 'alexnet_features_no_relu.npy'))
y = np.load(os.path.join(script_dir, 'alexnet_labels_no_relu.npy'))
le = LabelEncoder(); y_enc = le.fit_transform(y)
n_classes = len(le.classes_)
print(f"Data: {X.shape[0]} samples, {X.shape[1]} features, {n_classes} classes")

# ── Train/Test Split (80/20 stratified) ──
X_train, X_test, y_train, y_test = train_test_split(
    X, y_enc, test_size=0.20, random_state=RS, stratify=y_enc)
print(f"Train: {X_train.shape[0]}  |  Test: {X_test.shape[0]}\n")

# CV schemes
kf    = KFold(n_splits=5, shuffle=True, random_state=RS)              # full data
skf   = StratifiedKFold(n_splits=5, shuffle=True, random_state=RS)    # full data
inner = StratifiedKFold(n_splits=4, shuffle=True, random_state=RS)    # tuning on train (4 samples/class)


class XGBAnyLabels(XGBClassifier):
    """XGBoost requires labels 0..k-1; plain KFold can leave a writer out of a training
    fold, so re-encode the labels seen in fit and map predictions back."""
    def fit(self, X, y, **kw):
        self.labels_, y = np.unique(y, return_inverse=True)
        return super().fit(X, y, **kw)

    def predict(self, X, **kw):
        return self.labels_[super().predict(X, **kw)]


def make_pipe(clf):
    return Pipeline([('scaler', StandardScaler()),
                     ('pca', PCA(n_components=0.95, random_state=RS)),
                     ('clf', clf)])


# ── Classifiers + search spaces (keys prefixed with clf__) ──
classifiers = {
    'Logistic Regression': {
        'model': LogisticRegression(max_iter=5000, random_state=RS),
        'category': 'Linear',
        'grid': {'clf__C': [0.01, 0.1, 1, 10, 100]},
        'rand': {'clf__C': loguniform(1e-3, 1e3)},
    },
    'Perceptron': {
        'model': Perceptron(max_iter=2000, random_state=RS),
        'category': 'Linear',
        'grid': {'clf__penalty': [None, 'l2', 'l1'], 'clf__alpha': [1e-5, 1e-4, 1e-3, 1e-2],
                 'clf__eta0': [0.1, 1.0]},
        'rand': {'clf__penalty': [None, 'l2', 'l1', 'elasticnet'], 'clf__alpha': loguniform(1e-6, 1e-1),
                 'clf__eta0': loguniform(1e-2, 1e1)},
    },
    'LDA': {
        'model': LinearDiscriminantAnalysis(),
        'category': 'Linear (Generative)',
        'grid': [{'clf__solver': ['svd']},
                 {'clf__solver': ['lsqr', 'eigen'], 'clf__shrinkage': [None, 'auto', 0.1, 0.3, 0.5, 0.7, 0.9]}],
        'rand': {'clf__solver': ['lsqr', 'eigen'], 'clf__shrinkage': uniform(0, 1)},
    },
    'KNN': {
        'model': KNeighborsClassifier(),
        'category': 'Instance-Based',
        'grid': {'clf__n_neighbors': [1, 3, 5, 7], 'clf__weights': ['uniform', 'distance'],
                 'clf__metric': ['euclidean', 'manhattan', 'cosine']},
        'rand': {'clf__n_neighbors': randint(1, 12), 'clf__weights': ['uniform', 'distance'],
                 'clf__metric': ['euclidean', 'manhattan', 'cosine']},
    },
    'Decision Tree': {
        'model': DecisionTreeClassifier(random_state=RS),
        'category': 'Tree-Based',
        'grid': {'clf__criterion': ['gini', 'entropy'], 'clf__max_depth': [None, 10, 20],
                 'clf__min_samples_split': [2, 4]},
        'rand': {'clf__criterion': ['gini', 'entropy', 'log_loss'], 'clf__max_depth': [None] + list(range(5, 31)),
                 'clf__min_samples_split': randint(2, 8), 'clf__min_samples_leaf': randint(1, 4)},
    },
    'Extra Trees': {
        'model': ExtraTreesClassifier(random_state=RS, n_jobs=N_JOBS),
        'category': 'Ensemble (Bagging)',
        'grid': {'clf__n_estimators': [200, 500], 'clf__max_features': ['sqrt', 'log2'],
                 'clf__criterion': ['gini', 'entropy']},
        'rand': {'clf__n_estimators': randint(100, 800), 'clf__max_features': ['sqrt', 'log2', None],
                 'clf__criterion': ['gini', 'entropy'], 'clf__min_samples_split': randint(2, 6)},
    },
    'AdaBoost': {
        'model': AdaBoostClassifier(estimator=DecisionTreeClassifier(max_depth=1), random_state=RS),
        'category': 'Ensemble (Boosting)',
        'grid': {'clf__n_estimators': [100, 300], 'clf__learning_rate': [0.1, 0.5, 1.0],
                 'clf__estimator__max_depth': [1, 3]},
        'rand': {'clf__n_estimators': randint(50, 400), 'clf__learning_rate': loguniform(1e-2, 2),
                 'clf__estimator__max_depth': randint(1, 6)},
    },
    'SVM': {
        'model': SVC(probability=True, random_state=RS),
        'category': 'Kernel-Based',
        'grid': [{'clf__kernel': ['linear'], 'clf__C': [0.01, 0.1, 1, 10]},
                 {'clf__kernel': ['rbf'], 'clf__C': [0.1, 1, 10, 100], 'clf__gamma': ['scale', 1e-3, 1e-2]}],
        'rand': {'clf__kernel': ['linear', 'rbf', 'poly'], 'clf__C': loguniform(1e-2, 1e3),
                 'clf__gamma': loguniform(1e-4, 1e-1), 'clf__degree': randint(2, 4)},
    },
    # Boosters run single-threaded; the searches/CV parallelise across folds instead.
    # min_child_weight matters here: with 40 classes and ~3 samples/class the softmax
    # hessians are tiny, so the default (1) blocks most splits.
    'XGBoost': {
        'model': XGBAnyLabels(objective='multi:softprob', tree_method='hist', eval_metric='mlogloss',
                               n_jobs=1, random_state=RS, verbosity=0),
        'category': 'Ensemble (Gradient Boosting)',
        'grid': {'clf__n_estimators': [100, 300], 'clf__learning_rate': [0.1, 0.3],
                 'clf__max_depth': [3, 6], 'clf__min_child_weight': [0.01, 1]},
        'rand': {'clf__n_estimators': randint(100, 500), 'clf__learning_rate': loguniform(1e-2, 0.5),
                 'clf__max_depth': randint(2, 8), 'clf__min_child_weight': loguniform(1e-3, 1),
                 'clf__subsample': uniform(0.6, 0.4), 'clf__colsample_bytree': uniform(0.5, 0.5)},
    },
    'CatBoost': {
        'model': CatBoostClassifier(loss_function='MultiClass', random_seed=RS, thread_count=1,
                                    verbose=0, allow_writing_files=False),
        'category': 'Ensemble (Gradient Boosting)',
        'grid': {'clf__iterations': [200, 500], 'clf__learning_rate': [0.05, 0.1],
                 'clf__depth': [4, 6]},
        'rand': {'clf__iterations': randint(100, 600), 'clf__learning_rate': loguniform(1e-2, 0.3),
                 'clf__depth': randint(3, 8), 'clf__l2_leaf_reg': loguniform(1, 10)},
    },
}
N_ITER = 20

# ── Optional: run only the classifiers named on the command line, merge with existing xlsx ──
out = os.path.join(script_dir, 'ml_classifiers_results.xlsx')
only = sys.argv[1:]
unknown = [n for n in only if n not in classifiers]
if unknown:
    sys.exit(f"Unknown classifier(s): {unknown}. Choose from: {list(classifiers)}")
prev_df, prev_logs, prev_cms = pd.DataFrame(), pd.DataFrame(), {}
if only:
    old = pd.read_excel(out, sheet_name=None, keep_default_na=False, na_values=[''])
    prev_df = old['All Results'][~old['All Results']['Classifier Name'].isin(only)]
    prev_logs = old['Search Logs'][~old['Search Logs']['Classifier'].isin(only)]
    prev_cms = {sn[5:]: sh.iloc[:, 1:].to_numpy() for sn, sh in old.items()
                if sn.startswith('CM - ') and sn[5:] not in only}
    print(f"Running only {only}; keeping {prev_df['Classifier Name'].nunique()} classifiers from {out}\n")
to_run = {n: classifiers[n] for n in (only or classifiers)}


def scores_for_auc(model, X_):
    """Class probabilities; softmax of decision_function for models without predict_proba."""
    if hasattr(model, 'predict_proba'):
        try:
            return model.predict_proba(X_)
        except Exception:
            pass
    return softmax(model.decision_function(X_), axis=1)


def fmt_params(p):
    return ', '.join(f"{k.replace('clf__', '')}={round(v, 5) if isinstance(v, float) else v}"
                     for k, v in sorted(p.items())) if p else 'default'


results, conf_mats, search_logs = [], {}, []

for name, cfg in to_run.items():
    print(f"========== {name} ==========")
    base = make_pipe(cfg['model'])
    variants = {}

    # Default
    t0 = time.time(); m = clone(base).fit(X_train, y_train)
    variants['Default'] = (m, {}, np.nan, time.time() - t0)

    # Grid Search
    t0 = time.time()
    gs = GridSearchCV(clone(base), cfg['grid'], cv=inner, scoring='accuracy', n_jobs=N_JOBS)
    gs.fit(X_train, y_train)
    variants['Grid Search'] = (gs.best_estimator_, gs.best_params_, gs.best_score_, time.time() - t0)

    # Random Search
    t0 = time.time()
    rs = RandomizedSearchCV(clone(base), cfg['rand'], n_iter=N_ITER, cv=inner, scoring='accuracy',
                            n_jobs=N_JOBS, random_state=RS)
    rs.fit(X_train, y_train)
    variants['Random Search'] = (rs.best_estimator_, rs.best_params_, rs.best_score_, time.time() - t0)

    for sname, search in [('Grid Search', gs), ('Random Search', rs)]:
        cvr = pd.DataFrame(search.cv_results_)
        for _, r in cvr.iterrows():
            search_logs.append({'Classifier': name, 'Search': sname, 'Params': fmt_params(r['params']),
                                'Mean CV Acc': round(r['mean_test_score'], 4),
                                'Std CV Acc': round(r['std_test_score'], 4), 'Rank': r['rank_test_score']})

    for tuning, (m, params, inner_score, t_fit) in variants.items():
        ytr_p, yte_p = m.predict(X_train).ravel(), m.predict(X_test).ravel()   # CatBoost returns (n, 1)
        tr_acc, te_acc = accuracy_score(y_train, ytr_p), accuracy_score(y_test, yte_p)
        prec = precision_score(y_test, yte_p, average='macro', zero_division=0)
        rec  = recall_score(y_test, yte_p, average='macro', zero_division=0)
        f1   = f1_score(y_test, yte_p, average='macro', zero_division=0)
        try:
            roc = roc_auc_score(y_test, scores_for_auc(m, X_test), multi_class='ovr',
                                average='macro', labels=np.arange(n_classes))
        except Exception:
            roc = np.nan
        cm = confusion_matrix(y_test, yte_p, labels=np.arange(n_classes))
        conf_mats[(name, tuning)] = cm

        final = make_pipe(clone(m.named_steps['clf']))   # same hyperparams, fresh pipeline
        kcv = cross_val_score(final, X, y_enc, cv=kf, scoring='accuracy', n_jobs=N_JOBS)
        scv = cross_val_score(final, X, y_enc, cv=skf, scoring='accuracy', n_jobs=N_JOBS)
        gap = tr_acc - te_acc

        print(f"  [{tuning:13s}] Train {tr_acc:.4f} | Test {te_acc:.4f} | F1 {f1:.4f} | "
              f"AUC {roc:.4f} | KFold {kcv.mean():.4f} | SKFold {scv.mean():.4f}")

        results.append({
            'Classifier Name': name,
            'Category': cfg['category'],
            'Tuning': tuning,
            'Best Hyperparameters': fmt_params(params),
            'Inner CV Acc (Search)': round(inner_score, 4) if not np.isnan(inner_score) else 'N/A',
            'Training Accuracy *': round(tr_acc, 4),
            'Training Error': round(1 - tr_acc, 4),
            'Test Accuracy': round(te_acc, 4),
            'Test Error': round(1 - te_acc, 4),
            'Precision (Macro)': round(prec, 4),
            'Recall (Macro)': round(rec, 4),
            'F1-Score (Macro)': round(f1, 4),
            'ROC-AUC (Macro OvR)': round(roc, 4) if not np.isnan(roc) else 'N/A',
            'Confusion Matrix (Correct/Total)': f"{np.trace(cm)}/{cm.sum()}",
            'K-Fold CV (5)': f"{kcv.mean():.4f} +/- {kcv.std():.4f}",
            'K-Fold Mean': round(kcv.mean(), 4),
            'Stratified K-Fold CV (5) *': f"{scv.mean():.4f} +/- {scv.std():.4f}",
            'Stratified K-Fold Mean': round(scv.mean(), 4),
            'Stratified K-Fold Std': round(scv.std(), 4),
            'Train-Test Gap': round(gap, 4),
            'Overfitting Risk': 'HIGH' if gap > 0.20 else ('MODERATE' if gap > 0.10 else 'LOW'),
            'Fit/Search Time (sec)': round(t_fit, 2),
        })
    print()

df = pd.concat([prev_df, pd.DataFrame(results)], ignore_index=True)

# Best variant per classifier (by Stratified K-Fold mean, then test accuracy)
rank_cols = ['Stratified K-Fold Mean', 'Test Accuracy']
best = (df.sort_values(rank_cols, ascending=False)
          .groupby('Classifier Name', sort=False).head(1)
          .sort_values(rank_cols, ascending=False)   # groupby.head keeps original row order
          .reset_index(drop=True))
best.insert(0, 'Rank', range(1, len(best) + 1))

print("========== Ranking (best variant per classifier, by Stratified K-Fold) ==========")
print(best[['Rank', 'Classifier Name', 'Tuning', 'Test Accuracy', 'F1-Score (Macro)',
            'ROC-AUC (Macro OvR)', 'Stratified K-Fold CV (5) *']].to_string(index=False))

# ── Save Excel ──
with pd.ExcelWriter(out, engine='openpyxl') as w:
    best.to_excel(w, sheet_name='Best per Classifier', index=False)
    df.to_excel(w, sheet_name='All Results', index=False)
    for metric in ['Test Accuracy', 'F1-Score (Macro)', 'Stratified K-Fold Mean']:
        df.pivot(index='Classifier Name', columns='Tuning', values=metric) \
          .reindex(list(classifiers))[['Default', 'Grid Search', 'Random Search']] \
          .to_excel(w, sheet_name=f"Tuning - {metric[:18]}")
    pd.concat([prev_logs, pd.DataFrame(search_logs)], ignore_index=True).to_excel(w, sheet_name='Search Logs', index=False)
    for _, r in best.iterrows():
        cm = conf_mats.get((r['Classifier Name'], r['Tuning']), prev_cms.get(r['Classifier Name']))
        pd.DataFrame(cm, index=[f"T:{c}" for c in le.classes_], columns=[f"P:{c}" for c in le.classes_]) \
          .to_excel(w, sheet_name=f"CM - {r['Classifier Name']}"[:31])
    pd.DataFrame({
        'Property': ['Feature File', 'Label File', 'Total Samples', 'Original Dims',
                     'PCA Variance', 'Num Classes', 'Samples/Class',
                     'Train Size', 'Test Size', 'Split Ratio', 'Stratified Split',
                     'K-Fold CV', 'Stratified K-Fold CV', 'Tuning Inner CV',
                     'Random Search Iterations', 'Scaler', 'Leakage Control', 'Random State'],
        'Value': ['alexnet_features_no_relu.npy', 'alexnet_labels_no_relu.npy',
                  X.shape[0], X.shape[1], '95% (fitted per fold)', n_classes,
                  X.shape[0] // n_classes, X_train.shape[0], X_test.shape[0],
                  '80:20', 'Yes', '5-Fold (shuffled)', '5-Fold (shuffled)',
                  'Stratified 4-Fold on training set', N_ITER, 'StandardScaler',
                  'Scaler+PCA inside Pipeline', RS]
    }).to_excel(w, sheet_name='Dataset Info', index=False)
    pd.DataFrame({'Encoded': range(n_classes), 'Original': le.classes_}) \
      .to_excel(w, sheet_name='Class Labels', index=False)
    for sn in w.sheets:
        ws = w.sheets[sn]
        for c in ws.columns:
            ws.column_dimensions[c[0].column_letter].width = min(max(len(str(x.value or '')) for x in c) + 3, 50)

print(f"\n[DONE] Saved: {out}")
