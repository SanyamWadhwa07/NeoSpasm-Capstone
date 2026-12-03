import json
import sys
import time
import warnings

import joblib
import numpy as np
import torch

from config import CONFIG, output_file
from eeg.windows import load_datasets
from evaluation.cv import eval_cv
from models.registry import MODELS, artifact_path, is_sklearn, load_module
from models.torch_common import seed_everything


def timed_cv(name, run_cv, results):
    print(f"\n{'#' * 60}")
    print(f"#  {name}")
    print(f"{'#' * 60}")
    started = time.time()
    try:
        scores = run_cv()
        elapsed = time.time() - started
        results[name] = {**scores, "time": elapsed, "error": None}
        print(f"  Done in {elapsed:.1f}s  |  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
    except Exception as error:
        elapsed = time.time() - started
        results[name] = {"acc": 0, "f1": 0, "roc": 0, "time": elapsed, "error": str(error)}
        print(f"  ERROR: {error}")


def run_sklearn(entry, module, X, y, groups, results):
    name = entry["name"]
    timed_cv(name, lambda: eval_cv(module.build_pipeline(y), X, y, groups, name), results)
    if results[name]["error"] is None:
        path = artifact_path(entry)
        print(f"  Saving {name} -> {path}")
        joblib.dump(module.build_pipeline(y).fit(X, y), path)


def run_torch(entry, module, X, y, groups, results):
    name = entry["name"]
    seed_everything()
    timed_cv(name, lambda: module.cross_validate(X, y, groups, name), results)
    if results[name]["error"] is None:
        path = artifact_path(entry)
        print(f"  Saving {name} -> {path}")
        torch.save(module.train_final(X, y), path)


def print_comparison(results):
    print("\n\n" + "=" * 70)
    print(f"  FINAL MODEL COMPARISON  ({CONFIG['cv']['n_splits']}-fold StratifiedGroupKFold, no temporal leakage)")
    print("=" * 70)
    print(f"  {'Model':<28} {'Accuracy':>10} {'F1-Score':>10} {'ROC-AUC':>10} {'Time':>8}")
    print("  " + "-" * 66)
    best_f1 = max((scores["f1"] for scores in results.values()), default=0)
    for name, scores in results.items():
        if scores["error"]:
            print(f"  {name:<28}  ERROR: {scores['error'][:40]}")
        else:
            marker = " <<" if scores["f1"] == best_f1 else ""
            print(f"  {name:<28} {scores['acc']:>10.4f} {scores['f1']:>10.4f} {scores['roc']:>10.4f} "
                  f"{scores['time']:>7.0f}s{marker}")


def json_safe(value):
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    return str(value)


def export_cv_summary(results):
    path = output_file("cv_summary")
    summary = {name: {k: v for k, v in scores.items() if k not in ("time", "error")}
               for name, scores in results.items() if not scores["error"]}
    with open(path, "w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, indent=2, default=json_safe)
    print(f"\n  CV summary written -> {path}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore")

    datasets = load_datasets()
    results = {}
    for entry in MODELS:
        X, y, groups = datasets[entry["input"]]
        run = run_sklearn if is_sklearn(entry) else run_torch
        run(entry, load_module(entry), X, y, groups, results)

    print_comparison(results)
    export_cv_summary(results)

    print("=" * 70)
    best_name = max(results, key=lambda name: results[name]["f1"] if not results[name]["error"] else 0)
    best = results[best_name]
    print(f"\n  Best by F1: {best_name}")
    print(f"  Acc={best['acc']:.4f}  F1={best['f1']:.4f}  AUC={best['roc']:.4f}")
    print("=" * 70)


if __name__ == "__main__":
    main()
