import json
import math
import sys
import warnings

import matplotlib

matplotlib.use("Agg")

import joblib
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from scipy import signal
from sklearn.metrics import auc, confusion_matrix, roc_curve

from config import CONFIG, model_entry, output_dir, output_file
from eeg.features import BANDS, FEATURE_NAMES, SPECTRAL, in_range
from eeg.recording import EEG_CHANNELS, FS
from eeg.windows import load_datasets
from evaluation.cv import predict_labels
from models.registry import MODELS, artifact_path, saved_probabilities

VISUALISE = CONFIG["visualise"]
PALETTE = VISUALISE["palette"]
WINDOWS = CONFIG["windows"]
THRESHOLD = CONFIG["cv"]["decision_threshold"]
CLASS_NAMES = CONFIG["class_names"]
SHORT_NAMES = [entry["short_name"] for entry in MODELS]


def new_figure(name, **kwargs):
    return plt.subplots(figsize=VISUALISE["figures"][name]["size"], **kwargs)


def save_figure(name):
    plt.tight_layout()
    plt.savefig(output_dir("figures_dir") / VISUALISE["figures"][name]["file"], bbox_inches="tight")
    plt.close()


def plot_class_distribution(y):
    n_spasm, n_non = int(y.sum()), int((y == 0).sum())
    total = len(y)
    fig, (bar_ax, pie_ax) = new_figure("class_distribution", ncols=2)
    colors = [PALETTE["non_spasm"], PALETTE["spasm"]]
    bars = bar_ax.bar(CLASS_NAMES, [n_non, n_spasm], color=colors, width=0.5)
    bar_ax.set_ylabel("Number of Windows")
    bar_ax.set_title("Class Distribution")
    for bar, value in zip(bars, [n_non, n_spasm]):
        bar_ax.text(bar.get_x() + bar.get_width() / 2, value + 5, str(value), ha="center", va="bottom", fontsize=11)
    pie_ax.pie([n_non, n_spasm],
               labels=[f"{CLASS_NAMES[0]}\n{100 * n_non / total:.1f}%", f"{CLASS_NAMES[1]}\n{100 * n_spasm / total:.1f}%"],
               colors=colors, startangle=90, wedgeprops=dict(edgecolor="white", linewidth=2))
    pie_ax.set_title("Class Balance")
    overlap = 100 * (1 - WINDOWS["step_sec"] / WINDOWS["window_sec"])
    fig.suptitle(f"Dataset: {total} windows  ({WINDOWS['window_sec']}s @ {FS}Hz, {overlap:.0f}% overlap)", fontsize=12)
    save_figure("class_distribution")


