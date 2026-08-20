"""
train_model.py
==============
Trains a binary classifier to detect infantile spasms from EEG data.

Problem: Given a short window of EEG signal, predict whether a spasm is
         occurring (label=1) or not (label=0).

Dataset:
  - eeg.nspack     : Neurosoft EEG archive (14 active channels, 200 Hz, ~14 min)
  - spasms time stamp.xlsx : 23 manually annotated spasm intervals

Pipeline:
  1. Load EEG signals and spasm timestamps
  2. Apply basic preprocessing (notch filter, bandpass)
  3. Slide a 1-second window over the recording to create samples
  4. Extract features from each window (statistical + spectral)
  5. Label each window (spasm=1 / non-spasm=0)
  6. Train Random Forest and SVM classifiers
  7. Evaluate with confusion matrix, accuracy, F1-score, ROC-AUC
"""

import zipfile
import tempfile
import os
import re
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import signal
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import StratifiedKFold, cross_val_score, GroupKFold
from sklearn.metrics import (
    classification_report, confusion_matrix, roc_auc_score,
    ConfusionMatrixDisplay, accuracy_score, f1_score
)
from sklearn.utils.class_weight import compute_class_weight
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline

# ─────────────────────────────────────────────
# 0. CONFIGURATION
# ─────────────────────────────────────────────
EEG_FILE   = "d:/Infantile/eeg.nspack"
XLSX_FILE  = "d:/Infantile/spasms time stamp.xlsx"

FS = 200           # Hz — sample rate
WINDOW_SEC = 1.0   # seconds per window
STEP_SEC   = 0.5   # step between windows (50% overlap)
PRE_SPASM  = 0.0   # extra seconds before spasm start to label as spasm (0 = exact)

RANDOM_STATE = 42

# Channel mapping: curve number → electrode name
CHANNEL_MAP = {
    16: 'AF7', 17: 'AF3',
    20: 'F7',  21: 'F3',
    24: 'FT7', 25: 'FC3',
    28: 'T3',  29: 'C3',
    33: 'CP3', 34: 'CP4', 35: 'TP8',
    37: 'P3',  38: 'P4',  39: 'T6'
}
# Channel 37 (P3) is heavily artifacted — exclude it
EXCLUDE_CHANNELS = {37}
ACTIVE_CHANNELS = {k: v for k, v in CHANNEL_MAP.items() if k not in EXCLUDE_CHANNELS}


# ─────────────────────────────────────────────
# 1. LOAD EEG DATA
# ─────────────────────────────────────────────
def load_eeg(nspack_path):
    """Extract EEG channels from the .nspack ZIP archive."""
    print("[1/6] Loading EEG data ...")
    guid = "c0d7a9a7-fab6-465f-ac84-4814d7c00192"
    eeg = {}
    with zipfile.ZipFile(nspack_path, 'r') as z:
        for num, name in ACTIVE_CHANNELS.items():
            key = f"NSData/{guid}_NeuroSoft.Curves.Curve.{num}.nscurve"
            raw = z.read(key)
            arr = np.frombuffer(raw, dtype=np.float32).copy() * 1e6  # → µV
            eeg[name] = arr
    n_ch = len(eeg)
    n_samp = len(next(iter(eeg.values())))
    dur = n_samp / FS
    print(f"   Loaded {n_ch} channels × {n_samp} samples  ({dur:.1f} s @ {FS} Hz)")
    return eeg


# ─────────────────────────────────────────────
# 2. PARSE SPASM TIMESTAMPS
# ─────────────────────────────────────────────
def parse_time(s):
    """Convert time strings like '1m 23.5s', '58s', '3m 0.5sec' to float seconds."""
    s = str(s).strip().lower()
    s = s.replace('sec', '').replace('min', 'm').replace(' ', '')
    # Pure seconds: '58s' or '58'
    m = re.match(r'^(\d+\.?\d*)s?$', s)
    if m:
        return float(m.group(1))
    # Minutes + seconds: '1m23.5s' or '1m23.5'
    m = re.match(r'^(\d+\.?\d*)m(\d+\.?\d*)s?$', s)
    if m:
        return float(m.group(1)) * 60 + float(m.group(2))
    raise ValueError(f"Cannot parse time string: '{s}'")


