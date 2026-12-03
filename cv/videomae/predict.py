import argparse
from pathlib import Path

from common.labels import write_events
from common.runtime import resolve_device
from common.windows import window_starts
from config import add_config_argument, load_config
from videomae.dataset import InputPreparer, window_clips
from videomae.ensemble import load_probe, predict_logreg, video_embeddings
from videomae.frames import extract_video_frames, section_path
from videomae.model import load_frozen_backbone, load_trained, predict_clips
from videomae.postprocess import RULES, event_settings, frame_scores, rule_parameter
from videomae.train import batch_size_for, run_dir


def detect_spasms(cfg, video_file, device, use_ensemble):
    settings = cfg["videomae"]
    windows, training = settings["windows"], settings["training"]
    output_dir = run_dir(cfg)
    frames = extract_video_frames(cfg, video_file)
    starts = window_starts(len(frames), windows["num_frames"], windows["stride_frames"])
    batch_size = batch_size_for(cfg, device) * training["eval_batch_multiplier"]
    model = load_trained(cfg, output_dir / settings["outputs"]["final_adapter"], device)
    probabilities = predict_clips(model, window_clips(frames, starts, windows["num_frames"], batch_size),
                                  InputPreparer(cfg, device), device, training["mixed_precision"],
                                  training["tta_hflip"])
    if use_ensemble:
        probe = load_probe(output_dir / settings["outputs"]["probe_final"])
        _, embeddings = video_embeddings(cfg, load_frozen_backbone(cfg, device), frames, device)
        weight = settings["probe"]["ensemble_weight"]
        probabilities = weight * probabilities + (1 - weight) * predict_logreg(probe, embeddings)
    scores = frame_scores(len(frames), starts, probabilities, windows["num_frames"])
    rule = settings["predict"]["rule"]
    return RULES[rule](scores, rule_parameter(cfg, rule), event_settings(cfg)), scores


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--video", required=True)
    parser.add_argument("--ensemble", action="store_true")
    args = parser.parse_args()
    cfg = load_config(args.config)
    device = resolve_device(cfg["videomae"]["device"])
    video_file = Path(args.video)
    events, _ = detect_spasms(cfg, video_file, device, args.ensemble)
    output_dir = section_path(cfg, cfg["videomae"]["outputs"]["predictions_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"{video_file.stem}{cfg['paths']['label_extension']}"
    write_events(events, target, cfg["data"]["label_columns"], cfg["data"]["event_csv_decimals"])
    print(f"{len(events)} events written to {target}")
    for start, end in events:
        print(f"  {start:.1f}s - {end:.1f}s")


if __name__ == "__main__":
    main()
