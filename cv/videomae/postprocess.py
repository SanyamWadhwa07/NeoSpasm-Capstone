import argparse

import numpy as np
import pandas as pd
from scipy.signal import find_peaks, peak_widths

from common.labels import merge_intervals, write_events
from common.metrics import event_summary, window_auc
from common.reporting import plot_froc, write_table
from config import add_config_argument, load_config
from videomae.dataset import prepare_data
from videomae.train import load_out_of_fold, run_dir


def event_settings(cfg):
    return {**cfg["videomae"]["events"], "fps": cfg["videomae"]["frames"]["target_fps"]}


def parameter_grid(spec):
    return np.round(np.arange(spec["start"], spec["stop"], spec["step"]), spec["decimals"])


def frame_scores(n_frames, starts, probabilities, num_frames):
    total, count = np.zeros(n_frames), np.zeros(n_frames)
    for start, probability in zip(starts, probabilities):
        total[start:start + num_frames] += probability
        count[start:start + num_frames] += 1
    return total / np.maximum(count, 1)


def scores_by_video(table, n_frames, num_frames):
    return {video: frame_scores(n_frames[video], group.start.astype(int), group.prob, num_frames)
            for video, group in table.groupby("video")}


def merge_and_filter(events, settings):
    merged = merge_intervals(events, settings["merge_gap_s"])
    return [event for event in merged if event[1] - event[0] >= settings["min_event_s"]]


def scores_to_events(scores, threshold, settings):
    active = np.concatenate([[False], scores >= threshold, [False]])
    edges = np.flatnonzero(np.diff(active.astype(int)))
    fps = settings["fps"]
    runs = [[float(start) / fps, float(end) / fps] for start, end in zip(edges[::2], edges[1::2])]
    return merge_and_filter(runs, settings)


def robust_z(scores, settings):
    median = np.median(scores)
    spread = max(settings["mad_scale"] * np.median(np.abs(scores - median)), settings["mad_floor"])
    return (scores - median) / spread


def global_events(scores, threshold, settings):
    return scores_to_events(scores, threshold, settings)


def zscore_events(scores, z_threshold, settings):
    return scores_to_events(robust_z(scores, settings), z_threshold, settings)


def peak_events(scores, prominence, settings):
    baseline = np.median(scores)
    padded = np.concatenate([[baseline], scores, [baseline]])
    peaks, properties = find_peaks(padded, prominence=prominence)
    if len(peaks) == 0:
        return []
    _, _, left, right = peak_widths(padded, peaks, rel_height=settings["peak_rel_height"],
                                    prominence_data=(properties["prominences"], properties["left_bases"],
                                                     properties["right_bases"]))
    fps = settings["fps"]
    events = [[max(0.0, (lo - 1) / fps), min(len(scores), hi) / fps] for lo, hi in zip(left, right)]
    return merge_and_filter(events, settings)


RULES = {"global": global_events, "zscore": zscore_events, "peaks": peak_events}


def rule_parameter(cfg, rule):
    return cfg["videomae"]["events"]["rules"][rule]["parameter"]


def events_by_video(scores, rule, parameter, settings):
    return {video: RULES[rule](video_scores, parameter, settings) for video, video_scores in scores.items()}


def evaluate_rule(scores, truth, rule, parameter, settings):
    total_seconds = sum(len(video_scores) for video_scores in scores.values()) / settings["fps"]
    predicted = events_by_video(scores, rule, parameter, settings)
    return event_summary(truth, predicted, total_seconds, settings["match_tolerance_s"])


def write_rule_events(cfg, output_dir, scores, rule, parameter, folder_name):
    settings = event_settings(cfg)
    folder = output_dir / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    for video, events in events_by_video(scores, rule, parameter, settings).items():
        write_events(events, folder / f"{video}{cfg['paths']['label_extension']}", cfg["data"]["label_columns"],
                     cfg["data"]["event_csv_decimals"])
    print(f"wrote {len(scores)} event CSVs to {folder}")


def compare_rules(cfg, scores, truth):
    settings = event_settings(cfg)
    summary_rows, per_video = [], {}
    for rule, rule_cfg in cfg["videomae"]["events"]["rules"].items():
        summary, rows = evaluate_rule(scores, truth, rule, rule_cfg["parameter"], settings)
        summary_rows.append({"rule": rule, "title": rule_cfg["title"], "parameter": rule_cfg["parameter"], **summary})
        per_video[rule] = rows
    return pd.DataFrame(summary_rows).set_index("rule"), per_video


def per_video_rule_table(per_video, truth):
    rows = {}
    for video in next(iter(per_video.values())):
        row = {"spasms": len(truth[video])}
        row.update({f"{rule} detected": per_video[rule][video][0] for rule in per_video})
        row.update({f"{rule} false alarms": per_video[rule][video][1] for rule in per_video})
        rows[video] = row
    return pd.DataFrame(rows).T


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    settings = cfg["videomae"]
    outputs = settings["outputs"]
    events, n_frames, table, _ = prepare_data(cfg)
    output_dir = run_dir(cfg)
    oof = load_out_of_fold(cfg, table, output_dir)
    scores = scores_by_video(oof, n_frames, settings["windows"]["num_frames"])
    comparison, per_video = compare_rules(cfg, scores, events)
    write_table(comparison, output_dir / outputs["postprocess_comparison"], index=True)
    write_table(per_video_rule_table(per_video, events), output_dir / outputs["postprocess_per_video"], index=True)
    print(comparison.to_string())

    event_cfg = event_settings(cfg)
    labelled = oof.copy()
    labelled["z"] = labelled.groupby("video").prob.transform(lambda p: robust_z(p.to_numpy(), event_cfg))
    labelled = labelled[labelled.label >= 0]
    print(f"pooled window AUC: raw {window_auc(labelled.label, labelled.prob):.3f}  ->  "
          f"per-video z-scored {window_auc(labelled.label, labelled.z):.3f}")

    curves, sweep_rows = [], []
    for rule, rule_cfg in settings["events"]["rules"].items():
        points = []
        for value in parameter_grid(rule_cfg["sweep"]):
            summary, _ = evaluate_rule(scores, events, rule, value, event_cfg)
            points.append((summary["fa_per_hour"], summary["sensitivity"] * 100))
            sweep_rows.append({"rule": rule, "parameter": value, **summary})
        chosen, _ = evaluate_rule(scores, events, rule, rule_cfg["parameter"], event_cfg)
        curves.append((rule_cfg["title"], points, (chosen["fa_per_hour"], chosen["sensitivity"] * 100),
                       f"{rule}={rule_cfg['parameter']:g}"))
        write_rule_events(cfg, output_dir, scores, rule, rule_cfg["parameter"],
                          outputs["rule_events_dir"].format(rule=rule))
    write_table(pd.DataFrame(sweep_rows), output_dir / outputs["postprocess_sweep"])
    title = f"Sensitivity vs false alarms (out-of-fold, {oof.patient.nunique()} patients)"
    plot_froc(curves, title, output_dir / outputs["postprocess_froc_plot"], cfg["plots"])


if __name__ == "__main__":
    main()
