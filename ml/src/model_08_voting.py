"""
model_08_voting.py  —  Soft Voting Ensemble
RF + XGB + LightGBM + SVM  — soft vote on probabilities.
Each base model wrapped in its own SMOTE pipeline.
"""
import numpy as np
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
import xgboost as xgb
import lightgbm as lgb

try:
    import torch
    _DEVICE_XGB = 'cuda' if torch.cuda.is_available() else 'cpu'
    _DEVICE_LGB = 'gpu'  if torch.cuda.is_available() else 'cpu'
except ImportError:
    _DEVICE_XGB = 'cpu'
    _DEVICE_LGB = 'cpu'

from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE


def build_pipeline():
    rf_pipe = ImbPipeline([
        ('sc', StandardScaler()),
        ('sm', SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf', RandomForestClassifier(n_estimators=300, class_weight='balanced_subsample',
                                        random_state=RANDOM_STATE, n_jobs=-1)),
    ])
    xgb_pipe = ImbPipeline([
        ('sc', StandardScaler()),
        ('sm', SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf', xgb.XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.05,
                                    scale_pos_weight=20, eval_metric='logloss',
                                    device=_DEVICE_XGB, random_state=RANDOM_STATE, n_jobs=-1)),
    ])
    lgb_pipe = ImbPipeline([
        ('sc', StandardScaler()),
        ('sm', SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf', lgb.LGBMClassifier(n_estimators=300, is_unbalance=True,
                                     device=_DEVICE_LGB, random_state=RANDOM_STATE,
                                     n_jobs=-1, verbose=-1)),
    ])
    svm_pipe = ImbPipeline([
        ('sc', StandardScaler()),
        ('sm', SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf', SVC(kernel='rbf', C=10, gamma='scale', class_weight='balanced',
                    probability=True, random_state=RANDOM_STATE)),
    ])

    voter = VotingClassifier(
        estimators=[('rf', rf_pipe), ('xgb', xgb_pipe), ('lgb', lgb_pipe), ('svm', svm_pipe)],
        voting='soft',
        n_jobs=1,   # pipelines already use n_jobs=-1 internally
    )
    return Pipeline([
        ('scaler', StandardScaler()),
        ('vote',   voter),
    ])


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 08 — Soft Voting (RF + XGB + LGB + SVM)")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="Soft Voting Ensemble")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="Voting (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
