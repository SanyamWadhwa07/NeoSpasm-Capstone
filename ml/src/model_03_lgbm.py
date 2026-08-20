"""
model_03_lgbm.py  —  LightGBM
is_unbalance + SMOTE inside CV. GPU device when available.
"""
import numpy as np
import lightgbm as lgb
from sklearn.preprocessing import StandardScaler
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE


def build_pipeline():
    try:
        import torch
        device = 'gpu' if torch.cuda.is_available() else 'cpu'
    except ImportError:
        device = 'cpu'

    clf = lgb.LGBMClassifier(
        n_estimators=500,
        max_depth=8,
        num_leaves=63,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_samples=5,
        is_unbalance=True,
        device=device,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbose=-1,
    )
    return ImbPipeline([
        ('scaler', StandardScaler()),
        ('smote',  SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',    clf),
    ])


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 03 — LightGBM")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="LightGBM")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="LightGBM (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
