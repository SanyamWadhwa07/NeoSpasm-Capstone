"""
preprocessing.py
================
Shared preprocessing pipeline for all EEG spasm detection models.

Exports:
  load_dataset_features()  → X_feat, y, groups   (for classical ML)
  load_dataset_raw()       → X_raw,  y, groups   (for deep learning, shape: N×C×T)
  FEATURE_NAMES            → list of feature names
  EEG_CHANNELS             → list of channel names
  FS, WINDOW_SEC, STEP_SEC → recording constants
  eval_cv()                → standardised cross-val helper
"""

import zipfile
import re
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import signal
from scipy.stats import skew, kurtosis
import pywt

from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.base import clone
from sklearn.metrics import (
    classification_report, confusion_matrix,
    roc_auc_score, f1_score, accuracy_score,
    precision_score, recall_score
)

# ----------------------------------------------
# CONSTANTS
# ----------------------------------------------
EEG_FILE  = "d:/Infantile/data/eeg/raw/eeg.nspack"
XLSX_FILE = "d:/Infantile/data/eeg/raw/spasms time stamp.xlsx"

FS          = 200       # Hz
WINDOW_SEC  = 1.0       # seconds per window
STEP_SEC    = 0.5       # step (50 % overlap)
PRE_SPASM   = 0.0       # extra seconds before spasm to label as spasm
RANDOM_STATE = 42

GUID = "c0d7a9a7-fab6-465f-ac84-4814d7c00192"

# ----------------------------------------------
# CHANNEL MAP  — corrected against the recording's own Montage manager
# ----------------------------------------------
# The previous map (AF7/AF3/F7/F3/FT7/FC3/CP3/CP4/TP8/P3/P4/T6) was hand-written
# and wrong: almost none of those electrodes were placed. The montage in the
# Neurosoft software ("Pediatric EMG", 20 derivations) shows the real set:
#     FP1 FP2 FZ A1 T3 C3 CZ C4 T4 A2 PZ O1 O2   (13 EEG)  + ECG + EMG[E1]
# which matches the 14 signal-carrying curves exactly.
#
# Two electrodes are DEAD — flat (1-sec std = 0.000 uV) for ~99 % of the
# recording, carrying only sporadic artifact spikes:
#     curve 21 (C4): signal in   9/836 s (1.1 %)
#     curve 34 (CZ): signal in  11/836 s (1.3 %)
# They are excluded. This is invisible in the clinical display because bipolar
# derivations subtract: with C4 dead, "FP2-C4" still shows FP2 and looks normal.
# Leaving them in was actively harmful — after CAR a dead channel becomes the
# inverted average of every other channel (r = +0.53), i.e. 29 features per
# window of pure crosstalk, plus their artifact spikes (up to 4002 uV) were
# being smeared into every channel through the common average.
DEAD_CURVES = {21: 'C4', 34: 'CZ'}

# Scalp EEG electrodes actually used for features and for the common average.
SCALP_MAP = {
    16: 'FP1', 17: 'FP2',
    20: 'C3',
    24: 'T3',  25: 'T4',
    28: 'O1',  29: 'O2',
    33: 'FZ',  35: 'PZ',
}
# Ear reference electrodes. Recorded, but NOT scalp EEG — they are kept out of
# the Common Average Reference (averaging references into a CAR is incorrect)
# while still being available as channels.
EAR_MAP = {38: 'A1', 39: 'A2'}

CHANNEL_MAP = {**SCALP_MAP, **EAR_MAP}          # 11 usable EEG channels
EEG_CHANNELS = list(CHANNEL_MAP.values())
SCALP_CHANNELS = list(SCALP_MAP.values())        # 9 -> used for CAR

# Curve 37 is the ECG lead, NOT "P3". Confirmed against the software: median
# HR 140 bpm (block trend 143->148->140->132->119->130) vs the display's
# 128-147 bpm, amplitude 1212 uV std / 6269 uV peak (ECG scale, not EEG), and
# correlation <=0.07 with every EEG curve (electrically independent).
ECG_CURVE = 37

