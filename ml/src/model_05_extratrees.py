"""
model_05_extratrees.py  —  Extra Trees Classifier
More randomised splits than RF → lower variance; good for EEG.
"""
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.preprocessing import StandardScaler
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
from preprocessing import load_dataset_features, eval_cv, print_report, RANDOM_STATE


def build_pipeline():
    clf = ExtraTreesClassifier(
        n_estimators=500,
        max_depth=None,
        min_samples_leaf=1,
        class_weight='balanced_subsample',
        bootstrap=True,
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
    print("  Model 05 — Extra Trees")
    print("=" * 60)

    X, y, groups = load_dataset_features()
    pipe = build_pipeline()
    scores = eval_cv(pipe, X, y, groups, label="Extra Trees")

    pipe.fit(X, y)
    y_pred = pipe.predict(X)
    y_prob = pipe.predict_proba(X)[:, 1]
    print_report(y, y_pred, y_prob, label="Extra Trees (in-sample)")

    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
