import argparse
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.model_selection import GroupKFold

from common.metrics import window_auc, window_summary
from common.reporting import plot_score_timelines, write_table
from common.runtime import resolve_device
from common.windows import window_starts
from config import add_config_argument, load_config
from videomae.dataset import InputPreparer, prepare_data, window_clips
from videomae.frames import section_path
from videomae.model import embed_clips, load_frozen_backbone
from videomae.postprocess import (event_settings, evaluate_rule, global_events, rule_parameter, scores_by_video,
                                  write_rule_events)
from videomae.train import load_out_of_fold, release, run_dir


def video_embeddings(cfg, backbone, frames, device):
    settings = cfg["videomae"]
    windows = settings["windows"]
    starts = window_starts(len(frames), windows["num_frames"], windows["stride_frames"])
    batches = window_clips(frames, starts, windows["num_frames"], settings["probe"]["embed_batch_size"])
    return starts, embed_clips(backbone, batches, InputPreparer(cfg, device), device,
                               settings["training"]["mixed_precision"])


def load_features(cfg, videos, frame_store, device):
    path = section_path(cfg, cfg["videomae"]["outputs"]["features_file"])
    if not path.exists():
        backbone = load_frozen_backbone(cfg, device)
        parts, keys, started = [], [], time.time()
        for video in videos:
            starts, embeddings = video_embeddings(cfg, backbone, frame_store(video), device)
            parts.append(embeddings)
            keys += [(video, start) for start in starts]
            print(f"{video:>6}: {len(starts)} windows ({time.time() - started:.0f}s)")
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, feats=np.concatenate(parts), video=np.array([k[0] for k in keys]),
                 start=np.array([k[1] for k in keys]))
        release(backbone, device)
    stored = np.load(path)
    position = {key: index for index, key in enumerate(zip(stored["video"].tolist(), stored["start"].tolist()))}
    return stored["feats"], position


def fit_logreg(features, labels, c_value, probe, device):
    mean, std = features.mean(0), features.std(0) + probe["eps"]
    inputs = torch.tensor((features - mean) / std, device=device)
    targets = torch.tensor(labels, dtype=torch.float32, device=device)
    positive_rate = targets.mean().item()
    sample_weights = torch.where(targets > 0, 0.5 / max(positive_rate, probe["eps"]),
                                 0.5 / max(1 - positive_rate, probe["eps"]))
    weights = torch.zeros(inputs.shape[1], device=device, requires_grad=True)
    bias = torch.zeros(1, device=device, requires_grad=True)
    optimizer = torch.optim.LBFGS([weights, bias], lr=probe["lbfgs_lr"], max_iter=probe["lbfgs_max_iter"],
                                  history_size=probe["lbfgs_history_size"], line_search_fn="strong_wolfe")
    penalty = 1.0 / (c_value * len(targets))

    def closure():
        optimizer.zero_grad()
        loss = F.binary_cross_entropy_with_logits(inputs @ weights + bias, targets, weight=sample_weights)
        loss = loss + 0.5 * penalty * (weights * weights).sum()
        loss.backward()
        return loss

    optimizer.step(closure)
    return {"mu": mean, "sd": std, "w": weights.detach().cpu().numpy(), "b": bias.detach().cpu().numpy(),
            "C": c_value}


def predict_logreg(params, features):
    return 1 / (1 + np.exp(-(((features - params["mu"]) / params["sd"]) @ params["w"] + params["b"])))


def choose_c(features, labels, groups, probe, device):
    splits = list(GroupKFold(n_splits=probe["inner_folds"]).split(features, labels, groups))
    scores = {}
    for c_value in probe["c_values"]:
        inner = np.zeros(len(labels))
        for train_index, test_index in splits:
            params = fit_logreg(features[train_index], labels[train_index], c_value, probe, device)
            inner[test_index] = predict_logreg(params, features[test_index])
        scores[c_value] = window_auc(labels, inner)
    return max(scores, key=scores.get), scores


def rows_features(table, features, position):
    return features[[position[(video, int(start))] for video, start in zip(table.video, table.start)]]


def probe_cross_validation(cfg, table, folds, features, position, device):
    settings = cfg["videomae"]
    probe = settings["probe"]
    eval_table = table[~table.video.isin(settings["eval_skip"])]
    parts = []
    for fold in folds:
        train_table = table[(table.fold != fold) & (table.label >= 0)]
        test_table = eval_table[eval_table.fold == fold].copy()
        train_features = rows_features(train_table, features, position).astype(np.float32)
        labels = train_table.label.to_numpy().astype(np.float32)
        c_value, inner = choose_c(train_features, labels, train_table.patient.to_numpy(), probe, device)
        params = fit_logreg(train_features, labels, c_value, probe, device)
        test_table["prob"] = predict_logreg(params, rows_features(test_table, features, position).astype(np.float32))
        parts.append(test_table)
        print(f"fold {fold}: C={c_value:g}  (inner AUC " + ", ".join(f"{c:g}: {v:.3f}" for c, v in inner.items()) + ")")
    return pd.concat(parts, ignore_index=True)


