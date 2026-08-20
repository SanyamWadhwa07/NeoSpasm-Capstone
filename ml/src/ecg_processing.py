"""
ecg_processing.py
=================
ECG pipeline for the West Syndrome recording — kept deliberately separate from
the EEG pipeline in `preprocessing.py`, because the two modalities need
different filtering, different artifact handling, and different time scales.

Background
----------
The ECG lead is curve 37 of `eeg.nspack`. For most of this project's life it was
mislabelled 'P3' in the EEG channel map and discarded as an "artifact channel
(std ~1212 µV)". It is not a bad electrode — it is the cardiac lead, and the
recording's own Montage manager confirms ECG was enabled.

Evidence it is ECG:
  * median HR 140 bpm; block trend 143 -> 148 -> 140 -> 132 -> 119 -> 130 bpm,
    matching the clinical display's 128-147 bpm over the same window
  * amplitude 1212 µV std / 6269 µV peak — cardiac scale (infant EEG: 50-150 µV)
  * correlation <= 0.07 with every EEG curve — electrically independent
  * RR-interval coefficient of variation 0.105, clean autocorrelation harmonics
    at 2x/3x/4x/5x the beat interval

Why it is worth using
---------------------
Ictal tachycardia is well documented around seizures, and autonomic change often
precedes electrographic onset. In this recording HR visibly climbs 128 -> 147
across the annotated spasm cluster, so cardiac features are a plausible — and
completely independent — second channel of evidence for spasm detection.

Exports
-------
  load_ecg()                -> raw ECG trace in µV
  preprocess_ecg()          -> filtered ECG suitable for R-peak detection
  detect_r_peaks()          -> R-peak sample indices
  build_hr_series()         -> per-sample instantaneous HR + RR interval series
  extract_ecg_features()    -> ECG_FEATURE_NAMES for one window
  build_ecg_matrix()        -> (N, 7) ECG feature matrix aligned to EEG windows
"""

import zipfile
import warnings

import numpy as np
from scipy import signal

# Recording constants shared with the EEG side
FS        = 200
ECG_CURVE = 37
GUID      = "c0d7a9a7-fab6-465f-ac84-4814d7c00192"
ECG_FILE  = "d:/Infantile/data/eeg/raw/eeg.nspack"

# Plausible infant heart-rate bounds (3-month-old: typically 100-160 bpm).
# Used to reject implausible RR intervals produced by movement artifact.
HR_MIN_BPM, HR_MAX_BPM = 70.0, 220.0
RR_MIN_S = 60.0 / HR_MAX_BPM      # 0.273 s
RR_MAX_S = 60.0 / HR_MIN_BPM      # 0.857 s

ECG_FEATURE_NAMES = [
    'ecg_hr_inst',        # instantaneous HR at window centre
    'ecg_hr_mean10s',     # mean HR over +/-5 s
    'ecg_hr_slope10s',    # HR trend (bpm/s) over +/-5 s — tachycardia onset
    'ecg_hr_delta10s',    # HR now minus HR 10 s earlier
    'ecg_sdnn30s',        # RR standard deviation over +/-15 s
    'ecg_rmssd30s',       # root-mean-square of successive RR differences
    'ecg_r_amp',          # mean R-peak amplitude in the window
]


# ----------------------------------------------
# 1. LOAD
# ----------------------------------------------
def load_ecg(path=ECG_FILE):
    """Read the ECG lead (curve 37) from the .nspack archive, in µV."""
    with zipfile.ZipFile(path, 'r') as z:
        key = f"NSData/{GUID}_NeuroSoft.Curves.Curve.{ECG_CURVE}.nscurve"
        ecg = np.frombuffer(z.read(key), dtype=np.float32).copy().astype(np.float64) * 1e6
    print(f"[ECG] curve {ECG_CURVE}: {len(ecg)} samples ({len(ecg)/FS:.1f}s), "
          f"std={ecg.std():.0f}µV, peak={np.abs(ecg).max():.0f}µV")
    return ecg


# ----------------------------------------------
# 2. PREPROCESSING
# ----------------------------------------------
def preprocess_ecg(ecg, fs=FS):
    """Band-pass 5-35 Hz + 50 Hz notch.

    Deliberately different from the EEG chain: this band isolates the QRS
    complex for reliable R-peak detection. It is NOT a diagnostic-quality ECG
    filter — no morphology (P/T wave) analysis should be done on the result.
    """
    b, a = signal.iirnotch(50.0 / (fs / 2), 30.0)
    x = signal.filtfilt(b, a, ecg)
    nyq = fs / 2.0
    b, a = signal.butter(3, [5.0 / nyq, 35.0 / nyq], btype='band')
    x = signal.filtfilt(b, a, x)
    return x


