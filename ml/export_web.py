import json

import numpy as np
from scipy import signal
from sklearn.base import clone

from config import CONFIG, configured_path, model_entry
from ecg.ecg import load_ecg, preprocess_ecg
from eeg.recording import FILTERS, FS, SCALP_CHANNELS, bandpass, load_eeg, load_timestamps, notch
from eeg.windows import load_dataset_features
from evaluation.cv import make_cv
from models.registry import load_module

EXPORT = CONFIG["web_export"]
WINDOWS = CONFIG["windows"]


def display_channels(eeg):
    band = FILTERS["eeg_bandpass"]
    return [signal.detrend(bandpass(notch(eeg[name], FS), FS, **band), type="linear") for name in SCALP_CHANNELS]


def out_of_fold_probabilities(X, y, groups):
    pipeline = load_module(model_entry(EXPORT["model"])).build_pipeline(y)
    prob = np.zeros(len(y))
    for train_idx, val_idx in make_cv().split(X, y, groups):
        fitted = clone(pipeline).fit(X[train_idx], y[train_idx])
        prob[val_idx] = fitted.predict_proba(X[val_idx])[:, 1]
    return prob


def main():
    channels = display_channels(load_eeg()) + [preprocess_ecg(load_ecg(), FS)]
    counts = np.clip(np.round(np.stack(channels) / EXPORT["microvolts_per_count"]), -32768, 32767).astype("<i2")
    X, y, groups = load_dataset_features()
    prob = out_of_fold_probabilities(X, y, groups)

    out_dir = configured_path("web_data")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts.tofile(out_dir / EXPORT["signals_file"])
    meta = {
        "samplingRateHz": FS,
        "nSamples": int(counts.shape[1]),
        "channels": SCALP_CHANNELS + [EXPORT["ecg_label"]],
        "microvoltsPerCount": EXPORT["microvolts_per_count"],
        "bandpassHz": [FILTERS["eeg_bandpass"]["low_hz"], FILTERS["eeg_bandpass"]["high_hz"]],
        "notchHz": FILTERS["line_noise"]["frequency_hz"],
        "spasms": [[float(start), float(end)] for start, end in load_timestamps()],
        "model": {
            "name": model_entry(EXPORT["model"])["name"],
            "windowSec": WINDOWS["window_sec"],
            "stepSec": WINDOWS["step_sec"],
            "threshold": CONFIG["cv"]["decision_threshold"],
            "probabilities": [round(float(p), 4) for p in prob],
        },
    }
    (out_dir / EXPORT["meta_file"]).write_text(json.dumps(meta), encoding="utf-8")
    print(f"[Export] {counts.shape[0]} channels × {counts.shape[1]} samples, {len(prob)} window probabilities -> {out_dir}")


if __name__ == "__main__":
    main()