def load_spasm_timestamps(xlsx_path):
    """Load and parse the spasm annotation spreadsheet."""
    print("[2/6] Parsing spasm timestamps ...")
    df = pd.read_excel(xlsx_path, sheet_name='Sheet1')
    intervals = []
    for _, row in df.iterrows():
        start = parse_time(row['spasm start'])
        end   = parse_time(row['spasm end'])
        intervals.append((start, end))
    print(f"   Found {len(intervals)} spasm intervals")
    print(f"   Range: {intervals[0][0]:.1f}s → {intervals[-1][1]:.1f}s")
    return intervals


# ─────────────────────────────────────────────
# 3. PREPROCESSING
# ─────────────────────────────────────────────
def bandpass_filter(data, fs, low=0.5, high=40.0):
    """Apply a zero-phase Butterworth bandpass filter."""
    nyq = fs / 2.0
    b, a = signal.butter(4, [low / nyq, high / nyq], btype='band')
    return signal.filtfilt(b, a, data)


def notch_filter(data, fs, freq=50.0, q=30.0):
    """Remove 50 Hz powerline noise with a notch filter."""
    b, a = signal.iirnotch(freq / (fs / 2), q)
    return signal.filtfilt(b, a, data)


def preprocess_eeg(eeg):
    """Apply notch + bandpass to each channel."""
    print("[3/6] Preprocessing (notch 50 Hz + bandpass 0.5–40 Hz) ...")
    clean = {}
    for name, arr in eeg.items():
        arr = notch_filter(arr, FS)
        arr = bandpass_filter(arr, FS)
        clean[name] = arr
    return clean


# ─────────────────────────────────────────────
# 4. FEATURE EXTRACTION
# ─────────────────────────────────────────────
BANDS = {
    'delta': (0.5, 4),
    'theta': (4, 8),
    'alpha': (8, 13),
    'beta':  (13, 30),
}


def extract_features(window, fs):
    """
    Extract a feature vector from a single-channel EEG window.

    Features:
      Time domain : mean, std, min, max, peak-to-peak, RMS, line length,
                    Hjorth activity, mobility, complexity, skewness, kurtosis
      Frequency   : relative band powers (delta, theta, alpha, beta)
    """
    n = len(window)

    # ── Time-domain ──────────────────────────────────────────────
    mean   = np.mean(window)
    std    = np.std(window)
    mn     = np.min(window)
    mx     = np.max(window)
    p2p    = mx - mn
    rms    = np.sqrt(np.mean(window ** 2))
    line   = np.sum(np.abs(np.diff(window)))    # line length

    # Hjorth parameters
    d1      = np.diff(window)
    d2      = np.diff(d1)
    act     = np.var(window)
    mob     = np.sqrt(np.var(d1) / act) if act > 0 else 0
    mob_d1  = np.sqrt(np.var(d2) / np.var(d1)) if np.var(d1) > 0 else 0
    comp    = mob_d1 / mob if mob > 0 else 0

    # Skewness & kurtosis (manual, avoids scipy dependency)
    skew = (np.mean((window - mean) ** 3) / (std ** 3)) if std > 0 else 0
    kurt = (np.mean((window - mean) ** 4) / (std ** 4)) if std > 0 else 0

    td_feats = [mean, std, mn, mx, p2p, rms, line, act, mob, comp, skew, kurt]

    # ── Frequency-domain ─────────────────────────────────────────
    freqs, psd = signal.welch(window, fs, nperseg=min(n, 256))
    total = np.trapezoid(psd[(freqs >= 0.5) & (freqs <= 40)],
                         freqs[(freqs >= 0.5) & (freqs <= 40)])
    if total == 0:
        total = 1e-10

    fd_feats = []
    for lo, hi in BANDS.values():
        mask = (freqs >= lo) & (freqs < hi)
        bp   = np.trapezoid(psd[mask], freqs[mask])
        fd_feats.append(bp / total)        # relative power

    # Peak frequency in 0.5–30 Hz
    mask30 = (freqs >= 0.5) & (freqs <= 30)
    peak_f = freqs[mask30][np.argmax(psd[mask30])] if mask30.any() else 0
    fd_feats.append(peak_f)

    return td_feats + fd_feats