# ----------------------------------------------
# 3. R-PEAK DETECTION
# ----------------------------------------------
def detect_r_peaks(ecg_filt, fs=FS):
    """Detect R peaks on the QRS-band signal.

    Uses a squared-energy envelope (Pan-Tompkins style) plus a refractory
    period, then rejects beats whose RR interval is physiologically impossible.
    """
    energy = ecg_filt ** 2
    win = int(0.12 * fs)
    smooth = np.convolve(energy, np.ones(win) / win, mode='same')

    thr = np.percentile(smooth, 98) * 0.35
    peaks, _ = signal.find_peaks(smooth, height=thr, distance=int(RR_MIN_S * fs))

    # Refine: snap each detection to the local |ECG| maximum
    refined = []
    half = int(0.05 * fs)
    for p in peaks:
        lo, hi = max(0, p - half), min(len(ecg_filt), p + half)
        refined.append(lo + int(np.argmax(np.abs(ecg_filt[lo:hi]))))
    peaks = np.unique(refined)

    # Drop physiologically impossible intervals
    if len(peaks) > 2:
        rr = np.diff(peaks) / fs
        keep = np.concatenate([[True], (rr >= RR_MIN_S) & (rr <= RR_MAX_S)])
        peaks = peaks[keep]

    rr = np.diff(peaks) / fs
    valid = rr[(rr >= RR_MIN_S) & (rr <= RR_MAX_S)]
    hr = 60.0 / np.median(valid) if len(valid) else float('nan')
    print(f"[ECG] {len(peaks)} R-peaks detected -> median HR {hr:.0f} bpm "
          f"({100*len(valid)/max(len(rr),1):.0f}% of intervals physiologically valid)")
    return peaks


# ----------------------------------------------
# 4. HEART-RATE SERIES
# ----------------------------------------------
def build_hr_series(peaks, n_samples, fs=FS):
    """Interpolate instantaneous HR to a per-sample series.

    Returns
      hr_series : (n_samples,) instantaneous HR in bpm
      beat_t    : (n_beats-1,) time of each RR interval, seconds
      rr        : (n_beats-1,) RR intervals, seconds
    """
    if len(peaks) < 3:
        return np.full(n_samples, np.nan), np.array([]), np.array([])

    rr = np.diff(peaks) / fs
    beat_t = peaks[1:] / fs
    ok = (rr >= RR_MIN_S) & (rr <= RR_MAX_S)
    rr, beat_t = rr[ok], beat_t[ok]
    if len(rr) < 3:
        return np.full(n_samples, np.nan), rr, beat_t

    hr_beats = 60.0 / rr
    t = np.arange(n_samples) / fs
    hr_series = np.interp(t, beat_t, hr_beats, left=hr_beats[0], right=hr_beats[-1])
    return hr_series, beat_t, rr