# EMG[E1] is enabled in the montage but was never recorded: its curve is all
# 0x00 bytes and the EMG row is flat in the clinical display. No EMG features
# are possible from this recording.
EMG_CURVE = None

# Feature names: 29 per channel × 11 channels + 55 cross-channel + 7 ECG = 381
_PER_CH_NAMES = [
    'mean', 'std', 'min', 'max', 'p2p', 'rms', 'line_len',
    'hjorth_act', 'hjorth_mob', 'hjorth_comp', 'skewness', 'kurtosis',
    'bp_delta', 'bp_theta', 'bp_alpha', 'bp_beta', 'bp_gamma', 'peak_freq',
    'spec_entropy',
    'wav_cA4', 'wav_cD4', 'wav_cD3', 'wav_cD2', 'wav_cD1',
    'higuchi_fd', 'sample_entropy',
    'perm_entropy',
    'pac_theta_gamma', 'pac_alpha_gamma',
]
# Cardiac features come from the separate ECG pipeline (src/ecg_processing.py).
# They are kept in their own module because ECG needs a different filter band
# (5-35 Hz for QRS), different artifact rejection, and a longer time scale than
# the 1-second EEG window.
from ecg_processing import ECG_FEATURE_NAMES as _ECG_NAMES, build_ecg_matrix

FEATURE_NAMES = [f'{ch}_{f}' for ch in list(CHANNEL_MAP.values()) for f in _PER_CH_NAMES]
_chs = list(CHANNEL_MAP.values())
FEATURE_NAMES += [f'corr_{_chs[i]}_{_chs[j]}'
                  for i in range(len(_chs)) for j in range(i+1, len(_chs))]
FEATURE_NAMES += _ECG_NAMES

BANDS = {
    'delta': (1, 4),     # low edge follows the 1 Hz high-pass (was 0.5, drift-contaminated)
    'theta': (4, 8),
    'alpha': (8, 13),
    'beta':  (13, 30),
    'gamma': (30, 45),   # kept clear of the 48 Hz bandpass edge (was 30-40 vs a 40 Hz filter)
}


# ----------------------------------------------
# 1. LOAD
# ----------------------------------------------
def _read_curve(z, num):
    key = f"NSData/{GUID}_NeuroSoft.Curves.Curve.{num}.nscurve"
    return np.frombuffer(z.read(key), dtype=np.float32).copy().astype(np.float64) * 1e6  # → µV


def load_eeg(path=EEG_FILE):
    eeg = {}
    with zipfile.ZipFile(path, 'r') as z:
        for num, name in CHANNEL_MAP.items():
            eeg[name] = _read_curve(z, num)
    n_samp = len(next(iter(eeg.values())))
    print(f"[Load] {len(eeg)} EEG channels × {n_samp} samples  ({n_samp/FS:.1f}s @ {FS}Hz)")
    print(f"[Load] excluded dead electrodes: "
          f"{', '.join(f'{v} (curve {k})' for k, v in DEAD_CURVES.items())}")
    return eeg




def _parse_time(s):
    s = str(s).strip().lower().replace('sec', '').replace('min', 'm').replace(' ', '')
    m = re.match(r'^(\d+\.?\d*)s?$', s)
    if m:
        return float(m.group(1))
    m = re.match(r'^(\d+\.?\d*)m(\d+\.?\d*)s?$', s)
    if m:
        return float(m.group(1)) * 60 + float(m.group(2))
    raise ValueError(f"Cannot parse time: '{s}'")


def load_timestamps(path=XLSX_FILE):
    df = pd.read_excel(path, sheet_name='Sheet1')
    intervals = []
    for _, row in df.iterrows():
        intervals.append((_parse_time(row['spasm start']), _parse_time(row['spasm end'])))
    print(f"[Load] {len(intervals)} spasm intervals  ({intervals[0][0]:.1f}s -> {intervals[-1][1]:.1f}s)")
    return intervals