def build_feature_matrix(eeg, spasm_intervals, fs=FS, win_sec=WINDOW_SEC, step_sec=STEP_SEC):
    """
    Slide a window over the EEG, extract features per channel per window,
    concatenate all channels, and assign labels.
    """
    print("[4/6] Building feature matrix ...")
    channels = list(eeg.keys())
    n_samp   = len(eeg[channels[0]])
    win_samp = int(win_sec * fs)
    step_samp = int(step_sec * fs)

    # Build binary label array (sample-level)
    label_arr = np.zeros(n_samp, dtype=int)
    for start, end in spasm_intervals:
        s = max(0, int((start - PRE_SPASM) * fs))
        e = min(n_samp, int(end * fs))
        label_arr[s:e] = 1

    X, y = [], []
    starts = range(0, n_samp - win_samp + 1, step_samp)
    for s in starts:
        e = s + win_samp
        # Label window as spasm if ANY sample in it is during a spasm
        label = int(label_arr[s:e].any())
        feat_row = []
        for ch in channels:
            w = eeg[ch][s:e]
            feat_row.extend(extract_features(w, fs))
        X.append(feat_row)
        y.append(label)

    X = np.array(X, dtype=np.float32)
    y = np.array(y, dtype=int)

    n_spasm  = y.sum()
    n_normal = len(y) - n_spasm
    print(f"   Windows: {len(y)} total  |  spasm={n_spasm} ({100*n_spasm/len(y):.1f}%)  |  non-spasm={n_normal}")
    return X, y


