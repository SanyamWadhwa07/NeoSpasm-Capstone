import argparse

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from common.labels import frame_labels, load_events_for
from common.metrics import specificity_at_sensitivity, threshold_metrics, window_auc, window_bce
from common.reporting import (plot_roc, plot_training_curves, plot_window_counts, plot_window_predictions,
                              write_json, write_table)
from common.runtime import make_run_dir, resolve_device, seed_everything
from common.splits import explicit_patient_split
from common.windows import AMBIGUOUS, label_window, window_starts
from config import add_config_argument, load_config
from pose.landmarks import pose_path
from pose.models import build_model


class FeatureScaler:
    def __init__(self, clip_z):
        self.clip_z = clip_z

    def fit(self, features):
        self.mean_ = np.nan_to_num(np.nanmean(features, axis=0))
        self.scale_ = np.nanstd(features, axis=0)
        self.scale_[~(self.scale_ > 0)] = 1.0
        return self

    def transform(self, features):
        z = np.nan_to_num((features - self.mean_) / self.scale_, nan=0.0)
        return np.clip(z, -self.clip_z, self.clip_z).astype(np.float32)


def feature_videos(cfg):
    outputs = cfg["pose"]["outputs"]
    suffix = outputs["features_suffix"]
    return sorted(path.name[:-len(suffix)] for path in pose_path(cfg, outputs["features_subdir"]).glob(f"*{suffix}"))


def load_video_features(cfg, video, events):
    settings = cfg["pose"]
    outputs = settings["outputs"]
    table = pd.read_csv(pose_path(cfg, outputs["features_subdir"], f"{video}{outputs['features_suffix']}"))
    times = table["timestamp_sec"].to_numpy()
    labels = frame_labels(times, events, len(table) / settings["preprocess"]["target_fps"])
    features = table.drop(columns=["frame_index", "timestamp_sec"]).replace([np.inf, -np.inf], np.nan)
    missing = features.isna()
    features = features.rolling(settings["training"]["smooth_window"], center=True, min_periods=1).median()
    features = features.mask(missing)
    return features.to_numpy(np.float32), labels, times, list(features.columns)


def make_windows(features, labels, times, window_frames, stride_frames, window_cfg):
    if len(features) < window_frames:
        raise ValueError(f"video with {len(features)} frames is shorter than the {window_frames}-frame window")
    starts = window_starts(len(features), window_frames, stride_frames)
    window_labels = np.array([label_window(float(labels[s:s + window_frames].mean()), window_cfg) for s in starts])
    keep = window_labels != AMBIGUOUS
    starts = np.array(starts)[keep]
    return (np.stack([features[s:s + window_frames] for s in starts]), window_labels[keep].astype(np.float32),
            times[starts], times[starts + window_frames - 1])


def window_sizes(settings):
    window_frames = int(round(settings["windows"]["window_sec"] * settings["preprocess"]["target_fps"]))
    return window_frames, max(1, int(round(window_frames * settings["windows"]["stride_frac"])))


def prepare_splits(cfg):
    settings = cfg["pose"]
    events = load_events_for(cfg, feature_videos(cfg))
    assignment = explicit_patient_split(list(events), settings["split"]["test_videos"], settings["split"]["val_videos"],
                                        cfg["data"]["same_patient"])
    raw, names = {}, None
    for video in events:
        features, labels, times, names = load_video_features(cfg, video, events[video])
        raw[video] = (features, labels, times)
    train_videos = [video for video in events if assignment[video] == "train"]
    scaler = FeatureScaler(settings["training"]["clip_z"]).fit(np.concatenate([raw[v][0] for v in train_videos]))
    window_frames, stride_frames = window_sizes(settings)
    splits = {"train": {}, "val": {}, "test": {}}
    for video, (features, labels, times) in raw.items():
        splits[assignment[video]][video] = make_windows(scaler.transform(features), labels, times, window_frames,
                                                        stride_frames, settings["windows"])
    return splits, scaler, names


@torch.no_grad()
def predict_windows(model, windows, batch_size, device):
    model.eval()
    return np.concatenate([torch.sigmoid(model(torch.from_numpy(windows[i:i + batch_size]).to(device))).cpu().numpy()
                           for i in range(0, len(windows), batch_size)])


def predict_split(model, split, batch_size, device):
    return {video: predict_windows(model, windows[0], batch_size, device) for video, windows in split.items()}


