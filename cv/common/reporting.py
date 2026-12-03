import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from common.metrics import roc_points


def json_default(value):
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return str(value)


def write_json(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=json_default), encoding="utf-8")


def write_table(table, path, index=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=index)


def apply_style(plot_cfg):
    colors = plot_cfg["colors"]
    plt.rcParams.update({"axes.edgecolor": colors["muted"], "axes.labelcolor": colors["ink"],
                         "xtick.color": colors["muted"], "ytick.color": colors["muted"],
                         "axes.spines.top": False, "axes.spines.right": False,
                         "font.size": plot_cfg["font_size"]})


def save_figure(fig, path, plot_cfg):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=plot_cfg["dpi"])
    plt.close(fig)


def collect_legend(axes):
    handles, labels = [], []
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            if label not in labels:
                handles.append(handle)
                labels.append(label)
    return handles, labels


def plot_score_timelines(panels, threshold, fps, path, plot_cfg):
    apply_style(plot_cfg)
    colors, timeline = plot_cfg["colors"], plot_cfg["timeline"]
    fig, axes = plt.subplots(len(panels), 1, figsize=(timeline["width"], timeline["row_height"] * len(panels)),
                             squeeze=False)
    for ax, panel in zip(axes[:, 0], panels):
        n_frames = len(panel["series"][0][1])
        times = np.arange(n_frames) / fps
        for index, (start, end) in enumerate(panel["truth"]):
            ax.axvspan(start, end, color=colors["label"], alpha=plot_cfg["label_alpha"], lw=0,
                       label="Labelled spasm" if index == 0 else None)
        for label, scores, color, width in panel["series"]:
            ax.plot(times, scores, color=color, lw=width, label=label)
        for index, (start, end) in enumerate(panel["detections"]):
            ax.plot([start, end], [timeline["detection_y"]] * 2, color=colors["primary"],
                    lw=timeline["detection_width"], solid_capstyle="butt",
                    label=panel["detection_label"] if index == 0 else None)
        ax.axhline(threshold, color=colors["muted"], lw=1, ls="--")
        ax.set_ylim(*timeline["ylim"])
        ax.set_xlim(0, times[-1] if len(times) else 1)
        ax.grid(axis="y", color=colors["grid"], lw=0.8)
        ax.set_axisbelow(True)
        ax.set_title(panel["title"], loc="left", fontsize=plot_cfg["title_size"], color=colors["ink"])
        ax.set_ylabel("p(spasm)")
    axes[-1, 0].set_xlabel("time (s)")
    handles, labels = collect_legend(axes[:, 0])
    fig.legend(handles, labels, loc="upper right", ncol=len(labels), frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    save_figure(fig, path, plot_cfg)


def plot_threshold_sweep(sweep, threshold, path, plot_cfg):
    apply_style(plot_cfg)
    colors = plot_cfg["colors"]
    fig, (left, right) = plt.subplots(1, 2, figsize=plot_cfg["panel_size"])
    left.plot(sweep.threshold, sweep.sensitivity * 100, color=colors["primary"], lw=plot_cfg["line_width"],
              marker="o", ms=4)
    left.set_ylabel("event sensitivity (%)")
    left.set_ylim(0, 102)
    right.plot(sweep.threshold, sweep.fa_per_hour, color=colors["primary"], lw=plot_cfg["line_width"],
               marker="o", ms=4)
    right.set_ylabel("false alarms per hour")
    right.set_ylim(bottom=0)
    for ax in (left, right):
        ax.axvline(threshold, color=colors["muted"], lw=1, ls="--")
        ax.set_xlabel("decision threshold")
        ax.grid(color=colors["grid"], lw=0.8)
        ax.set_axisbelow(True)
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_froc(curves, title, path, plot_cfg):
    apply_style(plot_cfg)
    colors = plot_cfg["colors"]
    fig, ax = plt.subplots(figsize=plot_cfg["froc_size"])
    for (name, points, chosen, chosen_label), color in zip(curves, colors["series"]):
        points = np.array(points)
        ax.plot(points[:, 0], points[:, 1], color=color, lw=plot_cfg["line_width"], marker="o", ms=4, label=name)
        ax.plot(chosen[0], chosen[1], "o", ms=11, mfc=color, mec="white", mew=2)
        ax.annotate(chosen_label, chosen, xytext=(8, -12), textcoords="offset points", fontsize=8,
                    color=colors["ink"])
    ax.set_xlabel("false alarms per hour")
    ax.set_ylabel("event sensitivity (%)")
    ax.set_ylim(0, 102)
    ax.set_xlim(left=0)
    ax.grid(color=colors["grid"], lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title(title, loc="left", fontsize=plot_cfg["title_size"], color=colors["ink"])
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_training_curves(history, best_epoch, target_sensitivity, path, plot_cfg):
    apply_style(plot_cfg)
    colors = plot_cfg["colors"]
    epochs = [row["epoch"] for row in history]
    fig, (loss_ax, val_ax) = plt.subplots(1, 2, figsize=plot_cfg["curves_size"])
    loss_ax.plot(epochs, [row["train_loss"] for row in history], color=colors["series"][0], label="train")
    if "val_loss" in history[0]:
        loss_ax.plot(epochs, [row["val_loss"] for row in history], color=colors["series"][1], label="validation")
    loss_ax.set(title="Window BCE loss", xlabel="epoch")
    loss_ax.legend()
    val_ax.plot(epochs, [row["val_spec_at_sens"] for row in history], color=colors["series"][0],
                label=f"spec@{target_sensitivity:.0%} sens")
    val_ax.plot(epochs, [row["val_auc"] for row in history], color=colors["series"][1], label="AUC")
    val_ax.axvline(best_epoch, color=colors["muted"], ls="--", label="best")
    val_ax.set(title="Validation", xlabel="epoch")
    val_ax.legend()
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_roc(labels, scores, auc_value, target_sensitivity, path, plot_cfg):
    apply_style(plot_cfg)
    colors = plot_cfg["colors"]
    fpr, tpr, _ = roc_points(labels, scores)
    fig, ax = plt.subplots(figsize=plot_cfg["square_size"])
    ax.plot(fpr, tpr, color=colors["primary"], label=f"AUC {auc_value:.3f}")
    ax.plot([0, 1], [0, 1], color=colors["muted"], ls=":")
    ax.axhline(target_sensitivity, color=colors["label"], ls="--", lw=0.8,
               label=f"{target_sensitivity:.0%} sensitivity")
    ax.set(title="Test ROC (window level)", xlabel="1 - specificity", ylabel="sensitivity")
    ax.legend()
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_window_predictions(per_video, threshold, path, plot_cfg):
    apply_style(plot_cfg)
    colors, timeline = plot_cfg["colors"], plot_cfg["timeline"]
    fig, axes = plt.subplots(len(per_video), 1, figsize=(timeline["width"], timeline["row_height"] * len(per_video)),
                             squeeze=False)
    for ax, (video, (centres, labels, scores)) in zip(axes[:, 0], per_video.items()):
        ax.fill_between(centres, 0, labels, color=colors["label"], alpha=plot_cfg["label_alpha"], step="mid",
                        label="ground truth window label")
        ax.plot(centres, scores, ".-", color=colors["primary"], lw=0.8, label="P(spasm)")
        ax.axhline(threshold, color=colors["muted"], ls="--", lw=0.8, label="val threshold")
        ax.set(title=video, ylim=(0, 1.05), xlabel="window centre time (s)")
        ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_window_counts(videos, totals, positives, path, plot_cfg):
    apply_style(plot_cfg)
    counts_cfg = plot_cfg["window_counts"]
    width = max(counts_cfg["min_width"], counts_cfg["width_per_video"] * len(videos))
    fig, axes = plt.subplots(2, 1, figsize=(width, counts_cfg["height"]), sharex=True)
    for ax, counts, title in zip(axes, (totals, positives), ("Total windows per video", "Positive windows per video")):
        ax.bar(videos, counts, color=plot_cfg["colors"]["primary"])
        ax.set(title=title, ylabel="windows")
    axes[1].tick_params(axis="x", rotation=90)
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)


def plot_frame_grid(images, titles, path, plot_cfg):
    grid = plot_cfg["frame_grid"]
    columns = grid["columns"]
    rows = math.ceil(len(images) / columns)
    fig, axes = plt.subplots(rows, columns, figsize=(columns * grid["cell_size"][0], rows * grid["cell_size"][1]),
                             squeeze=False)
    for ax in axes.ravel():
        ax.axis("off")
    for ax, image, title in zip(axes.ravel(), images, titles):
        ax.imshow(image)
        ax.set_title(title, fontsize=8)
    fig.tight_layout()
    save_figure(fig, path, plot_cfg)
