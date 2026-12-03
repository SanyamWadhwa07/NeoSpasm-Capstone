import re
import zipfile

import numpy as np
import pandas as pd
from scipy import signal

from config import CONFIG, configured_path

RECORDING = CONFIG["recording"]
FILTERS = CONFIG["filters"]
FS = RECORDING["sampling_rate_hz"]
CHANNEL_MAP = {**RECORDING["scalp_channels"], **RECORDING["ear_channels"]}
EEG_CHANNELS = list(CHANNEL_MAP.values())
SCALP_CHANNELS = list(RECORDING["scalp_channels"].values())


def read_curve(archive, curve):
    key = RECORDING["curve_key_format"].format(guid=RECORDING["guid"], curve=curve)
    samples = np.frombuffer(archive.read(key), dtype=RECORDING["sample_dtype"])
    return samples.copy().astype(np.float64) * RECORDING["microvolts_per_unit"]


def load_eeg():
    with zipfile.ZipFile(configured_path("nspack"), "r") as archive:
        eeg = {name: read_curve(archive, curve) for curve, name in CHANNEL_MAP.items()}
    n_samples = len(next(iter(eeg.values())))
    print(f"[Load] {len(eeg)} EEG channels × {n_samples} samples  ({n_samples / FS:.1f}s @ {FS}Hz)")
    excluded = ", ".join(f"{name} (curve {curve})" for curve, name in RECORDING["dead_curves"].items())
    print(f"[Load] excluded dead electrodes: {excluded}")
    return eeg


def parse_time(value):
    text = str(value).strip().lower().replace("sec", "").replace("min", "m").replace(" ", "")
    seconds_only = re.match(r"^(\d+\.?\d*)s?$", text)
    if seconds_only:
        return float(seconds_only.group(1))
    minutes_seconds = re.match(r"^(\d+\.?\d*)m(\d+\.?\d*)s?$", text)
    if minutes_seconds:
        return float(minutes_seconds.group(1)) * 60 + float(minutes_seconds.group(2))
    raise ValueError(f"Cannot parse time: '{text}'")


def load_timestamps():
    columns = CONFIG["annotations"]
    table = pd.read_excel(configured_path("annotations"), sheet_name=columns["sheet"])
    intervals = [(parse_time(row[columns["start_column"]]), parse_time(row[columns["end_column"]]))
                 for _, row in table.iterrows()]
    print(f"[Load] {len(intervals)} spasm intervals  ({intervals[0][0]:.1f}s -> {intervals[-1][1]:.1f}s)")
    return intervals


def notch(samples, fs):
    line_noise = FILTERS["line_noise"]
    b, a = signal.iirnotch(line_noise["frequency_hz"] / (fs / 2), line_noise["quality_factor"])
    return signal.filtfilt(b, a, samples)


def bandpass(samples, fs, low_hz, high_hz, order):
    nyquist = fs / 2.0
    b, a = signal.butter(order, [low_hz / nyquist, high_hz / nyquist], btype="band")
    return signal.filtfilt(b, a, samples)


def apply_car(eeg):
    scalp = [channel for channel in eeg if channel in SCALP_CHANNELS]
    average = np.mean(np.stack([eeg[channel] for channel in scalp], axis=0), axis=0)
    return {channel: eeg[channel] - average for channel in eeg}


def preprocess_eeg(eeg):
    band = FILTERS["eeg_bandpass"]
    clean = {}
    for name, samples in eeg.items():
        samples = notch(samples, FS)
        samples = bandpass(samples, FS, **band)
        clean[name] = signal.detrend(samples, type="linear")
    clean = apply_car(clean)
    print(f"[Prep] Notch {FILTERS['line_noise']['frequency_hz']:g}Hz + bandpass "
          f"{band['low_hz']:g}-{band['high_hz']:g}Hz + detrend + CAR "
          f"(average over {len(SCALP_CHANNELS)} scalp electrodes) -> {len(clean)} channels")
    return clean
