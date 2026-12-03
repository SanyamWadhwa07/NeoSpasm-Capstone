import argparse

import pandas as pd

from common.metrics import match_events, time_on_spasm, window_auc, window_summary
from common.reporting import plot_score_timelines, plot_threshold_sweep, write_json, write_table
from config import add_config_argument, load_config
from videomae.dataset import prepare_data
from videomae.postprocess import (event_settings, evaluate_rule, global_events, parameter_grid, rule_parameter,
                                  scores_by_video, write_rule_events)
from videomae.train import load_out_of_fold, run_dir


def per_video_table(oof, scores, events, threshold, settings):
    rows = []
    for video, group in oof.groupby("video"):
        labelled = group[group.label >= 0]
        predicted = global_events(scores[video], threshold, settings)
        detected, false_alarms = match_events(events[video], predicted, settings["match_tolerance_s"])
        predicted_seconds = sum(end - start for start, end in predicted)
        hit_seconds = time_on_spasm(events[video], predicted, settings["match_tolerance_s"])
        rows.append({"video": video, "fold": int(group.fold.iloc[0]),
                     "duration_s": len(scores[video]) / settings["fps"],
                     "auc": window_auc(labelled.label, labelled.prob),
                     "spasms": len(events[video]), "detected": detected, "false_alarms": false_alarms,
                     "time_precision": hit_seconds / predicted_seconds if predicted_seconds else float("nan"),
                     "max_prob": group.prob.max()})
    return pd.DataFrame(rows).set_index("video")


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
    event_cfg = event_settings(cfg)
    threshold = rule_parameter(cfg, "global")

    windows = window_summary(oof, settings["bootstrap"], settings["seed"])
    at_threshold, _ = evaluate_rule(scores, events, "global", threshold, event_cfg)
    results = {"run": settings["run_name"], "folds": int(oof.fold.nunique()), "threshold": threshold,
               **windows, **at_threshold}
    write_json(results, output_dir / outputs["results"])
    ci_low, ci_high = windows["window_auc_ci"]
    print(f"window-level AUC {windows['window_auc']:.3f} (95% CI {ci_low:.3f}-{ci_high:.3f}, patient bootstrap)  "
          f"PR-AUC {windows['window_pr_auc']:.3f}")
    print(f"event-level @ {threshold}: sensitivity {at_threshold['sensitivity']:.1%} "
          f"({at_threshold['detected']}/{at_threshold['spasms']} spasms), {at_threshold['false_alarms']} false alarms "
          f"= {at_threshold['fa_per_hour']:.1f}/hour, precision {at_threshold['precision']:.1%}, "
          f"time precision {at_threshold['time_precision']:.1%}")

    per_video = per_video_table(oof, scores, events, threshold, event_cfg)
    write_table(per_video, output_dir / outputs["per_video"], index=True)
    sweep = pd.DataFrame([{"threshold": value, **evaluate_rule(scores, events, "global", value, event_cfg)[0]}
                          for value in parameter_grid(settings["events"]["threshold_sweep"])])
    write_table(sweep, output_dir / outputs["threshold_sweep"])
    write_rule_events(cfg, output_dir, scores, "global", threshold, outputs["events_dir"])

    colors, width = cfg["plots"]["colors"], cfg["plots"]["line_width"]
    panels = []
    for video in scores:
        row = per_video.loc[video]
        panels.append({"title": f"{video} - fold {int(row.fold)}, {int(row.detected)}/{int(row.spasms)} spasms detected, "
                                f"{int(row.false_alarms)} false alarms",
                       "truth": events[video], "series": [("Spasm probability", scores[video], colors["primary"], width)],
                       "detections": global_events(scores[video], threshold, event_cfg),
                       "detection_label": "Detected event"})
    plot_score_timelines(panels, threshold, event_cfg["fps"], output_dir / outputs["timelines_plot"], cfg["plots"])
    plot_threshold_sweep(sweep, threshold, output_dir / outputs["threshold_sweep_plot"], cfg["plots"])
    print(per_video.to_string())


if __name__ == "__main__":
    main()