# ─────────────────────────────────────────────
# 5. TRAIN & EVALUATE
# ─────────────────────────────────────────────
def train_and_evaluate(X, y):
    """Train classifiers with SMOTE-inside-CV pipelines and time-block GroupKFold.

    Fixes applied vs naive baseline:
    - SMOTE runs inside each CV fold (via ImbPipeline) so validation folds
      contain only real samples — prevents synthetic data from leaking into
      evaluation and inflating scores.
    - GroupKFold splits by 60-second time blocks so temporally adjacent
      windows cannot appear in both train and validation sets — prevents
      the model from memorising short-range EEG patterns across the split.
    """
    print("[5/6] Training models ...")

    # Handle NaN/Inf values (from flat segments etc.)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

    # Assign each window to a 60-second time block for GroupKFold
    # Window i starts at i * STEP_SEC seconds into the recording
    groups = np.array([int(i * STEP_SEC // 60) for i in range(len(y))])
    n_groups = len(np.unique(groups))
    n_splits = min(5, n_groups)
    print(f"   Using GroupKFold (n_splits={n_splits}, {n_groups} time blocks of 60 s)")
    print("   SMOTE applied inside each fold — validation folds use real samples only")

    cv = GroupKFold(n_splits=n_splits)

    base_clfs = {
        "Random Forest":     RandomForestClassifier(
                                 n_estimators=200, max_depth=12,
                                 class_weight='balanced', random_state=RANDOM_STATE, n_jobs=-1),
        "Gradient Boosting": GradientBoostingClassifier(
                                 n_estimators=150, max_depth=5,
                                 learning_rate=0.1, random_state=RANDOM_STATE),
        "SVM (RBF)":         SVC(
                                 kernel='rbf', probability=True,
                                 class_weight='balanced', random_state=RANDOM_STATE),
    }

    # Wrap each classifier in a pipeline: scale → SMOTE → clf
    # StandardScaler and SMOTE are both inside the pipeline so they fit only
    # on training data within each fold.
    pipelines = {
        name: ImbPipeline([
            ('scaler', StandardScaler()),
            ('smote',  SMOTE(random_state=RANDOM_STATE)),
            ('clf',    clf),
        ])
        for name, clf in base_clfs.items()
    }

    results = {}
    cv_splits = list(cv.split(X, y, groups))

    for name, pipe in pipelines.items():
        print(f"\n   ── {name} ──")
        acc_scores = cross_val_score(pipe, X, y, cv=cv_splits, scoring='accuracy',  n_jobs=-1)
        f1_scores  = cross_val_score(pipe, X, y, cv=cv_splits, scoring='f1',        n_jobs=-1)
        roc_scores = cross_val_score(pipe, X, y, cv=cv_splits, scoring='roc_auc',   n_jobs=-1)

        print(f"   Accuracy  : {acc_scores.mean():.4f} ± {acc_scores.std():.4f}")
        print(f"   F1-Score  : {f1_scores.mean():.4f} ± {f1_scores.std():.4f}")
        print(f"   ROC-AUC   : {roc_scores.mean():.4f} ± {roc_scores.std():.4f}")

        results[name] = {
            'acc': acc_scores, 'f1': f1_scores, 'roc': roc_scores,
            'pipe': pipe
        }

    # Full fit on all data for final confusion matrix / feature importance
    best_name = max(results, key=lambda n: results[n]['f1'].mean())
    print(f"\n   Best model by F1: {best_name}")
    best_pipe = results[best_name]['pipe']
    best_pipe.fit(X, y)

    # For downstream plotting we need scaled X (pre-SMOTE, pre-fit scaler)
    # Re-fit a standalone scaler on full X to get X_scaled for plot functions
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Predict on original (unbalanced) data for real-world confusion matrix
    y_pred = best_pipe.predict(X)
    y_prob = best_pipe.predict_proba(X)[:, 1]

    print("\n   ── Classification Report (on original data) ──")
    print(classification_report(y, y_pred, target_names=['Non-Spasm', 'Spasm']))

    return results, best_pipe, scaler, X_scaled, y, y_pred, y_prob, best_name


# ─────────────────────────────────────────────
# 6. VISUALISE RESULTS
# ─────────────────────────────────────────────
def plot_results(results, best_name, X_scaled, y, y_pred, y_prob, eeg, spasm_intervals):
    """Generate and save a summary figure."""
    print("[6/6] Generating plots ...")
    fig = plt.figure(figsize=(18, 14))
    gs  = gridspec.GridSpec(3, 3, figure=fig, hspace=0.45, wspace=0.35)

    channels = list(eeg.keys())

    # ── Plot 1: Raw EEG trace (first clean channel) ───────────────
    ax1 = fig.add_subplot(gs[0, :])
    t = np.arange(len(eeg[channels[0]])) / FS
    ax1.plot(t, eeg[channels[0]], lw=0.4, color='steelblue', alpha=0.8, label=channels[0])
    for start, end in spasm_intervals:
        ax1.axvspan(start, end, color='red', alpha=0.3, label='Spasm' if start == spasm_intervals[0][0] else "")
    ax1.set_xlabel("Time (s)")
    ax1.set_ylabel("Amplitude (µV)")
    ax1.set_title(f"EEG Channel {channels[0]} — Red shading = annotated spasm")
    ax1.legend(loc='upper right', fontsize=8)
    ax1.set_xlim([0, t[-1]])

    # ── Plot 2: Confusion matrix ──────────────────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    cm = confusion_matrix(y, y_pred)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=['Non-Spasm', 'Spasm'])
    disp.plot(ax=ax2, colorbar=False, cmap='Blues')
    ax2.set_title(f"Confusion Matrix\n({best_name})")

    # ── Plot 3: Model comparison bar chart ───────────────────────
    ax3 = fig.add_subplot(gs[1, 1])
    names  = list(results.keys())
    f1s    = [results[n]['f1'].mean()  for n in names]
    accs   = [results[n]['acc'].mean() for n in names]
    aucs   = [results[n]['roc'].mean() for n in names]
    x_pos  = np.arange(len(names))
    width  = 0.25
    ax3.bar(x_pos - width, accs, width, label='Accuracy', color='steelblue')
    ax3.bar(x_pos,          f1s,  width, label='F1-Score',  color='darkorange')
    ax3.bar(x_pos + width,  aucs, width, label='ROC-AUC',  color='seagreen')
    ax3.set_xticks(x_pos)
    ax3.set_xticklabels([n.replace(' ', '\n') for n in names], fontsize=8)
    ax3.set_ylim([0, 1.05])
    ax3.set_ylabel("Score")
    ax3.set_title("Model Comparison (5-Fold CV)")
    ax3.legend(fontsize=8)
    ax3.grid(axis='y', alpha=0.3)

    # ── Plot 4: ROC probability over time ────────────────────────
    ax4 = fig.add_subplot(gs[1, 2])
    win_sec  = WINDOW_SEC
    step_sec = STEP_SEC
    n_samp   = len(eeg[channels[0]])
    t_wins   = np.array([
        (s + int(win_sec * FS / 2)) / FS
        for s in range(0, n_samp - int(win_sec * FS) + 1, int(step_sec * FS))
    ])
    ax4.plot(t_wins[:len(y_prob)], y_prob[:len(t_wins)], lw=0.8, color='purple', label='P(spasm)')
    ax4.axhline(0.5, color='red', lw=0.8, linestyle='--', label='Threshold')
    for start, end in spasm_intervals:
        ax4.axvspan(start, end, color='red', alpha=0.2)
    ax4.set_xlabel("Time (s)")
    ax4.set_ylabel("Predicted Probability")
    ax4.set_title("Classifier Output Over Time")
    ax4.legend(fontsize=8)
    ax4.set_ylim([-0.05, 1.05])
    ax4.set_xlim([0, t[-1]])

    # ── Plot 5: Power spectrum of one channel ─────────────────────
    ax5 = fig.add_subplot(gs[2, 0])
    arr = eeg[channels[0]]
    freqs, psd = signal.welch(arr, FS, nperseg=1024)
    ax5.semilogy(freqs[freqs <= 50], psd[freqs <= 50], color='steelblue')
    for label, (lo, hi) in BANDS.items():
        mask = (freqs >= lo) & (freqs < hi)
        ax5.fill_between(freqs[mask], psd[mask], alpha=0.3, label=label)
    ax5.set_xlabel("Frequency (Hz)")
    ax5.set_ylabel("PSD (µV²/Hz)")
    ax5.set_title(f"Power Spectrum — {channels[0]}")
    ax5.legend(fontsize=7)

    # ── Plot 6: Class distribution ────────────────────────────────
    ax6 = fig.add_subplot(gs[2, 1])
    labels_unique, counts = np.unique(y, return_counts=True)
    ax6.bar(['Non-Spasm', 'Spasm'], counts, color=['steelblue', 'red'], alpha=0.8)
    ax6.set_ylabel("Window count")
    ax6.set_title("Class Distribution (before SMOTE)")
    for i, c in enumerate(counts):
        ax6.text(i, c + 5, str(c), ha='center', fontsize=10)

    # ── Plot 7: Feature importance (RF) ──────────────────────────
    ax7 = fig.add_subplot(gs[2, 2])
    if best_name == "Random Forest":
        importances = results[best_name]['pipe']['clf'].feature_importances_
        top_n = 15
        top_idx = np.argsort(importances)[-top_n:]
        ax7.barh(range(top_n), importances[top_idx], color='seagreen', alpha=0.8)
        ax7.set_yticks(range(top_n))
        ax7.set_yticklabels([f"F{i}" for i in top_idx], fontsize=7)
        ax7.set_xlabel("Importance")
        ax7.set_title(f"Top {top_n} Feature Importances (RF)")
    else:
        ax7.text(0.5, 0.5, f"Best model:\n{best_name}", ha='center', va='center',
                 transform=ax7.transAxes, fontsize=12)
        ax7.axis('off')

    fig.suptitle(
        "Infantile Spasms Detection — EEG Analysis\n"
        "Patient: Patient 01 | Age: 3 months | Dx: West Syndrome | Date: 2022-01-13",
        fontsize=12, fontweight='bold'
    )

    out_path = "d:/Infantile/results.png"
    plt.savefig(out_path, dpi=120, bbox_inches='tight')
    print(f"   Saved plot to: {out_path}")
    plt.show()


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 60)
    print(" Infantile Spasms EEG Classifier")
    print("=" * 60)

    # Check imblearn is available
    try:
        import imblearn
    except ImportError:
        print("\n[!] Missing dependency: imbalanced-learn")
        print("    Install with:  pip install imbalanced-learn")
        return

    eeg              = load_eeg(EEG_FILE)
    spasm_intervals  = load_spasm_timestamps(XLSX_FILE)
    eeg_clean        = preprocess_eeg(eeg)
    X, y             = build_feature_matrix(eeg_clean, spasm_intervals)
    results, best_clf, scaler, X_scaled, y, y_pred, y_prob, best_name = train_and_evaluate(X, y)
    plot_results(results, best_name, X_scaled, y, y_pred, y_prob, eeg_clean, spasm_intervals)

    print("\n" + "=" * 60)
    print(" FINAL SUMMARY")
    print("=" * 60)
    for name, res in results.items():
        marker = " ← BEST" if name == best_name else ""
        print(f"  {name:<22}: Acc={res['acc'].mean():.3f}  F1={res['f1'].mean():.3f}  AUC={res['roc'].mean():.3f}{marker}")
    print("=" * 60)


if __name__ == "__main__":
    main()
