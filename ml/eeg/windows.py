import numpy as np

from config import CONFIG, output_file
from ecg.ecg import build_ecg_matrix
from eeg.features import cross_channel_features, extract_channel_features
from eeg.recording import FS, load_eeg, load_timestamps, preprocess_eeg

WINDOWS = CONFIG["windows"]
AUGMENTATION = CONFIG["augmentation"]
WINDOW_SAMPLES = int(WINDOWS["window_sec"] * FS)
STEP_SAMPLES = int(WINDOWS["step_sec"] * FS)


def window_starts(n_samples):
    return range(0, n_samples - WINDOW_SAMPLES + 1, STEP_SAMPLES)


def sample_labels(n_samples, spasm_intervals):
    labels = np.zeros(n_samples, dtype=int)
    for start_sec, end_sec in spasm_intervals:
        start = max(0, int((start_sec - WINDOWS["pre_spasm_sec"]) * FS))
        end = min(n_samples, int(end_sec * FS))
        labels[start:end] = 1
    return labels


def window_groups(n_windows):
    return np.array([int(i * WINDOWS["step_sec"] // WINDOWS["group_sec"]) for i in range(n_windows)])


def describe_labels(y):
    n_spasm = y.sum()
    return f"spasm={n_spasm} [{100 * n_spasm / len(y):.1f}%]  non-spasm={len(y) - n_spasm}"


def build_feature_matrix(eeg, spasm_intervals):
    channels = list(eeg.keys())
    n_samples = len(eeg[channels[0]])
    labels = sample_labels(n_samples, spasm_intervals)

    X, y = [], []
    for start in window_starts(n_samples):
        end = start + WINDOW_SAMPLES
        windows_by_channel = {channel: eeg[channel][start:end] for channel in channels}
        per_channel = []
        for channel in channels:
            per_channel.extend(extract_channel_features(windows_by_channel[channel], FS))
        X.append(per_channel + cross_channel_features(windows_by_channel))
        y.append(int(labels[start:end].any()))

    X = np.nan_to_num(np.array(X, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y = np.array(y, dtype=int)
    groups = window_groups(len(y))

    X_ecg = build_ecg_matrix(n_samples, WINDOWS["window_sec"], WINDOWS["step_sec"], FS)
    assert X_ecg.shape[0] == X.shape[0], f"ECG/EEG window mismatch: {X_ecg.shape[0]} vs {X.shape[0]}"
    X = np.hstack([X, X_ecg])

    print(f"[Features] {X.shape[1]} features × {len(y)} windows  ({describe_labels(y)})")
    return X, y, groups


def build_raw_windows(eeg, spasm_intervals):
    channels = list(eeg.keys())
    n_samples = len(eeg[channels[0]])
    labels = sample_labels(n_samples, spasm_intervals)

    X_raw, y = [], []
    for start in window_starts(n_samples):
        end = start + WINDOW_SAMPLES
        X_raw.append(np.stack([eeg[channel][start:end] for channel in channels], axis=0))
        y.append(int(labels[start:end].any()))

    X_raw = np.array(X_raw, dtype=np.float32)
    y = np.array(y, dtype=int)
    groups = window_groups(len(y))
    print(f"[RawWin] {X_raw.shape} — {describe_labels(y)}")
    return X_raw, y, groups


def augment_spasm_windows(X_spasm, factor):
    rng = np.random.default_rng(CONFIG["random_state"])
    low_scale, high_scale = AUGMENTATION["scale_range"]
    max_shift = AUGMENTATION["max_shift_samples"]
    augmented = [X_spasm]
    n = X_spasm.shape[0]
    for _ in range(factor - 1):
        x = X_spasm.copy()
        x += rng.normal(0, AUGMENTATION["noise_std_fraction"] * x.std(), x.shape).astype(np.float32)
        x *= rng.uniform(low_scale, high_scale, (n, 1, 1)).astype(np.float32)
        shift = rng.integers(-max_shift, max_shift + 1, n)
        x = np.stack([np.roll(x[i], shift[i], axis=-1) for i in range(n)])
        augmented.append(x)
    return np.concatenate(augmented, axis=0)


def with_augmented_spasms(X, y, factor):
    X_aug = augment_spasm_windows(X[np.where(y == 1)[0]], factor)
    return np.concatenate([X, X_aug], axis=0), np.concatenate([y, np.ones(len(X_aug), dtype=int)], axis=0)


def fit_raw_scaler(X_raw, idx=None):
    subset = X_raw if idx is None else X_raw[idx]
    mu = subset.mean(axis=(0, 2), keepdims=True)
    std = subset.std(axis=(0, 2), keepdims=True) + CONFIG["raw_scaler_epsilon"]
    return mu, std


def apply_raw_scaler(X_raw, mu, std):
    return (X_raw - mu) / std


def load_cached(cache_name, build, label, use_cache):
    cache_path = output_file(cache_name)
    if use_cache and cache_path.exists():
        cached = np.load(cache_path)
        print(f"[Cache] Loaded {label} from {cache_path}  shape={cached['X'].shape}")
        return cached["X"], cached["y"], cached["groups"]
    X, y, groups = build(preprocess_eeg(load_eeg()), load_timestamps())
    np.savez_compressed(cache_path, X=X, y=y, groups=groups)
    print(f"[Cache] Saved {label} to {cache_path}")
    return X, y, groups


def load_dataset_features(use_cache=True):
    return load_cached("features_cache", build_feature_matrix, "features", use_cache)


def load_dataset_raw(use_cache=True):
    return load_cached("raw_cache", build_raw_windows, "raw windows", use_cache)


def load_datasets():
    return {"features": load_dataset_features(), "raw": load_dataset_raw()}
