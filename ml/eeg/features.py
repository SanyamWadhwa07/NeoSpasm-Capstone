import math
import warnings
from collections import Counter

import numpy as np
import pywt
from scipy import signal
from scipy.stats import kurtosis, skew

from config import CONFIG
from eeg.recording import EEG_CHANNELS

FEATURES = CONFIG["features"]
EPSILON = FEATURES["epsilon"]
BANDS = FEATURES["bands"]
SPECTRAL = FEATURES["spectral"]
WAVELET = FEATURES["wavelet"]
SAMPLE_ENTROPY = FEATURES["sample_entropy"]
PERMUTATION_ENTROPY = FEATURES["permutation_entropy"]
PAC = FEATURES["pac"]

TIME_DOMAIN_NAMES = [
    "mean", "std", "min", "max", "p2p", "rms", "line_len",
    "hjorth_act", "hjorth_mob", "hjorth_comp", "skewness", "kurtosis",
]
WAVELET_NAMES = [f"wav_cA{WAVELET['level']}"] + [f"wav_cD{level}" for level in range(WAVELET["level"], 0, -1)]
PER_CHANNEL_NAMES = (
    TIME_DOMAIN_NAMES
    + [f"bp_{band}" for band in BANDS]
    + ["peak_freq", "spec_entropy"]
    + WAVELET_NAMES
    + ["higuchi_fd", "sample_entropy", "perm_entropy"]
    + [f"pac_{coupling}" for coupling in PAC["couplings"]]
)
CROSS_CHANNEL_NAMES = [f"corr_{EEG_CHANNELS[i]}_{EEG_CHANNELS[j]}"
                       for i in range(len(EEG_CHANNELS)) for j in range(i + 1, len(EEG_CHANNELS))]
FEATURE_NAMES = ([f"{channel}_{name}" for channel in EEG_CHANNELS for name in PER_CHANNEL_NAMES]
                 + CROSS_CHANNEL_NAMES + CONFIG["ecg"]["feature_names"])


def in_range(freqs, frequency_range):
    low, high = frequency_range
    return (freqs >= low) & (freqs <= high)


def wavelet_energy_ratios(window):
    coeffs = pywt.wavedec(window, WAVELET["name"], level=WAVELET["level"])
    energies = [np.sum(c ** 2) for c in coeffs]
    total = sum(energies) + EPSILON
    return [energy / total for energy in energies]