# ----------------------------------------------
# 2. PREPROCESSING
# ----------------------------------------------
def _notch(arr, fs=FS, freq=50.0, q=30.0):
    b, a = signal.iirnotch(freq / (fs / 2), q)
    return signal.filtfilt(b, a, arr)


def _bandpass(arr, fs=FS, low=1.0, high=48.0, order=4):
    """1-48 Hz. The low edge was raised 0.5 -> 1.0 Hz to match the clinical
    display setting (LFF/HPF = 1 Hz) and because sub-1 Hz drift dominated the
    old delta band: measured on this recording, 61 % of 0.5-4 Hz power sat in
    0.5-1 Hz — i.e. most of the reported 'delta dominance' was drift the
    clinician never even sees, not neural delta."""
    nyq = fs / 2.0
    b, a = signal.butter(order, [low / nyq, high / nyq], btype='band')
    return signal.filtfilt(b, a, arr)


def _detrend(arr):
    return signal.detrend(arr, type='linear')


def _apply_car(eeg):
    """Common Average Reference.

    The average is taken over SCALP electrodes only. Two corrections vs before:
      * the ear references A1/A2 are no longer averaged in (they are not scalp
        EEG, and folding references into a CAR is incorrect);
      * the two dead electrodes (C4, CZ) are gone entirely — previously their
        sporadic artifact spikes, up to 4002 µV, were divided across the montage
        and subtracted from every channel (~308 µV of injected artifact at the
        worst sample).
    A1/A2 still get the CAR subtracted so all channels share one reference.
    """
    scalp = [ch for ch in eeg if ch in SCALP_CHANNELS]
    avg = np.mean(np.stack([eeg[ch] for ch in scalp], axis=0), axis=0)
    return {ch: eeg[ch] - avg for ch in eeg}


def preprocess_eeg(eeg):
    """Notch 50 Hz -> bandpass 1-48 Hz -> linear detrend -> CAR (per channel).

    Upper cutoff is 48 Hz (not 40 Hz) so the 30-45 Hz gamma feature band sits
    well inside the passband instead of overlapping the filter's own roll-off.
    Lower cutoff is 1 Hz (not 0.5 Hz) to match the clinical display and drop the
    sub-1 Hz drift that was supplying most of the apparent 'delta dominance'.
    """
    clean = {}
    for name, arr in eeg.items():
        arr = _notch(arr)
        arr = _bandpass(arr)
        arr = _detrend(arr)
        clean[name] = arr
    clean = _apply_car(clean)
    print(f"[Prep] Notch 50Hz + bandpass 1-48Hz + detrend + CAR "
          f"(average over {len(SCALP_CHANNELS)} scalp electrodes) -> {len(clean)} channels")
    return clean


# ----------------------------------------------
# 3. FEATURE EXTRACTION  (per-channel window)
# ----------------------------------------------
def _wavelet_features(win, wavelet='db4', level=4):
    """Energy ratio per DWT sub-band (approximation + details)."""
    coeffs = pywt.wavedec(win, wavelet, level=level)
    energies = [np.sum(c ** 2) for c in coeffs]
    total = sum(energies) + 1e-10
    return [e / total for e in energies]   # level+1 values


