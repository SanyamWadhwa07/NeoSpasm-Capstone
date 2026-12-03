import argparse
from pathlib import Path

import pandas as pd

from common.labels import merge_intervals, write_events
from common.reporting import write_json, write_table
from common.runtime import resolve_device
from config import add_config_argument, load_config, work_path
from r3d18.dataset import make_loader, predict, video_windows
from r3d18.evaluate import load_trained, resolve_run_dir


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--video", required=True)
    parser.add_argument("--run", default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    outputs = cfg["r3d18"]["outputs"]
    device = resolve_device(cfg["r3d18"]["device"])
    run_dir = resolve_run_dir(cfg, args.run)
    model, checkpoint = load_trained(cfg, run_dir, device)
    settings = checkpoint["settings"]
    video_file = Path(args.video)
    windows = pd.DataFrame(video_windows(video_file.stem, video_file, [], settings["windows"]))
    if windows.empty:
        raise RuntimeError(f"no windows could be read from {video_file}")
    scores, _ = predict(model, make_loader(windows, {video_file.stem: video_file}, settings, False, device), device)
    threshold = checkpoint["threshold"]
    windows["p_spasm"] = scores
    windows["prediction"] = (scores >= threshold).astype(int)
    positive = windows[windows.prediction == 1]
    events = merge_intervals(zip(positive.start_sec, positive.end_sec))
    positive_ratio = float(windows.prediction.mean())
    summary = {"video": video_file.stem, "run": run_dir.name, "threshold": threshold, "windows": len(windows),
               "positive_windows": int(windows.prediction.sum()), "positive_ratio": positive_ratio,
               "mean_spasm_probability": float(scores.mean()),
               "video_prediction": int(positive_ratio >= cfg["r3d18"]["predict"]["video_positive_ratio"])}
    output_dir = work_path(cfg, outputs["work_subdir"], outputs["predictions_dir"], run_dir.name)
    write_table(windows[["start_sec", "end_sec", "p_spasm", "prediction"]],
                output_dir / f"{video_file.stem}{outputs['windows_suffix']}")
    write_events(events, output_dir / f"{video_file.stem}{cfg['paths']['label_extension']}",
                 cfg["data"]["label_columns"], cfg["data"]["event_csv_decimals"])
    write_json(summary, output_dir / f"{video_file.stem}{outputs['summary_suffix']}")
    print(summary)


if __name__ == "__main__":
    main()