def higuchi_fd(window):
    n = len(window)
    x = np.asarray(window, dtype=np.float64)
    curve_lengths = []
    for k in range(1, FEATURES["higuchi_kmax"] + 1):
        lengths_k = []
        for m in range(1, k + 1):
            idxs = np.arange(m - 1, n, k)
            if len(idxs) < 2:
                continue
            lengths_k.append(np.sum(np.abs(np.diff(x[idxs]))) * (n - 1) / (k * (len(idxs) - 1)) / k)
        if lengths_k:
            curve_lengths.append(np.mean(lengths_k))
    if len(curve_lengths) < 2:
        return 0.0
    ks = np.arange(1, len(curve_lengths) + 1, dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        slope = np.polyfit(np.log(ks), np.log(np.array(curve_lengths) + EPSILON), 1)[0]
    return float(slope)


def sample_entropy(window):
    m = SAMPLE_ENTROPY["m"]
    w = window[:SAMPLE_ENTROPY["max_samples"]].astype(np.float64)
    n = len(w)
    r = SAMPLE_ENTROPY["r_factor"] * np.std(w)
    if r <= 0 or n <= m + 2:
        return 0.0
    templates = np.array([w[i:i + m] for i in range(n - m)])
    matches_m = np.abs(templates[:, None, :] - templates[None, :, :]).max(axis=2) < r
    np.fill_diagonal(matches_m, False)
    b = matches_m.sum()
    templates_next = np.array([w[i:i + m + 1] for i in range(n - m - 1)])
    if len(templates_next) == 0 or b == 0:
        return 0.0
    matches_next = np.abs(templates_next[:, None, :] - templates_next[None, :, :]).max(axis=2) < r
    np.fill_diagonal(matches_next, False)
    a = matches_next.sum()
    return float(-np.log((a + EPSILON) / (b + EPSILON)))


def permutation_entropy(window):
    order = PERMUTATION_ENTROPY["order"]
    n = len(window)
    if n < order:
        return 0.0
    patterns = [tuple(np.argsort(window[i:i + order]).tolist()) for i in range(n - order + 1)]
    total = len(patterns)
    counts = Counter(patterns)
    entropy = -sum((c / total) * np.log2(c / total + PERMUTATION_ENTROPY["epsilon"]) for c in counts.values())
    if PERMUTATION_ENTROPY["normalize"]:
        return float(entropy / np.log2(math.factorial(order)))
    return float(entropy)


def phase_amplitude_coupling(window, fs, phase_band, amplitude_band):
    nyquist = fs / 2.0
    b, a = signal.butter(PAC["filter_order"], [phase_band[0] / nyquist, phase_band[1] / nyquist], btype="band")
    low = signal.filtfilt(b, a, window)
    b, a = signal.butter(PAC["filter_order"], [amplitude_band[0] / nyquist, amplitude_band[1] / nyquist], btype="band")
    high = signal.filtfilt(b, a, window)
    phase = np.angle(signal.hilbert(low))
    amplitude = np.abs(signal.hilbert(high))
    return float(np.abs(np.mean(amplitude * np.exp(1j * phase))))


def extract_channel_features(window, fs):
    mean_ = float(np.mean(window))
    std_ = float(np.std(window)) + EPSILON
    min_ = float(np.min(window))
    max_ = float(np.max(window))
    d1 = np.diff(window)
    d2 = np.diff(d1)
    activity = float(np.var(window))
    mobility = float(np.sqrt(np.var(d1) / activity)) if activity > 0 else 0.0
    mobility_d1 = float(np.sqrt(np.var(d2) / np.var(d1))) if np.var(d1) > 0 else 0.0
    complexity = mobility_d1 / mobility if mobility > 0 else 0.0
    time_domain = [
        mean_, std_, min_, max_, max_ - min_,
        float(np.sqrt(np.mean(window ** 2))),
        float(np.sum(np.abs(d1))),
        activity, mobility, complexity,
        float(skew(window)) if std_ > 0 else 0.0,
        float(kurtosis(window)) if std_ > 0 else 0.0,
    ]

    freqs, psd = signal.welch(window, fs, nperseg=min(len(window), SPECTRAL["welch_nperseg_max"]))
    total_mask = in_range(freqs, SPECTRAL["total_power_range_hz"])
    total_power = float(np.trapezoid(psd[total_mask], freqs[total_mask])) + EPSILON
    spectral = []
    for low, high in BANDS.values():
        band_mask = (freqs >= low) & (freqs < high)
        spectral.append(float(np.trapezoid(psd[band_mask], freqs[band_mask])) / total_power)
    peak_mask = in_range(freqs, SPECTRAL["peak_frequency_range_hz"])
    spectral.append(float(freqs[peak_mask][np.argmax(psd[peak_mask])]) if peak_mask.any() else 0.0)

    psd_in_range = psd[total_mask]
    psd_prob = psd_in_range / (psd_in_range.sum() + EPSILON)
    spectral_entropy = float(-np.sum(psd_prob * np.log2(psd_prob + EPSILON)))

    pac = [phase_amplitude_coupling(window, fs, coupling["phase_hz"], coupling["amplitude_hz"])
           for coupling in PAC["couplings"].values()]

    return (time_domain + spectral + [spectral_entropy] + wavelet_energy_ratios(window)
            + [higuchi_fd(window), sample_entropy(window), permutation_entropy(window)] + pac)


def cross_channel_features(windows_by_channel):
    matrix = np.array(list(windows_by_channel.values()))
    corr = np.corrcoef(matrix)
    return list(corr[np.triu_indices(len(windows_by_channel), k=1)])
