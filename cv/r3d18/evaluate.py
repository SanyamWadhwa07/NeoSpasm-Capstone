import argparse
import json
from pathlib import Path

import pandas as pd
import torch

from common.metrics import specificity_at_sensitivity, threshold_metrics, window_auc, window_pr_auc
from common.reporting import plot_roc, plot_window_predictions, write_json, write_table
from common.runtime import latest_run_dir, resolve_device
from config import add_config_argument, load_config, video_path, work_path
from r3d18.dataset import make_loader, predict
from r3d18.model import build_model


def runs_root(cfg):
    outputs = cfg["r3d18"]["outputs"]
    return work_path(cfg, outputs["work_subdir"], outputs["runs_subdir"])


def resolve_run_dir(cfg, run):
    return Path(run) if run else latest_run_dir(runs_root(cfg))


def load_trained(cfg, run_dir, device):
    checkpoint = torch.load(run_dir / cfg["r3d18"]["outputs"]["checkpoint_file"], map_location=device,
                            weights_only=False)
    model = build_model({**checkpoint["settings"]["model"], "weights": None})
    model.load_state_dict(checkpoint["state_dict"])
    return model.to(device).eval(), checkpoint


def test_metrics(labels, scores, threshold, extra_thresholds, target):
    specificity, threshold_on_test = specificity_at_sensitivity(labels, scores, target)
    return {"windows": len(labels), "spasm_windows": int(labels.sum()), "auc": window_auc(labels, scores),
            "pr_auc": window_pr_auc(labels, scores), f"spec_at_{target:.2f}_sens": specificity,
            "threshold_for_that_on_test": threshold_on_test,
            "at_val_threshold": threshold_metrics(labels, scores, threshold),
            "at_extra_thresholds": [threshold_metrics(labels, scores, value) for value in extra_thresholds]}


def evaluate_run(cfg, run_dir):
    outputs = cfg["r3d18"]["outputs"]
    device = resolve_device(cfg["r3d18"]["device"])
    model, checkpoint = load_trained(cfg, run_dir, device)
    settings = checkpoint["settings"]
    target = settings["training"]["target_sensitivity"]
    extra_thresholds = cfg["r3d18"]["evaluation"]["extra_thresholds"]
    test = pd.read_csv(run_dir / outputs["split_files"]["test"])
    path_of = {video: video_path(cfg, video) for video in test.video.unique()}
    scores, labels = predict(model, make_loader(test, path_of, settings, False, device), device)
    threshold = checkpoint["threshold"]
    test["p_spasm"] = scores
    per_video = {video: test_metrics(group.label.to_numpy(), group.p_spasm.to_numpy(), threshold, extra_thresholds,
                                     target)
                 for video, group in test.groupby("video")}
    metrics_path = run_dir / outputs["metrics_file"]
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}
    metrics.update({"best_epoch": checkpoint["epoch"], "val_spec_at_sens": checkpoint["val_spec_at_sens"],
                    "val_threshold": threshold,
                    "test": test_metrics(labels, scores, threshold, extra_thresholds, target),
                    "test_per_video": per_video})
    write_json(metrics, metrics_path)
    write_table(test[["video", "start_sec", "end_sec", "label", "p_spasm"]], run_dir / outputs["predictions_file"])
    plot_roc(labels, scores, metrics["test"]["auc"], target, run_dir / outputs["roc_plot"], cfg["plots"])
    timelines = {video: (((group.start_sec + group.end_sec) / 2).to_numpy(), group.label.to_numpy(),
                         group.p_spasm.to_numpy()) for video, group in test.groupby("video")}
    plot_window_predictions(timelines, threshold, run_dir / outputs["timelines_plot"], cfg["plots"])
    print(json.dumps(metrics["test"], indent=2, default=float))
    return metrics


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--run", default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    evaluate_run(cfg, resolve_run_dir(cfg, args.run))


if __name__ == "__main__":
    main()
