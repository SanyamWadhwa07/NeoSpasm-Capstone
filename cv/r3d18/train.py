import argparse

import numpy as np
import torch
import torch.nn as nn

from common.labels import load_labelled_videos
from common.metrics import specificity_at_sensitivity, window_auc
from common.reporting import plot_training_curves, write_json, write_table
from common.runtime import make_run_dir, resolve_device, seed_everything
from common.splits import stratified_patient_split
from common.windows import AMBIGUOUS
from config import add_config_argument, load_config, video_path
from r3d18.dataset import build_windows, make_loader, predict
from r3d18.evaluate import evaluate_run, runs_root
from r3d18.model import build_model


def split_windows(cfg, table):
    split_cfg = cfg["r3d18"]["split"]
    video_is_positive = table.groupby("video").label.apply(lambda labels: bool((labels == 1).any())).to_dict()
    assignment = stratified_patient_split(video_is_positive, cfg["data"]["same_patient"], split_cfg["val_frac"],
                                          split_cfg["test_frac"], split_cfg["seed"])
    return {name: table[table.video.map(assignment) == name].reset_index(drop=True)
            for name in ("train", "val", "test")}


def build_optimizer(model, training):
    params = [p for p in model.parameters() if p.requires_grad]
    if training["optimizer"] == "adam":
        return torch.optim.Adam(params, lr=training["lr"], weight_decay=training["weight_decay"])
    if training["optimizer"] == "sgd":
        return torch.optim.SGD(params, lr=training["lr"], momentum=training["momentum"],
                               weight_decay=training["weight_decay"])
    raise ValueError(f"unknown optimizer: {training['optimizer']}")


def train_one_epoch(model, loader, optimizer, loss_fn, device, grad_clip):
    model.train()
    total, count = 0.0, 0
    for clips, labels in loader:
        clips = clips.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad()
        loss = loss_fn(model(clips).squeeze(-1), labels)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        optimizer.step()
        total += loss.item() * len(labels)
        count += len(labels)
    return total / count


def fit(model, train_loader, val_loader, train_labels, run_dir, device, settings):
    training, outputs = settings["training"], settings["outputs"]
    n_positive = float(train_labels.sum())
    if n_positive == 0:
        raise ValueError("training videos contain no spasm windows")
    pos_weight = torch.tensor((len(train_labels) - n_positive) / n_positive, device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = build_optimizer(model, training)
    target = training["target_sensitivity"]
    history, best, wait = [], None, 0
    for epoch in range(1, training["max_epochs"] + 1):
        train_loss = train_one_epoch(model, train_loader, optimizer, loss_fn, device, training["grad_clip"])
        val_scores, val_labels = predict(model, val_loader, device)
        specificity, threshold = specificity_at_sensitivity(val_labels, val_scores, target)
        history.append({"epoch": epoch, "train_loss": train_loss, "val_spec_at_sens": specificity,
                        "val_auc": window_auc(val_labels, val_scores)})
        print(f"epoch {epoch:3d}  train_loss {train_loss:.4f}  val spec@{target:.0%}sens {specificity:.4f}  "
              f"val auc {history[-1]['val_auc']:.4f}")
        if best is None or specificity > best["val_spec_at_sens"]:
            best, wait = {"epoch": epoch, "val_spec_at_sens": specificity, "val_auc": history[-1]["val_auc"],
                          "threshold": threshold}, 0
            torch.save({"state_dict": model.state_dict(), "settings": settings, **best},
                       run_dir / outputs["checkpoint_file"])
            write_json(best, run_dir / outputs["best_metrics_file"])
        else:
            wait += 1
            if wait >= training["patience"]:
                print(f"early stopping at epoch {epoch}")
                break
    return history, best


def train_run(cfg, run_prefix=None):
    settings = cfg["r3d18"]
    outputs = settings["outputs"]
    seed_everything(settings["seed"])
    device = resolve_device(settings["device"])
    if device.type == "cuda":
        torch.backends.cudnn.benchmark = settings["training"]["cudnn_benchmark"]
    events = load_labelled_videos(cfg)
    path_of = {video: video_path(cfg, video) for video in events}
    table = build_windows(events, path_of, settings["windows"])
    table = table[table.label != AMBIGUOUS]
    splits = split_windows(cfg, table)
    if splits["val"].label.sum() == 0:
        raise ValueError("validation windows contain no spasm windows; spec@sens is undefined")
    run_dir = make_run_dir(runs_root(cfg), run_prefix or outputs["run_prefix"], outputs["timestamp_format"],
                           outputs["slurm_job_env"])
    for name, split in splits.items():
        write_table(split, run_dir / outputs["split_files"][name])
        print(f"{name}: {split.video.nunique()} videos, {len(split)} windows ({int(split.label.sum())} spasm)")
    print(f"run dir {run_dir}")
    train_loader = make_loader(splits["train"], path_of, settings, True, device)
    val_loader = make_loader(splits["val"], path_of, settings, False, device)
    model = build_model(settings["model"]).to(device)
    train_labels = splits["train"].label.to_numpy(dtype=np.float32)
    history, best = fit(model, train_loader, val_loader, train_labels, run_dir, device, settings)
    summary = {"best_epoch": best["epoch"], "val_spec_at_sens": best["val_spec_at_sens"], "val_auc": best["val_auc"],
               "val_threshold": best["threshold"], "history": history}
    write_json(summary, run_dir / outputs["metrics_file"])
    plot_training_curves(history, best["epoch"], settings["training"]["target_sensitivity"],
                         run_dir / outputs["curves_plot"], cfg["plots"])
    return {"run_dir": run_dir, **summary}


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    summary = train_run(cfg)
    evaluate_run(cfg, summary["run_dir"])


if __name__ == "__main__":
    main()