def plot_raw_windows(X_raw, spasm_idx, non_idx):
    t = np.linspace(0, WINDOWS["window_sec"], X_raw.shape[2])
    fig, axes = new_figure("raw_windows", ncols=2, sharey=False)
    examples = [(X_raw[non_idx[len(non_idx) // 2]], f"{CLASS_NAMES[0]} Window", PALETTE["non_spasm"]),
                (X_raw[spasm_idx[len(spasm_idx) // 2]], f"{CLASS_NAMES[1]} Window", PALETTE["spasm"])]
    for ax, (window, title, color) in zip(axes, examples):
        for i, channel in enumerate(EEG_CHANNELS):
            offset = i * VISUALISE["trace_offset"]
            ax.plot(t, window[i] + offset, color=color, linewidth=0.7, alpha=0.8)
            ax.text(-0.02, offset, channel, ha="right", va="center", fontsize=7, transform=ax.get_yaxis_transform())
        ax.set_xlabel("Time (s)")
        ax.set_title(title, color=color, fontweight="bold")
        ax.set_yticks([])
        ax.set_xlim(0, WINDOWS["window_sec"])
    fig.suptitle(f"Raw EEG: {len(EEG_CHANNELS)} channels, {WINDOWS['window_sec']:g}-second window "
                 f"(true microvolt amplitude)", fontsize=12)
    save_figure("raw_windows")


def mean_relative_band_powers(windows):
    powers = {band: [] for band in BANDS}
    for window in windows:
        freqs, psd = signal.welch(window, FS, nperseg=min(len(window), SPECTRAL["welch_nperseg_max"]))
        total_mask = in_range(freqs, SPECTRAL["total_power_range_hz"])
        total = float(np.trapezoid(psd[total_mask], freqs[total_mask])) + CONFIG["features"]["epsilon"]
        for band, (low, high) in BANDS.items():
            mask = (freqs >= low) & (freqs < high)
            powers[band].append(float(np.trapezoid(psd[mask], freqs[mask])) / total)
    return {band: np.mean(values) for band, values in powers.items()}


def plot_band_power(X_raw, spasm_idx, non_idx):
    channel = VISUALISE["band_power_channel"]
    channel_idx = EEG_CHANNELS.index(channel)
    spasm_power = mean_relative_band_powers(X_raw[spasm_idx, channel_idx, :])
    non_power = mean_relative_band_powers(X_raw[non_idx, channel_idx, :])
    x = np.arange(len(BANDS))
    width = 0.35
    fig, ax = new_figure("band_power")
    ax.bar(x - width / 2, [non_power[b] for b in BANDS], width, color=PALETTE["non_spasm"],
           label=CLASS_NAMES[0], edgecolor="white")
    ax.bar(x + width / 2, [spasm_power[b] for b in BANDS], width, color=PALETTE["spasm"],
           label=CLASS_NAMES[1], edgecolor="white")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{band}\n({low}-{high}Hz)" for band, (low, high) in BANDS.items()])
    ax.set_ylabel("Relative Band Power")
    ax.set_title(f"Mean Relative Band Power: {CLASS_NAMES[1]} vs {CLASS_NAMES[0]} (channel {channel})")
    ax.legend()
    save_figure("band_power")


def plot_feature_correlation(X_feat):
    top_n = VISUALISE["top_variance_features"]
    top_idx = np.argsort(X_feat.var(axis=0))[::-1][:top_n]
    corr = np.corrcoef(X_feat[:, top_idx].T)
    fig, ax = new_figure("feature_correlation")
    image = ax.imshow(corr, cmap=LinearSegmentedColormap.from_list("correlation", PALETTE["correlation"]),
                      vmin=-1, vmax=1, aspect="auto")
    plt.colorbar(image, ax=ax, label="Pearson r")
    ax.set_title(f"Feature Correlation Matrix (top {top_n} highest-variance features)")
    ax.set_xticks(range(top_n))
    ax.set_yticks(range(top_n))
    ax.set_xticklabels([FEATURE_NAMES[i] for i in top_idx], fontsize=6, rotation=90)
    ax.set_yticklabels([FEATURE_NAMES[i] for i in top_idx], fontsize=6)
    save_figure("feature_correlation")


def plot_model_comparison(cv_results):
    f1 = [cv_results[entry["name"]]["f1"] for entry in MODELS]
    roc = [cv_results[entry["name"]]["roc"] for entry in MODELS]
    f1_std = [cv_results[entry["name"]]["f1_std"] for entry in MODELS]
    roc_std = [cv_results[entry["name"]]["roc_std"] for entry in MODELS]
    x = np.arange(len(MODELS))
    fig, axes = new_figure("model_comparison", ncols=2)
    panels = [(axes[0], f1, f1_std, "CV F1-Score (higher = better detection of spasms)"),
              (axes[1], roc, roc_std, "CV ROC-AUC  (higher = better ranking)")]
    for ax, values, stds, title in panels:
        colors = [PALETTE["best"] if v == max(values) else PALETTE["other"] for v in values]
        bars = ax.bar(x, values, color=colors, edgecolor="white", linewidth=0.8)
        ax.errorbar(x, values, yerr=stds, fmt="none", color=PALETTE["error_bar"], capsize=4, linewidth=1.2)
        ax.set_xticks(x)
        ax.set_xticklabels(SHORT_NAMES, rotation=40, ha="right", fontsize=9)
        ax.set_title(title, fontsize=10)
        ax.set_ylim(0, 1.05)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.01, f"{value:.3f}", ha="center", va="bottom", fontsize=7)
    axes[0].legend(handles=[mpatches.Patch(color=PALETTE["best"], label="Best"),
                            mpatches.Patch(color=PALETTE["other"], label="Other")])
    plt.suptitle(f"Model Comparison — {CONFIG['cv']['n_splits']}-fold StratifiedGroupKFold (no temporal leakage)",
                 fontsize=12)
    save_figure("model_comparison")


def plot_model_comparison_detailed(cv_results):
    x = np.arange(len(MODELS))
    width = 0.26
    fig, ax = new_figure("model_comparison_detailed")
    for shift, metric, label in ((-width, "acc", "accuracy"), (0, "f1", "f1"), (width, "roc", "roc")):
        values = [cv_results[entry["name"]][metric] for entry in MODELS]
        ax.bar(x + shift, values, width, label={"accuracy": "Accuracy", "f1": "F1-Score", "roc": "ROC-AUC"}[label],
               color=PALETTE[label], alpha=0.85, edgecolor="white")
    ax.set_xticks(x)
    ax.set_xticklabels(SHORT_NAMES, rotation=40, ha="right", fontsize=9)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score")
    ax.set_title(f"All Metrics Comparison ({CONFIG['cv']['n_splits']}-fold CV)")
    ax.axhline(THRESHOLD, linestyle="--", color=PALETTE["baseline"], linewidth=0.8, label=f"{THRESHOLD} baseline")
    ax.legend()
    save_figure("model_comparison_detailed")


def plot_confusion_matrices(probabilities, labels):
    columns = VISUALISE["confusion_grid_columns"]
    fig, axes = new_figure("confusion_matrices", nrows=math.ceil(len(MODELS) / columns), ncols=columns)
    cmap = LinearSegmentedColormap.from_list("confusion", PALETTE["confusion"])
    tick_labels = [CLASS_NAMES[0][:5], CLASS_NAMES[1]]
    for ax, prob, y_true, name in zip(axes.ravel(), probabilities, labels, SHORT_NAMES):
        cm = confusion_matrix(y_true, predict_labels(prob))
        ax.imshow(cm, cmap=cmap)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=12, fontweight="bold",
                        color="white" if cm[i, j] > cm.max() * 0.5 else "black")
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(tick_labels, fontsize=8)
        ax.set_yticklabels(tick_labels, fontsize=8)
        ax.set_xlabel("Predicted", fontsize=8)
        ax.set_ylabel("True", fontsize=8)
        ax.set_title(name, fontsize=9, fontweight="bold")
    plt.suptitle("Confusion Matrices — Final Models (In-Sample)", fontsize=13)
    save_figure("confusion_matrices")


def plot_roc_curves(probabilities, labels):
    fig, ax = new_figure("roc_curves")
    colors = plt.cm.tab20(np.linspace(0, 1, len(MODELS)))
    for prob, y_true, name, color in zip(probabilities, labels, SHORT_NAMES, colors):
        fpr, tpr, _ = roc_curve(y_true, prob)
        ax.plot(fpr, tpr, color=color, linewidth=1.8, label=f"{name} (AUC={auc(fpr, tpr):.3f})")
    ax.plot([0, 1], [0, 1], "k--", linewidth=0.8, label="Random")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC Curves — All Models (In-Sample)")
    ax.legend(loc="lower right", fontsize=7, ncol=2)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    save_figure("roc_curves")


def plot_fold_stability(cv_results):
    fig, ax = new_figure("fold_stability")
    for entry in MODELS:
        if entry["type"] != "pytorch":
            continue
        rows = cv_results[entry["name"]]["folds"]
        folds = [row["fold"] for row in rows]
        f1 = [row["f1"] for row in rows]
        ax.plot(folds, f1, marker="o", linewidth=2, label=entry["name"])
        ax.fill_between(folds, f1, alpha=0.07)
        ax.set_xticks(folds)
    ax.axhline(THRESHOLD, linestyle="--", color=PALETTE["baseline"], linewidth=1, label=f"{THRESHOLD} threshold")
    ax.set_xlabel("Fold")
    ax.set_ylabel("F1-Score")
    ax.set_title("CV Fold Stability — Deep Learning Models")
    ax.set_ylim(0, 1.05)
    ax.legend()
    save_figure("fold_stability")


def plot_feature_importance():
    entry = model_entry(VISUALISE["importance_model"])
    importances = joblib.load(artifact_path(entry))[-1].feature_importances_
    top_n = VISUALISE["top_importance_features"]
    idx = np.argsort(importances)[::-1][:top_n][::-1]
    fig, ax = new_figure("feature_importance")
    ax.barh(range(top_n), importances[idx], color=PALETTE["other"], edgecolor="white")
    ax.set_yticks(range(top_n))
    ax.set_yticklabels([FEATURE_NAMES[i] for i in idx], fontsize=8)
    ax.set_xlabel("Feature Importance (mean decrease impurity)")
    ax.set_title(f"Top {top_n} Most Important Features — {entry['name']}")
    save_figure("feature_importance")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore")
    plt.rcParams.update(VISUALISE["rc_params"])

    datasets = load_datasets()
    X_feat, y, _ = datasets["features"]
    X_raw = datasets["raw"][0]
    spasm_idx, non_idx = np.where(y == 1)[0], np.where(y == 0)[0]
    with open(output_file("cv_summary"), encoding="utf-8") as summary_file:
        cv_results = json.load(summary_file)

    print("Plotting dataset figures ...")
    plot_class_distribution(y)
    plot_raw_windows(X_raw, spasm_idx, non_idx)
    plot_band_power(X_raw, spasm_idx, non_idx)
    plot_feature_correlation(X_feat)

    print("Plotting CV comparisons ...")
    plot_model_comparison(cv_results)
    plot_model_comparison_detailed(cv_results)
    plot_fold_stability(cv_results)

    print("Plotting in-sample results of saved models ...")
    probabilities = [saved_probabilities(entry, datasets[entry["input"]][0]) for entry in MODELS]
    labels = [datasets[entry["input"]][1] for entry in MODELS]
    plot_confusion_matrices(probabilities, labels)
    plot_roc_curves(probabilities, labels)
    plot_feature_importance()

    figures_dir = output_dir("figures_dir")
    print(f"\nAll figures saved to {figures_dir}")
    print("\n".join(f"  {path}" for path in sorted(figures_dir.iterdir())))


if __name__ == "__main__":
    main()