def _higuchi_fd(win, kmax=10):
    """Higuchi fractal dimension — captures EEG complexity."""
    N = len(win)
    L = []
    x = np.asarray(win, dtype=np.float64)
    for k in range(1, kmax + 1):
        Lk = []
        for m in range(1, k + 1):
            idxs = np.arange(m - 1, N, k)
            if len(idxs) < 2:
                continue
            Lmk = np.sum(np.abs(np.diff(x[idxs]))) * (N - 1) / (k * (len(idxs) - 1)) / k
            Lk.append(Lmk)
        if Lk:
            L.append(np.mean(Lk))
    if len(L) < 2:
        return 0.0
    ks = np.arange(1, len(L) + 1, dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fd = np.polyfit(np.log(ks), np.log(np.array(L) + 1e-10), 1)[0]
    return float(fd)


def _sample_entropy(win, m=2, r_factor=0.2, max_n=100):
    """Vectorised sample entropy — O(N²) but fully NumPy.
    max_n=100 (was 50): SampEn needs roughly N>=100 to be a stable estimate;
    50 samples (0.25s) was mostly noise. 100 is a compromise with the O(N^2) cost."""
    w = win[:max_n].astype(np.float64)
    N = len(w)
    r = r_factor * np.std(w)
    if r <= 0 or N <= m + 2:
        return 0.0
    # Templates of length m
    T = np.array([w[i:i + m] for i in range(N - m)])       # (N-m, m)
    diff = np.abs(T[:, None, :] - T[None, :, :])            # (N-m, N-m, m)
    match_B = diff.max(axis=2) < r                          # (N-m, N-m)
    np.fill_diagonal(match_B, False)
    B = match_B.sum()
    # Templates of length m+1
    T1 = np.array([w[i:i + m + 1] for i in range(N - m - 1)])
    if len(T1) == 0 or B == 0:
        return 0.0
    diff1 = np.abs(T1[:, None, :] - T1[None, :, :])
    match_A = diff1.max(axis=2) < r
    np.fill_diagonal(match_A, False)
    A = match_A.sum()
    return float(-np.log((A + 1e-10) / (B + 1e-10)))


def _permutation_entropy(win, m=3, normalize=True):
    """Permutation entropy (Bandt & Pompe 2002) — robust complexity in short EEG windows."""
    import math
    from collections import Counter
    N = len(win)
    if N < m:
        return 0.0
    patterns = [tuple(np.argsort(win[i:i + m]).tolist()) for i in range(N - m + 1)]
    total    = len(patterns)
    counts   = Counter(patterns)
    pe = -sum((c / total) * np.log2(c / total + 1e-12) for c in counts.values())
    return float(pe / np.log2(math.factorial(m))) if normalize else float(pe)


def _pac_feature(win, fs, lo_band, hi_band):
    """Mean Vector Length PAC: coupling between lo_band phase and hi_band amplitude."""
    nyq = fs / 2.0
    try:
        b, a  = signal.butter(4, [lo_band[0] / nyq, lo_band[1] / nyq], btype='band')
        lo    = signal.filtfilt(b, a, win)
        b, a  = signal.butter(4, [hi_band[0] / nyq, hi_band[1] / nyq], btype='band')
        hi    = signal.filtfilt(b, a, win)
        phase = np.angle(signal.hilbert(lo))
        amp   = np.abs(signal.hilbert(hi))
        mvl   = float(np.abs(np.mean(amp * np.exp(1j * phase))))
    except Exception:
        mvl = 0.0
    return mvl


def extract_channel_features(win, fs=FS):
    """
    Extract 29 features from one channel window.

    Time-domain (12):      mean, std, min, max, p2p, rms, line_len,
                           hjorth_act, hjorth_mob, hjorth_comp, skewness, kurtosis
    Spectral (6):          relative band power delta/theta/alpha/beta/gamma + peak_freq
    Spectral entropy (1):  Shannon entropy of normalised PSD (log2, discrete)
    Wavelet (5):           DWT energy ratios (db4 level-4: cA4,cD4,cD3,cD2,cD1)
    Complexity (2):        Higuchi FD, sample entropy
    Permutation entropy(1):Bandt & Pompe PE (m=3, normalised)
    PAC (2):               theta(4-8Hz)->gamma(30-40Hz) MVL,
                           alpha(8-13Hz)->gamma(30-40Hz) MVL
    Total: 12 + 6 + 1 + 5 + 2 + 1 + 2 = 29 per channel
    """
    n = len(win)

    # -- Time-domain -------------------------------------
    mean_  = float(np.mean(win))
    std_   = float(np.std(win)) + 1e-10
    mn_    = float(np.min(win))
    mx_    = float(np.max(win))
    p2p    = mx_ - mn_
    rms    = float(np.sqrt(np.mean(win ** 2)))
    line   = float(np.sum(np.abs(np.diff(win))))
    d1     = np.diff(win)
    d2     = np.diff(d1)
    act    = float(np.var(win))
    mob    = float(np.sqrt(np.var(d1) / act)) if act > 0 else 0.0
    mob_d1 = float(np.sqrt(np.var(d2) / np.var(d1))) if np.var(d1) > 0 else 0.0
    comp   = mob_d1 / mob if mob > 0 else 0.0
    sk     = float(skew(win)) if std_ > 0 else 0.0
    kurt_  = float(kurtosis(win)) if std_ > 0 else 0.0

    td = [mean_, std_, mn_, mx_, p2p, rms, line, act, mob, comp, sk, kurt_]

    # -- Spectral -----------------------------------------
    freqs, psd = signal.welch(win, fs, nperseg=min(n, 256))
    mask_full = (freqs >= 0.5) & (freqs <= 48)
    total_pow = float(np.trapezoid(psd[mask_full], freqs[mask_full])) + 1e-10
    fd_feats = []
    for lo, hi in BANDS.values():
        mask = (freqs >= lo) & (freqs < hi)
        bp   = float(np.trapezoid(psd[mask], freqs[mask]))
        fd_feats.append(bp / total_pow)
    # peak frequency
    mask30 = (freqs >= 0.5) & (freqs <= 30)
    peak_f = float(freqs[mask30][np.argmax(psd[mask30])]) if mask30.any() else 0.0
    fd_feats.append(peak_f)  # 6 spectral features

    # Spectral entropy (proper discrete Shannon entropy: normalize so values sum to 1)
    psd_slice = psd[mask_full]
    psd_prob  = psd_slice / (psd_slice.sum() + 1e-10)
    spec_ent  = float(-np.sum(psd_prob * np.log2(psd_prob + 1e-10)))

    # -- Wavelet ------------------------------------------
    wav_feats = _wavelet_features(win)  # 5 values

    # -- Complexity + entropy -----------------------------
    hfd    = _higuchi_fd(win)
    samp_e = _sample_entropy(win)
    perm_e = _permutation_entropy(win, m=3)

    # -- Phase-Amplitude Coupling -------------------------
    pac_tg = _pac_feature(win, fs, (4.0, 8.0),  (30.0, 45.0))   # theta->gamma
    pac_ag = _pac_feature(win, fs, (8.0, 13.0), (30.0, 45.0))   # alpha->gamma

    return td + fd_feats + [spec_ent] + wav_feats + [hfd, samp_e, perm_e, pac_tg, pac_ag]
    # 12 + 6 + 1 + 5 + 2 + 1 + 2 = 29 per channel


def _cross_channel_features(windows_dict):
    """
    Compute inter-channel correlation features from a dict of channel→window arrays.
    Returns upper triangle of correlation matrix (n_ch*(n_ch-1)/2 values).
    """
    channels = list(windows_dict.keys())
    nc = len(channels)
    matrix = np.array([windows_dict[ch] for ch in channels])  # nc × T
    corr = np.corrcoef(matrix)
    triu_idx = np.triu_indices(nc, k=1)
    return list(corr[triu_idx])  # 78 values for 13 channels


# ----------------------------------------------
# 4. BUILD FEATURE MATRIX  (classical ML)
# ----------------------------------------------
def build_feature_matrix(eeg, spasm_intervals):
    """
    Returns:
      X      : (N, F) float32 feature array
      y      : (N,)   int labels
      groups : (N,)   int time-block IDs (60-second blocks for StratifiedGroupKFold)
    """
    channels  = list(eeg.keys())
    n_samp    = len(eeg[channels[0]])
    win_samp  = int(WINDOW_SEC * FS)
    step_samp = int(STEP_SEC * FS)

    label_arr = np.zeros(n_samp, dtype=int)
    for s_t, e_t in spasm_intervals:
        s = max(0, int((s_t - PRE_SPASM) * FS))
        e = min(n_samp, int(e_t * FS))
        label_arr[s:e] = 1

    X, y = [], []
    starts = range(0, n_samp - win_samp + 1, step_samp)
    for s in starts:
        e = s + win_samp
        label = int(label_arr[s:e].any())
        win_dict = {ch: eeg[ch][s:e] for ch in channels}

        # per-channel features
        per_ch = []
        for ch in channels:
            per_ch.extend(extract_channel_features(win_dict[ch]))

        # cross-channel correlations
        cross = _cross_channel_features(win_dict)

        X.append(per_ch + cross)
        y.append(label)

    X = np.nan_to_num(np.array(X, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y = np.array(y, dtype=int)
    groups = np.array([int(i * STEP_SEC // 60) for i in range(len(y))])

    # ── Cardiac block ────────────────────────────────────────────
    # Built on the identical window grid by the separate ECG pipeline, then
    # concatenated column-wise. Shapes are asserted so the two can never drift
    # apart silently.
    X_ecg, _, _ = build_ecg_matrix(n_samp, WINDOW_SEC, STEP_SEC, fs=FS)
    assert X_ecg.shape[0] == X.shape[0], \
        f"ECG/EEG window mismatch: {X_ecg.shape[0]} vs {X.shape[0]}"
    X = np.hstack([X, X_ecg])

    n_sp = y.sum()
    print(f"[Features] {X.shape[1]} features × {len(y)} windows  "
          f"(spasm={n_sp} [{100*n_sp/len(y):.1f}%]  non-spasm={len(y)-n_sp})")
    return X, y, groups


# ----------------------------------------------
# 5. BUILD RAW WINDOWS  (deep learning)
# ----------------------------------------------
def build_raw_windows(eeg, spasm_intervals):
    """
    Returns:
      X_raw  : (N, C, T) float32 — raw EEG windows, C=11 channels, T=200 timesteps
      y      : (N,) int labels
      groups : (N,) int time-block IDs
    """
    channels  = list(eeg.keys())
    n_samp    = len(eeg[channels[0]])
    win_samp  = int(WINDOW_SEC * FS)
    step_samp = int(STEP_SEC * FS)

    label_arr = np.zeros(n_samp, dtype=int)
    for s_t, e_t in spasm_intervals:
        s = max(0, int((s_t - PRE_SPASM) * FS))
        e = min(n_samp, int(e_t * FS))
        label_arr[s:e] = 1

    X_raw, y = [], []
    starts = range(0, n_samp - win_samp + 1, step_samp)
    for s in starts:
        e = s + win_samp
        label = int(label_arr[s:e].any())
        win = np.stack([eeg[ch][s:e] for ch in channels], axis=0)  # C × T
        X_raw.append(win)
        y.append(label)

    X_raw = np.array(X_raw, dtype=np.float32)    # N × C × T
    # NOTE: deliberately NOT z-scored per-window here (that used to erase the
    # absolute amplitude — the primary diagnostic marker of hypsarrhythmia /
    # electrodecrement). Windows stay in µV. Callers must scale with
    # fit_raw_scaler()/apply_raw_scaler() using train-fold statistics only,
    # so relative amplitude across windows is preserved and no test-fold
    # information leaks into the scaling.

    y      = np.array(y, dtype=int)
    groups = np.array([int(i * STEP_SEC // 60) for i in range(len(y))])

    n_sp = y.sum()
    print(f"[RawWin] {X_raw.shape} — spasm={n_sp} [{100*n_sp/len(y):.1f}%]  "
          f"non-spasm={len(y)-n_sp}")
    return X_raw, y, groups


# ----------------------------------------------
# 6. DATA AUGMENTATION  (for deep learning)
# ----------------------------------------------
def augment_spasm_windows(X_spasm, factor=4, rng=None):
    """
    Augment minority (spasm) windows to reduce class imbalance.
    Techniques: Gaussian noise, amplitude scale, time shift, channel shuffle.
    """
    if rng is None:
        rng = np.random.default_rng(RANDOM_STATE)
    aug = [X_spasm]
    n, C, T = X_spasm.shape
    for _ in range(factor - 1):
        x = X_spasm.copy()
        x += rng.normal(0, 0.05 * x.std(), x.shape).astype(np.float32)          # noise
        x *= rng.uniform(0.85, 1.15, (n, 1, 1)).astype(np.float32)              # scale
        shift = rng.integers(-20, 21, n)
        x = np.stack([np.roll(x[i], shift[i], axis=-1) for i in range(n)])       # shift
        aug.append(x)
    return np.concatenate(aug, axis=0)


def fit_raw_scaler(X_raw, idx=None):
    """
    Per-channel mean/std for raw EEG windows, computed once over `idx`
    (e.g. a training fold) rather than per-window — this preserves the
    relative amplitude *between* windows (a window during hypsarrhythmia/
    electrodecrement is genuinely higher-amplitude than a quiet one; the
    old per-window z-score threw that away). Pass idx=None to fit on the
    whole array (only correct for the final deployed model, never for CV).
    """
    sub = X_raw if idx is None else X_raw[idx]
    mu  = sub.mean(axis=(0, 2), keepdims=True)   # (1, C, 1)
    std = sub.std(axis=(0, 2), keepdims=True) + 1e-6
    return mu, std


def apply_raw_scaler(X_raw, mu, std):
    return (X_raw - mu) / std


# ----------------------------------------------
# 7. HIGH-LEVEL LOADERS  (with NPZ cache)
# ----------------------------------------------
_CACHE_FEAT = "d:/Infantile/data/eeg/cache/.cache_features.npz"
_CACHE_RAW  = "d:/Infantile/data/eeg/cache/.cache_raw.npz"


def load_dataset_features(verbose=True, use_cache=True):
    """Full pipeline -> feature matrix for classical ML (cached after first run)."""
    import os
    if use_cache and os.path.exists(_CACHE_FEAT):
        d = np.load(_CACHE_FEAT)
        print(f"[Cache] Loaded features from {_CACHE_FEAT}  shape={d['X'].shape}")
        return d['X'], d['y'], d['groups']
    eeg       = load_eeg()
    intervals = load_timestamps()
    eeg_clean = preprocess_eeg(eeg)
    X, y, groups = build_feature_matrix(eeg_clean, intervals)
    np.savez_compressed(_CACHE_FEAT, X=X, y=y, groups=groups)
    print(f"[Cache] Saved features to {_CACHE_FEAT}")
    return X, y, groups


def load_dataset_raw(verbose=True, use_cache=True):
    """Full pipeline -> raw EEG windows for deep learning (cached after first run)."""
    import os
    if use_cache and os.path.exists(_CACHE_RAW):
        d = np.load(_CACHE_RAW)
        print(f"[Cache] Loaded raw windows from {_CACHE_RAW}  shape={d['X'].shape}")
        return d['X'], d['y'], d['groups']
    eeg       = load_eeg()
    intervals = load_timestamps()
    eeg_clean = preprocess_eeg(eeg)
    X_raw, y, groups = build_raw_windows(eeg_clean, intervals)
    np.savez_compressed(_CACHE_RAW, X=X_raw, y=y, groups=groups)
    print(f"[Cache] Saved raw windows to {_CACHE_RAW}")
    return X_raw, y, groups


# ----------------------------------------------
# 8. EVALUATION UTILITIES
# ----------------------------------------------
def make_cv(n_splits=5):
    """
    StratifiedGroupKFold (was plain GroupKFold).

    Why: groups are 60-second blocks of ONE recording. Only 6 of the 14
    blocks contain any spasm window at all (the other 8 are the quiet tail
    after the spasm cluster ends). Plain GroupKFold assigns groups to folds
    ignoring labels, so several folds ended up with zero positive test
    examples — F1/recall for those folds is then either 0 or undefined,
    which is exactly why F1 std was previously as large as the F1 mean.
    StratifiedGroupKFold still respects group boundaries (no window overlap
    leakage) but actively tries to spread the 6 positive-bearing groups
    across folds instead of leaving some folds with none.
    """
    return StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)


def summarize_folds(fold_rows, n_splits, label="Model"):
    """Aggregate a list of per-fold metric dicts (see eval_cv) into mean/std
    summary + fold-level detail, and print a transparent per-fold report
    (including how many folds actually had a positive test example)."""
    def _vals(k):
        return [r[k] for r in fold_rows if not (isinstance(r[k], float) and np.isnan(r[k]))]

    def _mean(k):
        v = _vals(k)
        return float(np.mean(v)) if v else 0.0

    def _std(k):
        v = _vals(k)
        return float(np.std(v)) if v else 0.0

    summary = {}
    for metric in ('acc', 'prec', 'rec', 'f1', 'roc'):
        summary[metric] = _mean(metric)
        summary[f'{metric}_std'] = _std(metric)
    summary['folds'] = fold_rows
    n_pos_folds = sum(1 for r in fold_rows if r['n_pos_test'] > 0)
    summary['n_folds_with_positives'] = n_pos_folds

    print(f"\n{'-'*50}")
    print(f"  {label}")
    for r in fold_rows:
        auc_str = 'NA (no positives)' if np.isnan(r['roc']) else f"{r['roc']:.4f}"
        print(f"    Fold {r['fold']}  n_test={r['n_test']:4d}  n_pos={r['n_pos_test']:3d}  "
              f"Acc={r['acc']:.4f}  F1={r['f1']:.4f}  AUC={auc_str}")
    print(f"  Accuracy : {summary['acc']:.4f} ± {summary['acc_std']:.4f}")
    print(f"  Precision: {summary['prec']:.4f} ± {summary['prec_std']:.4f}")
    print(f"  Recall   : {summary['rec']:.4f} ± {summary['rec_std']:.4f}")
    print(f"  F1-Score : {summary['f1']:.4f} ± {summary['f1_std']:.4f}")
    print(f"  ROC-AUC  : {summary['roc']:.4f} ± {summary['roc_std']:.4f}  "
          f"({n_pos_folds}/{n_splits} folds had >=1 positive test example)")
    return summary


def eval_cv(pipeline, X, y, groups, n_splits=5, label="Model"):
    """
    Run StratifiedGroupKFold CV, fitting a fresh clone of `pipeline` per fold.
    Returns a dict with mean/std of Accuracy/Precision/Recall/F1/ROC-AUC plus
    the raw per-fold breakdown (see summarize_folds).
    """
    cv = make_cv(n_splits)
    fold_rows = []
    for i, (tr, val) in enumerate(cv.split(X, y, groups), start=1):
        pipe = clone(pipeline)
        pipe.fit(X[tr], y[tr])
        prob = pipe.predict_proba(X[val])[:, 1]
        pred = (prob >= 0.5).astype(int)
        n_pos = int(y[val].sum())
        fold_rows.append(dict(
            fold=i, n_test=int(len(val)), n_pos_test=n_pos,
            acc=float(accuracy_score(y[val], pred)),
            prec=float(precision_score(y[val], pred, zero_division=0)),
            rec=float(recall_score(y[val], pred, zero_division=0)),
            f1=float(f1_score(y[val], pred, zero_division=0)),
            roc=float(roc_auc_score(y[val], prob)) if n_pos > 0 else float('nan'),
        ))
    return summarize_folds(fold_rows, n_splits, label)


def print_report(y_true, y_pred, y_prob=None, label=""):
    print(f"\n{'='*50}")
    if label:
        print(f"  {label}")
    print(classification_report(y_true, y_pred, target_names=['Non-Spasm', 'Spasm']))
    if y_prob is not None:
        print(f"  ROC-AUC  : {roc_auc_score(y_true, y_prob):.4f}")
    cm = confusion_matrix(y_true, y_pred)
    print(f"  Confusion Matrix:\n{cm}")
