import warnings
import zipfile

import numpy as np
from scipy import signal

from config import CONFIG, configured_path, output_file
from eeg.recording import FS, bandpass, notch, read_curve

ECG = CONFIG["ecg"]
HR_MIN_BPM, HR_MAX_BPM = ECG["hr_bounds_bpm"]
RR_MIN_S = 60.0 / HR_MAX_BPM
RR_MAX_S = 60.0 / HR_MIN_BPM


def load_ecg():
    curve = CONFIG["recording"]["ecg_curve"]
    with zipfile.ZipFile(configured_path("nspack"), "r") as archive:
        ecg = read_curve(archive, curve)
    print(f"[ECG] curve {curve}: {len(ecg)} samples ({len(ecg) / FS:.1f}s), "
          f"std={ecg.std():.0f}µV, peak={np.abs(ecg).max():.0f}µV")
    return ecg


def preprocess_ecg(ecg, fs):
    return bandpass(notch(ecg, fs), fs, **CONFIG["filters"]["ecg_bandpass"])


def physiological(rr):
    return (rr >= RR_MIN_S) & (rr <= RR_MAX_S)


def detect_r_peaks(ecg_filtered, fs):
    energy_window = int(ECG["energy_window_sec"] * fs)
    smooth = np.convolve(ecg_filtered ** 2, np.ones(energy_window) / energy_window, mode="same")
    threshold = np.percentile(smooth, ECG["threshold_percentile"]) * ECG["threshold_factor"]
    peaks, _ = signal.find_peaks(smooth, height=threshold, distance=int(RR_MIN_S * fs))

    half = int(ECG["refine_halfwidth_sec"] * fs)
    refined = []
    for peak in peaks:
        low, high = max(0, peak - half), min(len(ecg_filtered), peak + half)
        refined.append(low + int(np.argmax(np.abs(ecg_filtered[low:high]))))
    peaks = np.unique(refined)

    if len(peaks) >= ECG["min_peaks"]:
        peaks = peaks[np.concatenate([[True], physiological(np.diff(peaks) / fs)])]

    rr = np.diff(peaks) / fs
    valid = rr[physiological(rr)]
    median_hr = 60.0 / np.median(valid) if len(valid) else float("nan")
    print(f"[ECG] {len(peaks)} R-peaks detected -> median HR {median_hr:.0f} bpm "
          f"({100 * len(valid) / max(len(rr), 1):.0f}% of intervals physiologically valid)")
    return peaks


def build_hr_series(peaks, n_samples, fs):
    if len(peaks) < ECG["min_peaks"]:
        return np.full(n_samples, np.nan), np.array([]), np.array([])
    rr = np.diff(peaks) / fs
    beat_t = peaks[1:] / fs
    keep = physiological(rr)
    rr, beat_t = rr[keep], beat_t[keep]
    if len(rr) < ECG["min_intervals"]:
        return np.full(n_samples, np.nan), rr, beat_t
    hr_beats = 60.0 / rr
    t = np.arange(n_samples) / fs
    return np.interp(t, beat_t, hr_beats, left=hr_beats[0], right=hr_beats[-1]), beat_t, rr


def extract_ecg_features(t_start, t_end, hr_series, beat_t, rr, ecg_filtered, fs, group_sec):
    n = len(hr_series)
    i0, i1 = int(t_start * fs), int(t_end * fs)
    centre = (i0 + i1) // 2
    centre_sec = centre / fs

    group_index = int(t_start // group_sec)
    group_lo = max(0, int(group_index * group_sec * fs))
    group_hi = min(n, int((group_index + 1) * group_sec * fs))

    def context(halfwidth_sec):
        lo = max(group_lo, centre - int(halfwidth_sec * fs))
        hi = min(group_hi, centre + int(halfwidth_sec * fs))
        return hr_series[lo:hi]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        hr_inst = float(np.nanmean(hr_series[i0:i1])) if i1 > i0 else np.nan

        trend = context(ECG["trend_halfwidth_sec"])
        hr_mean = float(np.nanmean(trend)) if len(trend) else np.nan
        if len(trend) > ECG["min_trend_samples"] and np.isfinite(trend).sum() > ECG["min_trend_samples"]:
            tt = np.arange(len(trend)) / fs
            good = np.isfinite(trend)
            hr_slope = float(np.polyfit(tt[good], trend[good], 1)[0])
        else:
            hr_slope = 0.0

        previous = centre - int(ECG["delta_lag_sec"] * fs)
        hr_delta = (float(hr_series[centre] - hr_series[previous])
                    if previous >= group_lo and np.isfinite(hr_series[centre]) and np.isfinite(hr_series[previous])
                    else 0.0)

        in_context = ((beat_t >= max(centre_sec - ECG["hrv_halfwidth_sec"], group_lo / fs))
                      & (beat_t <= min(centre_sec + ECG["hrv_halfwidth_sec"], group_hi / fs)))
        rr_context = rr[in_context]
        if len(rr_context) >= ECG["min_hrv_intervals"]:
            sdnn = float(np.std(rr_context) * 1000.0)
            rmssd = float(np.sqrt(np.mean(np.diff(rr_context) ** 2)) * 1000.0)
        else:
            sdnn, rmssd = 0.0, 0.0

        r_amp = float(np.abs(ecg_filtered[i0:i1]).max()) if i1 > i0 else 0.0

    values = [hr_inst, hr_mean, hr_slope, hr_delta, sdnn, rmssd, r_amp]
    return [value if np.isfinite(value) else 0.0 for value in values]


def build_ecg_matrix(n_samples, window_sec, step_sec, fs, use_cache=True):
    cache_path = output_file("ecg_cache")
    window_samples = int(window_sec * fs)
    starts = range(0, n_samples - window_samples + 1, int(step_sec * fs))
    if use_cache and cache_path.exists():
        cached = np.load(cache_path)
        if cached["X"].shape[0] == len(starts):
            print(f"[ECG] loaded from cache {cache_path}  shape={cached['X'].shape}")
            return cached["X"]

    ecg = load_ecg()
    ecg_filtered = preprocess_ecg(ecg, fs)
    peaks = detect_r_peaks(ecg_filtered, fs)
    hr_series, beat_t, rr = build_hr_series(peaks, len(ecg), fs)

    group_sec = CONFIG["windows"]["group_sec"]
    rows = [extract_ecg_features(start / fs, (start + window_samples) / fs, hr_series, beat_t, rr,
                                 ecg_filtered, fs, group_sec)
            for start in starts]
    X = np.nan_to_num(np.array(rows, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    print(f"[ECG] {X.shape[1]} cardiac features × {X.shape[0]} windows")
    np.savez_compressed(cache_path, X=X, hr_series=hr_series, peaks=peaks)
    print(f"[ECG] cached -> {cache_path}")
    return X
