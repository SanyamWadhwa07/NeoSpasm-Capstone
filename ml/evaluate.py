import json
import sys
import warnings

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, classification_report, confusion_matrix,
    f1_score, precision_score, recall_score, roc_auc_score,
)

from config import CONFIG, model_params, output_file
from eeg.features import CROSS_CHANNEL_NAMES, PER_CHANNEL_NAMES
from eeg.recording import EEG_CHANNELS, RECORDING
from eeg.windows import load_datasets
from evaluation.cv import predict_labels
from models.registry import MODELS, saved_probabilities

N_SPLITS = CONFIG["cv"]["n_splits"]
CLASS_NAMES = CONFIG["class_names"]


def threshold_metrics(y_true, y_prob):
    y_pred = predict_labels(y_prob)
    has_positives = y_true.sum() > 0
    return dict(
        acc=accuracy_score(y_true, y_pred),
        prec=precision_score(y_true, y_pred, zero_division=0),
        rec=recall_score(y_true, y_pred, zero_division=0),
        f1=f1_score(y_true, y_pred, zero_division=0),
        auc=roc_auc_score(y_true, y_prob) if has_positives else 0.0,
        ap=average_precision_score(y_true, y_prob) if has_positives else 0.0,
        cm=confusion_matrix(y_true, y_pred),
        report=classification_report(y_true, y_pred, target_names=CLASS_NAMES, zero_division=0),
    )


def load_cv_results():
    path = output_file("cv_summary")
    if not path.exists():
        raise SystemExit(f"'{path}' not found. Run `python run_all.py` first: it performs the "
                         f"cross-validation and writes this file.")
    with open(path, encoding="utf-8") as summary_file:
        return json.load(summary_file)


def confusion_table(cm):
    tn, fp, fn, tp = cm.ravel()
    return (f"| | Pred {CLASS_NAMES[0]} | Pred {CLASS_NAMES[1]} |\n"
            f"|---|---|---|\n"
            f"| **True {CLASS_NAMES[0]}** | {tn} | {fp} |\n"
            f"| **True {CLASS_NAMES[1]}** | {fn} | {tp} |")


def mean_std(cv, metric):
    return f"{cv[metric]:.4f} ± {cv[f'{metric}_std']:.4f}"


def header_lines(y):
    total, n_spasm = len(y), int(y.sum())
    windows = CONFIG["windows"]
    band = CONFIG["filters"]["eeg_bandpass"]
    duration_min = ((total - 1) * windows["step_sec"] + windows["window_sec"]) / 60
    dead = ", ".join(RECORDING["dead_curves"].values())
    n_ecg = len(CONFIG["ecg"]["feature_names"])
    n_per_channel = len(PER_CHANNEL_NAMES) * len(EEG_CHANNELS)
    n_features = n_per_channel + len(CROSS_CHANNEL_NAMES) + n_ecg
    return [
        "# Results — West Syndrome EEG Spasm Detection",
        "",
        f"> Full dataset: {total} windows, {n_spasm} spasm [{100 * n_spasm / total:.1f}%], "
        f"{total - n_spasm} non-spasm [{100 * (total - n_spasm) / total:.1f}%]. "
        f"Single {duration_min:.1f}-minute recording, single infant patient.",
        "",
        "**These two tables are deliberately never merged into one row.**",
        f"- **Cross-validation** = held-out generalization estimate, computed by `run_all.py` via "
        f"{N_SPLITS}-fold `StratifiedGroupKFold` over {windows['group_sec']} s blocks.",
        "- **In-sample** = the same final model evaluated on the data it was trained on. "
        "This is a memorization ceiling, not a generalization estimate, reported only for reference.",
        "",
        "Because this is a single patient / single recording, even the CV numbers only show "
        "consistency *within this one recording*, not generalization to a different infant.",
        "",
        "### Pipeline",
        "",
        f"- **{len(EEG_CHANNELS)} EEG channels** (`{' '.join(EEG_CHANNELS)}`); dead electrodes excluded: **{dead}**.",
        f"- **ECG lead** (curve {RECORDING['ecg_curve']}) processed separately into {n_ecg} cardiac features; "
        f"context windows are clipped to the {windows['group_sec']} s CV block so they cannot leak across folds.",
        f"- **{n_features} features** = {n_per_channel} per-channel EEG + {len(CROSS_CHANNEL_NAMES)} "
        f"cross-channel + {n_ecg} cardiac.",
        f"- Bandpass **{band['low_hz']:g}–{band['high_hz']:g} Hz**; common average reference over scalp electrodes only.",
        "",
    ]


def cv_table_lines(cv_results):
    lines = [
        "## Cross-Validation Results (held-out, StratifiedGroupKFold)",
        "",
        "| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Folds w/ positives |",
        "|---|---|---|---|---|---|---|",
    ]
    for entry in MODELS:
        cv = cv_results[entry["name"]]
        lines.append(f"| {entry['name']} | {mean_std(cv, 'acc')} | {mean_std(cv, 'prec')} | {mean_std(cv, 'rec')} | "
                     f"{mean_std(cv, 'f1')} | {mean_std(cv, 'roc')} | {cv['n_folds_with_positives']}/{N_SPLITS} |")
    lines += ["", "### Best Models (by CV score)", "", "| Metric | Best Model | Score |", "|---|---|---|"]
    for label, metric in (("F1-Score", "f1"), ("ROC-AUC", "roc"), ("Accuracy", "acc")):
        best = max((entry["name"] for entry in MODELS), key=lambda name: cv_results[name][metric])
        lines.append(f"| {label} (CV) | **{best}** | {cv_results[best][metric]:.4f} |")
    return lines + [""]


