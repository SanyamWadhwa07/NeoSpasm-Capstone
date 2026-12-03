import numpy as np
from sklearn.base import clone
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from config import CONFIG

CV = CONFIG["cv"]
METRICS = ("acc", "prec", "rec", "f1", "roc")


def make_cv():
    return StratifiedGroupKFold(n_splits=CV["n_splits"], shuffle=CV["shuffle"],
                                random_state=CONFIG["random_state"])


def predict_labels(prob):
    return (prob >= CV["decision_threshold"]).astype(int)


def fold_metrics(fold, y_true, prob):
    pred = predict_labels(prob)
    n_pos = int(y_true.sum())
    return dict(
        fold=fold, n_test=int(len(y_true)), n_pos_test=n_pos,
        acc=float(accuracy_score(y_true, pred)),
        prec=float(precision_score(y_true, pred, zero_division=0)),
        rec=float(recall_score(y_true, pred, zero_division=0)),
        f1=float(f1_score(y_true, pred, zero_division=0)),
        roc=float(roc_auc_score(y_true, prob)) if n_pos > 0 else float("nan"),
    )


def summarize_folds(fold_rows, label):
    def finite(metric):
        return [r[metric] for r in fold_rows if not (isinstance(r[metric], float) and np.isnan(r[metric]))]

    summary = {}
    for metric in METRICS:
        values = finite(metric)
        summary[metric] = float(np.mean(values)) if values else 0.0
        summary[f"{metric}_std"] = float(np.std(values)) if values else 0.0
    summary["folds"] = fold_rows
    n_pos_folds = sum(1 for r in fold_rows if r["n_pos_test"] > 0)
    summary["n_folds_with_positives"] = n_pos_folds

    print(f"\n{'-' * 50}")
    print(f"  {label}")
    for r in fold_rows:
        auc_text = "NA (no positives)" if np.isnan(r["roc"]) else f"{r['roc']:.4f}"
        print(f"    Fold {r['fold']}  n_test={r['n_test']:4d}  n_pos={r['n_pos_test']:3d}  "
              f"Acc={r['acc']:.4f}  F1={r['f1']:.4f}  AUC={auc_text}")
    print(f"  Accuracy : {summary['acc']:.4f} ± {summary['acc_std']:.4f}")
    print(f"  Precision: {summary['prec']:.4f} ± {summary['prec_std']:.4f}")
    print(f"  Recall   : {summary['rec']:.4f} ± {summary['rec_std']:.4f}")
    print(f"  F1-Score : {summary['f1']:.4f} ± {summary['f1_std']:.4f}")
    print(f"  ROC-AUC  : {summary['roc']:.4f} ± {summary['roc_std']:.4f}  "
          f"({n_pos_folds}/{CV['n_splits']} folds had >=1 positive test example)")
    return summary


def eval_cv(pipeline, X, y, groups, label):
    fold_rows = []
    for fold, (train_idx, val_idx) in enumerate(make_cv().split(X, y, groups), start=1):
        fitted = clone(pipeline).fit(X[train_idx], y[train_idx])
        fold_rows.append(fold_metrics(fold, y[val_idx], fitted.predict_proba(X[val_idx])[:, 1]))
    return summarize_folds(fold_rows, label)
