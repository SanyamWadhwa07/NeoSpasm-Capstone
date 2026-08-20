"""
model_02_xgb.py  —  XGBoost
scale_pos_weight handles class imbalance; SMOTE also applied inside CV.
GPU acceleration via device='cuda' when available.
"""
import numpy as np
import xgboost as xgb
from sklearn.preprocessing import StandardScaler
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE

def _pos_weight(y):
    n_neg = int((y == 0).sum())
    n_pos = int((y == 1).sum())
    return n_neg / max(n_pos, 1)


def build_pipeline(y=None, scale_pos_weight=None):
    spw = scale_pos_weight if scale_pos_weight is not None else 20.0

    try:
        import torch
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
    except ImportError:
        device = 'cpu'

    clf = xgb.XGBClassifier(
        n_estimators=500,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        gamma=1,
        scale_pos_weight=spw,
        eval_metric='logloss',
        use_label_encoder=False,
        random_state=RANDOM_STATE,
        device=device,
        n_jobs=-1,
    )
    return ImbPipeline([
        ('scaler', StandardScaler()),
        ('smote',  SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',    clf),
    ])


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 02 — XGBoost")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    spw = _pos_weight(y)
    print(f"  scale_pos_weight = {spw:.1f}")

    pipe = build_pipeline(y, spw)
    scores = eval_cv(pipe, X, y, groups, label="XGBoost")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="XGBoost (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