def in_sample_table_lines(in_sample):
    lines = [
        "## In-Sample Results (upper bound / memorization ceiling — NOT a generalization estimate)",
        "",
        "| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |",
        "|---|---|---|---|---|---|",
    ]
    for name, m in in_sample.items():
        lines.append(f"| {name} | {m['acc']:.4f} | {m['prec']:.4f} | {m['rec']:.4f} | {m['f1']:.4f} | {m['auc']:.4f} |")
    return lines + ["", "---", "", "## Per-Model Detail", ""]


def model_detail_lines(entry, cv, m):
    lines = [
        f"### {entry['name']}",
        "",
        f"**Type:** {entry['type']} | **Input:** {CONFIG['inputs'][entry['input']]}",
        "",
        entry["description"],
        "",
        f"#### Cross-Validation ({N_SPLITS}-fold StratifiedGroupKFold)",
        "",
        "| Metric | Mean | Std |",
        "|---|---|---|",
    ]
    for label, metric in (("Accuracy", "acc"), ("Precision", "prec"), ("Recall", "rec"),
                          ("F1-Score", "f1"), ("ROC-AUC", "roc")):
        lines.append(f"| {label} | {cv[metric]:.4f} | {cv[f'{metric}_std']:.4f} |")
    lines += [
        "",
        f"#### Fold-by-Fold Breakdown ({cv['n_folds_with_positives']}/{N_SPLITS} folds had >=1 positive test window)",
        "",
        "| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |",
        "|---|---|---|---|---|---|",
    ]
    for r in cv["folds"]:
        auc_text = "NA (0 positives)" if (isinstance(r["roc"], str) or r["roc"] != r["roc"]) else f"{r['roc']:.4f}"
        lines.append(f"| {r['fold']} | {r['n_test']} | {r['n_pos_test']} | {r['acc']:.4f} | {r['f1']:.4f} | {auc_text} |")
    return lines + [
        "",
        "#### In-Sample Classification Report (final model, full dataset — memorization ceiling)",
        "",
        f"**Accuracy:** {m['acc']:.4f} | **Precision:** {m['prec']:.4f} | **Recall:** {m['rec']:.4f} | "
        f"**F1:** {m['f1']:.4f} | **ROC-AUC:** {m['auc']:.4f} | **Avg Precision:** {m['ap']:.4f}",
        "",
        "```",
        m["report"].strip(),
        "```",
        "",
        "#### Confusion Matrix (in-sample)",
        "",
        confusion_table(m["cm"]),
        "",
        "---",
        "",
    ]


def imbalance_lines(y, groups):
    total, n_spasm = len(y), int(y.sum())
    n_groups = len(np.unique(groups))
    n_positive_groups = len(np.unique(groups[y == 1]))
    focal = CONFIG["deep_learning"]["focal_loss"]
    moe_copies = model_params("moe")["training"]["spasm_copies"]
    return [
        "## Class Imbalance & Group Structure Notes",
        "",
        f"- Dataset: {total} windows, **{n_spasm} spasm** ({100 * n_spasm / total:.1f}%) / "
        f"**{total - n_spasm} non-spasm** ({100 * (total - n_spasm) / total:.1f}%)",
        f"- Imbalance ratio: ~1 : {(total - n_spasm) / max(n_spasm, 1):.0f}",
        f"- Groups = {CONFIG['windows']['group_sec']}-second blocks of the single recording. Only "
        f"{n_positive_groups} of the {n_groups} blocks contain any spasm window. StratifiedGroupKFold spreads "
        f"those blocks across the {N_SPLITS} folds as evenly as it can; see the 'Folds w/ positives' column above "
        f"for how each model's CV run split out.",
        "",
        "| Model type | Imbalance strategy |",
        "|---|---|",
        "| sklearn | SMOTE inside each CV fold, plus class weighting where the model supports it |",
        f"| PyTorch, raw EEG input | Focal Loss (α={focal['alpha']}, γ={focal['gamma']}) + "
        f"WeightedRandomSampler + spasm-window augmentation (noise, scale, shift), fold-safe channel scaling |",
        f"| PyTorch, feature input (MoE) | Focal Loss + WeightedRandomSampler + feature-space noise augmentation (×{moe_copies} spasm copies) |",
        "",
    ]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore")

    datasets = load_datasets()
    cv_results = load_cv_results()

    in_sample = {}
    for entry in MODELS:
        print(f"[{entry['name']}] in-sample evaluation ...")
        X, y, _ = datasets[entry["input"]]
        in_sample[entry["name"]] = threshold_metrics(y, saved_probabilities(entry, X))

    _, y, groups = datasets["features"]
    lines = header_lines(y) + cv_table_lines(cv_results) + in_sample_table_lines(in_sample)
    for entry in MODELS:
        lines += model_detail_lines(entry, cv_results[entry["name"]], in_sample[entry["name"]])
    lines += imbalance_lines(y, groups)

    report_path = output_file("report")
    with open(report_path, "w", encoding="utf-8") as report_file:
        report_file.write("\n".join(lines))

    print(f"\nSaved -> {report_path}")
    print(f"\nQuick CV summary (from {output_file('cv_summary')}):")
    print(f"{'Model':<28} {'CV F1':>8} {'CV AUC':>8} {'Pos folds':>10}")
    print("-" * 58)
    for entry in MODELS:
        cv = cv_results[entry["name"]]
        print(f"  {entry['name']:<26} {cv['f1']:.4f} {cv['roc']:.4f} {cv['n_folds_with_positives']}/{N_SPLITS}")


if __name__ == "__main__":
    main()