def model_comparison(cfg, models, n_frames, events):
    settings = cfg["videomae"]
    event_cfg = event_settings(cfg)
    scores_by_model, columns, per_video = {}, {}, {}
    for name, table in models.items():
        scores = scores_by_video(table, n_frames, settings["windows"]["num_frames"])
        scores_by_model[name] = scores
        column = window_summary(table, settings["bootstrap"], settings["seed"])
        column["window_auc_ci"] = "-".join(f"{v:.2f}" for v in column["window_auc_ci"])
        for rule, rule_cfg in settings["events"]["rules"].items():
            summary, rows = evaluate_rule(scores, events, rule, rule_cfg["parameter"], event_cfg)
            column.update({f"{rule}: {key}": value for key, value in summary.items()})
            per_video[(name, rule)] = rows
        columns[name] = column
    return scores_by_model, pd.DataFrame(columns), per_video


def fit_final_probe(cfg, table, features, position, device, output_dir):
    probe = cfg["videomae"]["probe"]
    labelled = table[table.label >= 0]
    labelled_features = rows_features(labelled, features, position).astype(np.float32)
    labels = labelled.label.to_numpy().astype(np.float32)
    c_value, _ = choose_c(labelled_features, labels, labelled.patient.to_numpy(), probe, device)
    params = fit_logreg(labelled_features, labels, c_value, probe, device)
    path = output_dir / cfg["videomae"]["outputs"]["probe_final"]
    np.savez(path, **params)
    print(f"final probe (C={c_value:g}) saved to {path}")


def load_probe(path):
    stored = np.load(path)
    return {key: stored[key] for key in stored.files}


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    settings = cfg["videomae"]
    outputs = settings["outputs"]
    device = resolve_device(settings["device"])
    events, n_frames, table, frame_store = prepare_data(cfg)
    output_dir = run_dir(cfg)
    oof = load_out_of_fold(cfg, table, output_dir)
    features, position = load_features(cfg, list(n_frames), frame_store, device)
    print(f"embeddings: {features.shape} for {len(position)} windows")

    probe_oof = probe_cross_validation(cfg, table, sorted(oof.fold.unique()), features, position, device)
    write_table(probe_oof, output_dir / outputs["probe_predictions"])
    weight = settings["probe"]["ensemble_weight"]
    ensemble = oof.rename(columns={"prob": "prob_ft"}).merge(
        probe_oof[["video", "start", "prob"]].rename(columns={"prob": "prob_probe"}), on=["video", "start"])
    if len(ensemble) != len(oof):
        raise ValueError("probe and fine-tuned predictions must cover the same windows")
    ensemble["prob"] = weight * ensemble.prob_ft + (1 - weight) * ensemble.prob_probe
    write_table(ensemble, output_dir / outputs["ensemble_predictions"])

    models = {"fine-tuned": oof, "probe": probe_oof, "ensemble": ensemble}
    scores_by_model, comparison, per_video = model_comparison(cfg, models, n_frames, events)
    write_table(comparison, output_dir / outputs["ensemble_comparison"], index=True)
    print(comparison.to_string())

    threshold = rule_parameter(cfg, "global")
    event_cfg = event_settings(cfg)
    colors, plots = cfg["plots"]["colors"], cfg["plots"]
    panels, counts = [], {}
    for video in scores_by_model["fine-tuned"]:
        detected, false_alarms = per_video[("ensemble", "global")][video]
        panels.append({"title": f"{video} - ensemble: {detected}/{len(events[video])} spasms detected, "
                                f"{false_alarms} false alarms",
                       "truth": events[video],
                       "series": [("Fine-tuned only", scores_by_model["fine-tuned"][video], colors["muted"],
                                   plots["line_width"] / 2),
                                  ("Ensemble", scores_by_model["ensemble"][video], colors["primary"],
                                   plots["line_width"])],
                       "detections": global_events(scores_by_model["ensemble"][video], threshold, event_cfg),
                       "detection_label": "Ensemble detection"})
        counts[video] = {"spasms": len(events[video]),
                         "fine-tuned detected": per_video[("fine-tuned", "global")][video][0],
                         "ensemble detected": detected,
                         "fine-tuned false alarms": per_video[("fine-tuned", "global")][video][1],
                         "ensemble false alarms": false_alarms}
    plot_score_timelines(panels, threshold, event_cfg["fps"], output_dir / outputs["ensemble_timelines_plot"], plots)
    write_table(pd.DataFrame(counts).T, output_dir / outputs["ensemble_per_video"], index=True)
    write_rule_events(cfg, output_dir, scores_by_model["ensemble"], "global", threshold,
                      outputs["rule_events_dir"].format(rule="ensemble"))
    fit_final_probe(cfg, table, features, position, device, output_dir)


if __name__ == "__main__":
    main()
