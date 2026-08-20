"""
model_07_stacking.py  —  Stacking Ensemble
Base learners: RF + XGB + ExtraTrees
Meta-learner: Logistic Regression with calibration
SMOTE applied at the base-learner level inside CV.
"""
import numpy as np
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
import xgboost as xgb
try:
    import torch
    _DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
except ImportError:
    _DEVICE = 'cpu'

from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE


def _smote_rf():
    return ImbPipeline([
        ('sc',    StandardScaler()),
        ('sm',    SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',   RandomForestClassifier(n_estimators=300, class_weight='balanced_subsample',
                                          random_state=RANDOM_STATE, n_jobs=-1)),
    ])

def _smote_xgb():
    return ImbPipeline([
        ('sc',    StandardScaler()),
        ('sm',    SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',   xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.05,
                                     scale_pos_weight=20, eval_metric='logloss',
                                     device=_DEVICE, random_state=RANDOM_STATE, n_jobs=-1)),
    ])

def _smote_et():
    return ImbPipeline([
        ('sc',    StandardScaler()),
        ('sm',    SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',   ExtraTreesClassifier(n_estimators=300, class_weight='balanced_subsample',
                                        random_state=RANDOM_STATE, n_jobs=-1)),
    ])


def build_pipeline():
    estimators = [
        ('rf',  _smote_rf()),
        ('xgb', _smote_xgb()),
        ('et',  _smote_et()),
    ]
    meta = LogisticRegression(C=1.0, class_weight='balanced', max_iter=500,
                               random_state=RANDOM_STATE)
    stack = StackingClassifier(
        estimators=estimators,
        final_estimator=meta,
        cv=3,
        passthrough=False,
        n_jobs=-1,
    )
    # No outer scaler: each base learner pipeline already scales internally
    return stack


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 07 — Stacking (RF + XGB + ET → LR)")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="Stacking Ensemble")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="Stacking (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