# ----------------------------------------------
# 5. WINDOW FEATURES
# ----------------------------------------------
def extract_ecg_features(t_start, t_end, hr_series, beat_t, rr,
                         ecg_filt, fs=FS, group_sec=None):
    """Seven cardiac features for one analysis window.

    HRV cannot be measured inside a 1-second window (~2.3 beats at 140 bpm), so
    variability and trend are read from a longer context centred on the window:
    +/-5 s for rate trend, +/-15 s for SDNN/RMSSD. Only the instantaneous rate
    and R amplitude are local to the window itself.

    LEAKAGE GUARD (`group_sec`): cross-validation holds out whole 60-second
    blocks, so an unclipped +/-15 s context at a block edge would pull cardiac
    data out of a neighbouring block that may sit in the opposite CV fold —
    the same cross-fold leakage that was fixed on the EEG side. When
    `group_sec` is given, all context is clipped to the block containing this
    window, so a window's features never depend on samples outside its own
    group. Contexts near a block edge become asymmetric; that is the intended
    trade and is preferable to leakage.
    """
    n = len(hr_series)
    i0, i1 = int(t_start * fs), int(t_end * fs)
    c = (i0 + i1) // 2
    tc = c / fs

    if group_sec:
        gi = int(t_start // group_sec)
        g_lo, g_hi = int(gi * group_sec * fs), int((gi + 1) * group_sec * fs)
    else:
        g_lo, g_hi = 0, n
    g_lo, g_hi = max(0, g_lo), min(n, g_hi)

    def _seg(halfwidth_s):
        lo = max(g_lo, c - int(halfwidth_s * fs))
        hi = min(g_hi, c + int(halfwidth_s * fs))
        return hr_series[lo:hi]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        hr_inst = float(np.nanmean(hr_series[i0:i1])) if i1 > i0 else np.nan

        seg10 = _seg(5.0)
        hr_mean10 = float(np.nanmean(seg10)) if len(seg10) else np.nan
        if len(seg10) > 10 and np.isfinite(seg10).sum() > 10:
            tt = np.arange(len(seg10)) / fs
            good = np.isfinite(seg10)
            hr_slope10 = float(np.polyfit(tt[good], seg10[good], 1)[0])
        else:
            hr_slope10 = 0.0

        prev = c - int(10.0 * fs)
        hr_delta10 = (float(hr_series[c] - hr_series[prev])
                      if prev >= g_lo and np.isfinite(hr_series[c]) and np.isfinite(hr_series[prev])
                      else 0.0)

        # RR-based variability over a +/-15 s context, clipped to this block
        m = ((beat_t >= max(tc - 15.0, g_lo / fs)) &
             (beat_t <= min(tc + 15.0, g_hi / fs)))
        rr_ctx = rr[m]
        if len(rr_ctx) >= 4:
            sdnn = float(np.std(rr_ctx) * 1000.0)                       # ms
            rmssd = float(np.sqrt(np.mean(np.diff(rr_ctx) ** 2)) * 1000.0)
        else:
            sdnn, rmssd = 0.0, 0.0

        r_amp = float(np.abs(ecg_filt[i0:i1]).max()) if i1 > i0 else 0.0

    out = [hr_inst, hr_mean10, hr_slope10, hr_delta10, sdnn, rmssd, r_amp]
    return [0.0 if not np.isfinite(v) else v for v in out]


# ----------------------------------------------
# 6. FULL MATRIX ALIGNED TO EEG WINDOWS
# ----------------------------------------------
ECG_CACHE = "d:/Infantile/data/ecg/cache/.cache_ecg.npz"

# Must match the CV grouping in preprocessing.py (60-second blocks). Context
# windows are clipped to this block so cardiac features never leak across a
# cross-validation fold boundary.
GROUP_SEC = 60


def build_ecg_matrix(n_samples, window_sec, step_sec, fs=FS, path=ECG_FILE,
                     use_cache=True):
    """Build the (N, 7) ECG feature matrix on the same window grid as the EEG.

    N and the window boundaries must match `preprocessing.build_feature_matrix`
    exactly, so the two matrices can be concatenated column-wise.

    Cached separately from the EEG under data/ecg/cache/ so the two modalities
    can be regenerated independently.
    """
    import os
    if use_cache and os.path.exists(ECG_CACHE):
        d = np.load(ECG_CACHE)
        if d['X'].shape[0] == len(range(0, n_samples - int(window_sec*fs) + 1,
                                        int(step_sec*fs))):
            print(f"[ECG] loaded from cache {ECG_CACHE}  shape={d['X'].shape}")
            return d['X'], d['hr_series'], d['peaks']

    ecg = load_ecg(path)
    ecg_filt = preprocess_ecg(ecg, fs)
    peaks = detect_r_peaks(ecg_filt, fs)
    hr_series, beat_t, rr = build_hr_series(peaks, len(ecg), fs)

    win_samp = int(window_sec * fs)
    step_samp = int(step_sec * fs)
    starts = range(0, n_samples - win_samp + 1, step_samp)

    rows = []
    for s in starts:
        rows.append(extract_ecg_features(s / fs, (s + win_samp) / fs,
                                         hr_series, beat_t, rr, ecg_filt, fs,
                                         group_sec=GROUP_SEC))
    X = np.nan_to_num(np.array(rows, dtype=np.float32),
                      nan=0.0, posinf=0.0, neginf=0.0)
    print(f"[ECG] {X.shape[1]} cardiac features × {X.shape[0]} windows")

    import os
    os.makedirs(os.path.dirname(ECG_CACHE), exist_ok=True)
    np.savez_compressed(ECG_CACHE, X=X, hr_series=hr_series, peaks=peaks)
    print(f"[ECG] cached -> {ECG_CACHE}")
    return X, hr_series, peaks


if __name__ == '__main__':
    ecg = load_ecg()
    f = preprocess_ecg(ecg)
    pk = detect_r_peaks(f)
    hr, bt, rr = build_hr_series(pk, len(ecg))
    print(f"\nHR summary: median {np.nanmedian(hr):.0f} bpm, "
          f"range {np.nanpercentile(hr,5):.0f}-{np.nanpercentile(hr,95):.0f} bpm")
    print("Per-minute HR:")
    for m in range(int(len(hr) / FS // 60) + 1):
        seg = hr[m*60*FS:(m+1)*60*FS]
        if len(seg):
            print(f"  min {m:>2}: {np.nanmean(seg):5.0f} bpm")