def fit(model, splits, run_dir, scaler, names, settings, device):
    training, outputs = settings["training"], settings["outputs"]
    features = torch.from_numpy(np.concatenate([w[0] for w in splits["train"].values()]))
    labels = torch.from_numpy(np.concatenate([w[1] for w in splits["train"].values()]))
    n_positive = float(labels.sum())
    if n_positive == 0:
        raise ValueError("training videos contain no spasm windows")
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(labels) - n_positive) / n_positive, device=device))
    optimizer = torch.optim.Adam(model.parameters(), lr=training["lr"])
    val_labels = np.concatenate([w[1] for w in splits["val"].values()])
    if val_labels.sum() == 0:
        raise ValueError("validation videos contain no spasm windows; spec@sens is undefined")
    target = training["target_sensitivity"]
    checkpoint_path = run_dir / outputs["checkpoint_file"]
    history, best, wait = [], None, 0
    for epoch in range(1, training["max_epochs"] + 1):
        model.train()
        order = torch.randperm(len(features))
        total = 0.0
        for offset in range(0, len(order), training["batch_size"]):
            batch = order[offset:offset + training["batch_size"]]
            optimizer.zero_grad()
            loss = loss_fn(model(features[batch].to(device)), labels[batch].to(device))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), training["grad_clip"])
            optimizer.step()
            total += loss.item() * len(batch)
        val_scores = np.concatenate(list(predict_split(model, splits["val"], training["inference_batch_size"],
                                                       device).values()))
        specificity, threshold = specificity_at_sensitivity(val_labels, val_scores, target)
        history.append({"epoch": epoch, "train_loss": total / len(features),
                        "val_loss": float(window_bce(val_labels, val_scores, training["bce_eps"]).mean()),
                        "val_spec_at_sens": specificity, "val_auc": window_auc(val_labels, val_scores)})
        print(f"epoch {epoch:3d}  train_loss {history[-1]['train_loss']:.4f}  val_loss {history[-1]['val_loss']:.4f}  "
              f"val spec@{target:.0%}sens {specificity:.4f}  val auc {history[-1]['val_auc']:.4f}")
        if best is None or specificity > best:
            best, wait = specificity, 0
            torch.save({"model": settings["model"]["type"], "state_dict": model.state_dict(), "epoch": epoch,
                        "val_spec_at_sens": specificity, "threshold": threshold, "scaler_mean": scaler.mean_,
                        "scaler_scale": scaler.scale_, "feature_names": names, "settings": settings},
                       checkpoint_path)
        else:
            wait += 1
            if wait >= training["patience"]:
                print(f"early stopping at epoch {epoch}")
                break
    return history, checkpoint_path


def write_report(cfg, run_dir, history, checkpoint, splits, scores):
    settings = cfg["pose"]
    training, outputs = settings["training"], settings["outputs"]
    target, threshold, eps = training["target_sensitivity"], checkpoint["threshold"], training["bce_eps"]
    test = splits["test"]
    all_labels = np.concatenate([test[v][1] for v in test])
    all_scores = np.concatenate([scores[v] for v in test])
    test_specificity, test_threshold = specificity_at_sensitivity(all_labels, all_scores, target)
    overall = {"windows": len(all_labels), "spasm_windows": int(all_labels.sum()),
               "bce": float(window_bce(all_labels, all_scores, eps).mean()), "auc": window_auc(all_labels, all_scores),
               f"spec_at_{target:.2f}_sens": test_specificity, "threshold_for_that_on_test": test_threshold,
               "at_val_threshold": threshold_metrics(all_labels, all_scores, threshold)}
    per_video = {v: {"windows": len(scores[v]), "spasm_windows": int(test[v][1].sum()),
                     "bce": float(window_bce(test[v][1], scores[v], eps).mean()), "auc": window_auc(test[v][1], scores[v]),
                     **threshold_metrics(test[v][1], scores[v], threshold)} for v in test}
    metrics = {"model": settings["model"]["type"], "split": {name: list(split) for name, split in splits.items()},
               "best_epoch": checkpoint["epoch"], "val_spec_at_sens": checkpoint["val_spec_at_sens"],
               "val_threshold": threshold, "test_overall": overall, "test_per_video": per_video, "history": history}
    write_json(metrics, run_dir / outputs["metrics_file"])
    rows = []
    for video in test:
        _, labels, starts, ends = test[video]
        for index in range(len(labels)):
            rows.append({"video": video, "start_sec": starts[index], "end_sec": ends[index],
                         "ground_truth": int(labels[index]), "p_spasm": scores[video][index],
                         "bce": float(window_bce(labels[index], scores[video][index], eps))})
    write_table(pd.DataFrame(rows), run_dir / outputs["predictions_file"])
    plot_training_curves(history, checkpoint["epoch"], target, run_dir / outputs["curves_plot"], cfg["plots"])
    plot_roc(all_labels, all_scores, overall["auc"], target, run_dir / outputs["roc_plot"], cfg["plots"])
    timelines = {v: ((test[v][2] + test[v][3]) / 2, test[v][1], scores[v]) for v in test}
    plot_window_predictions(timelines, threshold, run_dir / outputs["timelines_plot"], cfg["plots"])
    print(f"test: {overall}")


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--model", choices=["tcn", "lstm"], default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    settings = cfg["pose"]
    if args.model:
        settings["model"]["type"] = args.model
    outputs = settings["outputs"]
    seed_everything(settings["seed"])
    device = resolve_device(settings["device"])
    run_dir = make_run_dir(pose_path(cfg, outputs["runs_subdir"]), settings["model"]["type"],
                           outputs["timestamp_format"])
    splits, scaler, names = prepare_splits(cfg)
    for name, split in splits.items():
        print(f"{name}: {list(split)}")
    print(f"run dir {run_dir}")
    counts = {video: windows[1] for split in splits.values() for video, windows in split.items()}
    plot_window_counts(list(counts), [len(c) for c in counts.values()], [int(c.sum()) for c in counts.values()],
                       run_dir / outputs["window_counts_plot"], cfg["plots"])
    model = build_model(settings["model"], len(names)).to(device)
    history, checkpoint_path = fit(model, splits, run_dir, scaler, names, settings, device)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["state_dict"])
    scores = predict_split(model, splits["test"], settings["training"]["inference_batch_size"], device)
    write_report(cfg, run_dir, history, checkpoint, splits, scores)


if __name__ == "__main__":
    main()
