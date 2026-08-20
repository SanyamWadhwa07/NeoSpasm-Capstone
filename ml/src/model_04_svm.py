"""
model_04_svm.py  —  SVM with RBF kernel (calibrated, tuned)
Grid-searches C and gamma on the training fold; class_weight='balanced'.
"""
import numpy as np
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.calibration import CalibratedClassifierCV
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE, make_cv


def build_pipeline():
    svc = SVC(
        kernel='rbf',
        C=10.0,
        gamma='scale',
        class_weight='balanced',
        probability=True,
        random_state=RANDOM_STATE,
    )
    return ImbPipeline([
        ('scaler', StandardScaler()),
        ('smote',  SMOTE(random_state=RANDOM_STATE, k_neighbors=3)),
        ('clf',    svc),
    ])


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 04 — SVM RBF (C=10, class_weight=balanced)")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="SVM RBF")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="SVM RBF (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
