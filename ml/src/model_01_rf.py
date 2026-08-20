"""
model_01_rf.py  —  Random Forest (improved)
Tuned: n_estimators=500, max_depth=None, class_weight='balanced_subsample'
SMOTE inside CV fold, StratifiedGroupKFold by 60-second blocks.
"""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE, make_cv

def build_pipeline():
    clf = RandomForestClassifier(
        n_estimators=500,
        max_depth=None,
        min_samples_leaf=2,
        class_weight='balanced_subsample',
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    return ImbPipeline([
        ('scaler', StandardScaler()),
        ('smote',  SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',    clf),
    ])


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 01 — Random Forest (Improved)")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="Random Forest")

    # Final fit for in-sample report
    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="Random Forest (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
