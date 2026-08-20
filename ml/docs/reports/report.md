# West Syndrome EEG Spasm Detection — Project Report

## Overview

This project builds and evaluates a full machine-learning pipeline for **automatic detection of epileptic spasms in West Syndrome (infantile spasms)** from EEG recordings. The pipeline covers raw data ingestion, signal preprocessing, feature engineering, 12 classification models, rigorous cross-validation, and saved model artefacts.

---

## 1. Clinical Background

**West Syndrome** is a severe epileptic encephalopathy of early infancy. Its hallmark is **infantile spasms** — brief, sudden muscle jerks lasting 0.2–2 seconds, usually occurring in clusters. Early and accurate detection is critical because untreated spasms cause progressive neurodevelopmental damage.

EEG remains the gold standard for diagnosis. The characteristic pattern is **hypsarrhythmia** — chaotic, high-amplitude, asynchronous activity. Individual spasm events are short (< 2 s) and embedded in long recordings, creating extreme class imbalance.

---

## 2. Dataset

| Property | Value |
|---|---|
| Source file | `eeg.nspack` (NeuroSoft format, ZIP archive) |
| Montage | `Pediatric EMG`, 20 derivations, reference `Ref` |
| Sampling rate | 200 Hz |
| Channels used | **11 EEG** (9 scalp + 2 ear reference) **+ 1 ECG** |
| Recording duration | ~836 s (~14 minutes) |
| Spasm labels | `spasms time stamp.xlsx` — 23 annotated spasm events |
| Windowing | 1-second windows, 50% overlap (0.5 s step) |
| Total windows | 1,672 |
| Spasm windows | 74 (4.4%) |
| Non-spasm windows | 1,598 (95.6%) |
| Imbalance ratio | ~1 : 22 |

### Channels ✅ corrected

| Curve | Channel | Role |
|---|---|---|
| 16, 17 | FP1, FP2 | frontopolar |
| 20 | C3 | central |
| 24, 25 | T3, T4 | temporal |
| 28, 29 | O1, O2 | occipital |
| 33, 35 | FZ, PZ | midline |
| 38, 39 | A1, A2 | ear references (excluded from the common average) |
| **37** | **ECG** | cardiac lead — see §4.5 |

> ⚠️ **Corrections.** An earlier version of this report listed
> `AF7/AF3/F7/F3/FT7/FC3/CP3/CP4/TP8/P3/P4/T6` — a hand-written map that did not
> match the recording. Three consequences:
> - **Curve 37 is the ECG lead, not a discarded "P3 artifact channel."** Its
>   1212 µV std is cardiac amplitude; median HR 140 bpm matches the clinical display.
> - **C4 (curve 21) and CZ (curve 34) are dead** — flat for ~99% of the recording —
>   and are now excluded. They were previously treated as valid EEG.
> - The claimed left-hemisphere bias was an artifact of the wrong names; the real
>   montage is bilaterally symmetric.
>
> Authoritative reference: [`signal_inventory.md`](signal_inventory.md).

---

## 3. Preprocessing Pipeline

Each step is applied in sequence to the raw continuous signal before windowing.

### 3.1 Notch Filter (50 Hz)
Removes power-line interference using an IIR notch filter (Q=30). Prevents electrical noise from contaminating spectral features.

### 3.2 Bandpass Filter (1–48 Hz, Butterworth order 4)
Retains clinically relevant EEG bands (delta through gamma) and removes:
- DC offset and slow drift (< 1 Hz)
- High-frequency EMG and aliasing artefacts (> 48 Hz)

> **Upper cutoff 40 → 48 Hz** so the 30–45 Hz gamma-band feature (§4.2) sits with
> margin inside the passband instead of overlapping the filter's own roll-off.
>
> **Lower cutoff 0.5 → 1 Hz** to match the clinical display (`LFF: 1 Hz`) and
> remove drift: measured on this recording, **61 % of the old 0.5–4 Hz delta-band
> power sat in 0.5–1 Hz** — drift the clinician never sees. Delta is now 1–4 Hz.
> See `pipeline_breakdown.md` §2.

### 3.3 Linear Detrend
Removes any residual linear trend within each channel, ensuring stationarity assumptions hold for spectral analysis.

### 3.4 Common Average Reference (CAR)
Subtracts the instantaneous spatial mean across the **9 scalp electrodes**:

```
x_CAR(t) = x(t) − (1/N_scalp) Σ x_scalp(t)
```

CAR is the standard clinical re-referencing scheme. It attenuates global artefacts (movement, electrode impedance shifts) while enhancing locally-specific neural signals.

> ⚠️ **Two corrections.** The average previously ran over all 13 channels, which
> (a) folded the **ear references A1/A2** into a scalp average — methodologically
> wrong — and (b) included the two **dead electrodes**, whose sporadic artifact
> spikes (up to 4002 µV) were divided across the montage and subtracted from every
> channel, injecting ~308 µV of artifact at the worst sample. A dead channel also
> emerges from CAR as the inverted average of every other channel (r = +0.53),
> yielding 29 convincing-but-meaningless features per window.
> A1/A2 still have the CAR subtracted so all channels share one reference.

---

## 4. Feature Engineering

### 4.1 Windowing Strategy
- Window length: **1 second** (200 samples @ 200 Hz)
- Step size: **0.5 seconds** (50% overlap)
- A window is labelled **spasm = 1** if it overlaps any annotated spasm interval

### 4.2 Per-Channel Features (29 × 11 channels = 319)

#### Time-Domain Features (12)
| Feature | Description |
|---|---|
| mean | Amplitude mean |
| std | Standard deviation |
| min, max | Amplitude range endpoints |
| p2p | Peak-to-peak amplitude |
| rms | Root mean square |
| line_len | Curve length (sum of abs differences) |
| hjorth_act | Variance (Hjorth Activity) |
| hjorth_mob | Hjorth Mobility = σ(x')/σ(x) |
| hjorth_comp | Hjorth Complexity = Mob(x')/Mob(x) |
| skewness | 3rd statistical moment |
| kurtosis | 4th statistical moment (peakedness) |

#### Spectral Features (6)
Welch PSD (nperseg=256), relative band power + peak frequency:
- **δ** (1–4 Hz), **θ** (4–8 Hz), **α** (8–13 Hz), **β** (13–30 Hz), **γ** (30–45 Hz)
- **peak_freq**: dominant frequency in 0.5–30 Hz range

#### Spectral Entropy (1)
Shannon entropy of the normalised PSD — measures spectral complexity. Normalised as a discrete probability distribution (sum to 1), giving entropy in bits:
```
H = −Σ p_i · log₂(p_i)
```

#### Wavelet Features (5)
DWT energy ratios using **Daubechies db4, level 4**: cA4, cD4, cD3, cD2, cD1.
Captures time-frequency localised energy distribution across frequency sub-bands.

#### Complexity Measures (2)
- **Higuchi Fractal Dimension (HFD)**: measures signal complexity / self-similarity (kmax=10)
- **Sample Entropy**: regularity measure; lower = more regular/predictable. Computed on the first
  100 samples of the 200-sample window (m=2, r=0.2·σ) — kept below the full window for the O(N²)
  cost, but raised from an earlier 50-sample version that was too short to be a stable estimate.

#### Permutation Entropy (1)
Bandt & Pompe (2002) permutation entropy (m=3, normalised). Encodes the rank ordering of consecutive samples. Robust for short, nonstationary windows — validated in infant EEG literature.

#### Phase-Amplitude Coupling (2)
Mean Vector Length (MVL) method:
- **θ→γ PAC**: phase of theta (4–8 Hz) × amplitude of gamma (30–45 Hz)
- **α→γ PAC**: phase of alpha (8–13 Hz) × amplitude of gamma (30–45 Hz)

PAC captures cross-frequency interactions that are known to be elevated during West Syndrome spasms, as slow oscillations modulate fast bursts of gamma activity. Implementation: Butterworth filter → Hilbert transform → MVL = |mean(A · e^{jφ})|.

### 4.3 Cross-Channel Features (55)
Upper triangle of the 11×11 **Pearson correlation matrix** between channels. Captures inter-channel synchrony — pathologically increased during hypsarrhythmia.

### 4.4 Total Features
**29 per channel × 11 channels + 55 cross-channel + 7 cardiac = 381 features**

### 4.5 Cardiac Features (7) — new modality

Derived from the recovered **ECG lead** (curve 37) by the separate
`src/ecg_processing.py` pipeline: 50 Hz notch → 5–35 Hz QRS band → R-peak
detection → per-sample HR series. Detection yields **1055 beats, median HR
135 bpm**, 90 % of RR intervals physiologically valid.

| Feature | Description |
|---|---|
| `ecg_hr_inst` | instantaneous HR within the window |
| `ecg_hr_mean10s` | mean HR over ±5 s |
| `ecg_hr_slope10s` | HR trend, bpm/s — tachycardia onset |
| `ecg_hr_delta10s` | HR now minus HR 10 s earlier |
| `ecg_sdnn30s` | RR standard deviation over ±15 s |
| `ecg_rmssd30s` | RMS of successive RR differences |
| `ecg_r_amp` | mean R-peak amplitude in the window |

**Rationale:** ictal tachycardia is well documented around seizures, and
autonomic change often *precedes* electrographic onset — an independent second
channel of evidence. HR visibly climbs **128 → 147 bpm** across the annotated
spasm cluster in this recording.

> **Leakage guard.** HRV is meaningless inside a 1-second window (~2.3 beats), so
> these read from a ±5 s / ±15 s context. Since CV holds out whole 60-second
> blocks, all context is **clipped to the window's own block** — otherwise a
> window at a block edge would pull cardiac data from the opposite CV fold. This
> mattered: `ecg_hr_slope10s` fell from p=0.0067 to p=0.057 once clipped, i.e.
> part of its apparent effect *was* leakage.

---

## 5. Class Imbalance Handling

With only 4.4% positive class, a naive classifier predicting always "non-spasm" achieves 95.6% accuracy — useless clinically. Three complementary strategies were used:

### sklearn Models (01–08)
- **SMOTE** (Synthetic Minority Over-sampling Technique) applied **inside each CV fold** on the training set only. Prevents synthetic samples from leaking into validation.
- `class_weight='balanced'` / `balanced_subsample` in all tree-based classifiers.

### PyTorch Deep Learning (09–12)
- **Focal Loss** (α=0.85, γ=2.0): down-weights easy negatives, focuses training on hard-to-classify spasm windows.
- **WeightedRandomSampler**: oversamples minority class in each mini-batch.
- **Data augmentation** on spasm windows: Gaussian noise, amplitude scaling (±15%), time shift (±100 ms), channel shuffle.

### MoE (11)
- Above PyTorch strategies + **feature-space noise augmentation**: 3× copies of spasm features with σ=1% noise, concatenated before training.

---

## 6. Cross-Validation Strategy

**StratifiedGroupKFold (5 splits)** with **60-second time blocks** as groups
(was plain `GroupKFold` — see below for why that changed).

This is critical for EEG:
- **Prevents temporal leakage**: adjacent windows share signal characteristics; random splits would inflate results dramatically.
- Each fold holds out a complete 60-second recording segment, simulating deployment on a new patient segment.
- With only 14 time groups, 5-fold CV leaves 2–3 groups in validation per fold.

StandardScaler (and, for the raw-EEG models, the per-channel amplitude scaler)
is fit **only on the training fold** in each iteration — never on validation data.

### Why `GroupKFold` was replaced

Of the 14 time-block groups, only **6 contain any spasm window at all** — the
other 8 are the quiet 8.5-minute tail after the spasm cluster ends. Plain
`GroupKFold` assigns groups to folds without looking at labels, so several
folds ended up with **zero spasm windows in the test set**, making F1/recall
for those folds either undefined or trivially 0. That is why the F1 standard
deviations in the results below are almost as large as the means.
`StratifiedGroupKFold` still respects group boundaries but actively spreads
those 6 positive-bearing groups across the 5 folds — every fold now gets at
least a handful of positive test examples. Full detail in `pipeline_breakdown.md` §6.

---

## 7. Models

| # | Model | Input | Strategy |
|---|---|---|---|
| 01 | Random Forest | 381 features | SMOTE + balanced_subsample, 500 trees |
| 02 | XGBoost | 381 features | scale_pos_weight, GPU cuda |
| 03 | LightGBM | 381 features | is_unbalance=True, histogram splits |
| 04 | SVM RBF | 381 features | class_weight='balanced', RBF kernel |
| 05 | Extra Trees | 381 features | Extremely randomised trees, SMOTE |
| 06 | Deep MLP | 381 features | 3-layer MLP (512-256-128), balanced |
| 07 | Stacking | 381 features | RF+XGB+ExtraTrees base (3) → LogisticRegression meta |
| 08 | Voting Ensemble | 381 features | Soft vote: RF+XGB+LGBM+SVM |
| 09 | BiLSTM | 11×200 raw | 2-layer BiLSTM + attention, focal loss |
| 10 | 1D CNN | 11×200 raw | Multi-scale conv (k=3/7/15), focal loss |
| 11 | **MoE** | 381 features | 4-expert MLP + sparse top-2 gating, focal loss |
| 12 | EEGNet | 11×200 raw | Depthwise+separable conv (Lawhern 2018) |

---

## 8. Results

**Full numbers (fold-by-fold breakdown, in-sample comparison, class-imbalance detail) live in
`results.md` — regenerated fresh by `evaluate.py` after every training run, never hand-copied here.**
The summary below is a snapshot after the pipeline corrections in `pipeline_breakdown.md`.

### Cross-Validation Summary (5-fold StratifiedGroupKFold)

Run on the **corrected pipeline**: 11 EEG channels (dead C4/CZ removed), CAR over
scalp electrodes only, 1–48 Hz bandpass, plus the 7-feature cardiac block.

| Model | Accuracy | F1-Score | ROC-AUC | Folds w/ positives |
|---|---|---|---|---|
| 01 Random Forest | 0.9813 | 0.7139 | 0.9853 | 5/5 |
| 02 XGBoost | 0.9749 | 0.7003 | 0.9868 | 5/5 |
| 03 LightGBM | 0.9780 | 0.6850 | 0.9841 | 5/5 |
| 04 SVM RBF | 0.9779 | 0.6050 | 0.9734 | 5/5 |
| 05 Extra Trees | 0.9827 | 0.7343 | 0.9828 | 5/5 |
| 06 Deep MLP | 0.9760 | 0.6626 | 0.9688 | 5/5 |
| 07 Stacking | 0.9744 | 0.7092 | 0.9865 | 5/5 |
| **08 Voting Ensemble** | 0.9794 | 0.7195 | **0.9881** | 5/5 |
| 09 BiLSTM | 0.9685 | 0.6148 | 0.8922 | 5/5 |
| **10 1D CNN** | **0.9824** | **0.7848** | 0.9435 | 5/5 |
| 11 MoE | 0.9802 | 0.7596 | 0.9467 | 5/5 |
| 12 EEGNet | 0.9421 | 0.5454 | 0.9504 | 5/5 |

Full per-fold breakdowns are in [`results.md`](results.md), regenerated by
`evaluate.py` on every run.

### Key Findings

1. **The 1D CNN (10) now leads on F1 (0.7848)**, taking the top spot from MoE
   (0.7596). Both raw-EEG and feature-based tracks improved once the dead
   electrodes stopped injecting crosstalk through the common average.

2. **ROC-AUC rose sharply for the classical models** — Voting Ensemble reaches
   0.9881, XGBoost 0.9868, Stacking 0.9865, versus ~0.966–0.969 before. Removing
   58 crosstalk features and the CAR-spread artifact is the most likely cause.

3. **⚠️ The ECG features do *not* explain the improvement.** An ablation under the
   same CV gives Random Forest 0.7087 (EEG only) → 0.7139 (EEG+ECG) and Extra
   Trees 0.7302 → 0.7343 — gains of ~0.005, an order of magnitude below the ±0.15
   fold spread. ECG-only scores ROC-AUC 0.57–0.58, barely above chance. The gains
   come from the **EEG** corrections. See `signal_inventory.md` for why the
   univariate p-values (p < 1e-6) were misleading.

4. **Every fold, for every model, has at least one positive test window** (5/5).
   This remains the effect of `StratifiedGroupKFold`; see `pipeline_breakdown.md` §6.

5. **EEGNet (12) still trails** (F1 0.5454) with high recall but low precision —
   consistent with the dataset being too small for it to learn spatial filters
   from scratch, rather than any remaining pipeline defect.

> ⚠️ **Not comparable to pre-correction runs.** Channel set, filter band,
> referencing and feature count all changed. These are a fresh baseline.

These numbers still describe one 13.9-minute recording of one infant patient — see §13 for why that limits what can be concluded from them.

---

## 9. Saved Artefacts

All models are saved to `outputs/models/` after being trained on the full dataset:

| File | Format | Load command |
|---|---|---|
| `model_01_rf.pkl` | joblib Pipeline | `joblib.load('outputs/models/model_01_rf.pkl')` |
| `model_02_xgb.pkl` | joblib Pipeline | same |
| `model_03_lgbm.pkl` | joblib Pipeline | same |
| `model_04_svm.pkl` | joblib Pipeline | same |
| `model_05_extratrees.pkl` | joblib Pipeline | same |
| `model_06_mlp.pkl` | joblib Pipeline | same |
| `model_07_stacking.pkl` | joblib Pipeline | same |
| `model_08_voting.pkl` | joblib Pipeline | same |
| `model_09_bilstm.pt` | PyTorch state_dict + `raw_mu`/`raw_std` scaler | `torch.load(...)` |
| `model_10_cnn1d.pt` | PyTorch state_dict + `raw_mu`/`raw_std` scaler | `torch.load(...)` |
| `model_11_moe.pt` | PyTorch state_dict | `torch.load(...)` |
| `model_11_moe_scaler.pkl` | StandardScaler (joblib) | must apply before MoE inference |
| `model_12_eegnet.pt` | PyTorch state_dict + `raw_mu`/`raw_std` scaler | `torch.load(...)` |

> Models 09/10/12 (raw-EEG) now carry their per-channel amplitude scaler
> (`raw_mu`, `raw_std`) inside the checkpoint itself — it must be applied to
> any new raw window before inference. See `pipeline_breakdown.md` §5.

Real cross-validation results (the ones that matter for generalization) are
written to `outputs/cv_results/cv_summary.json` by `run_all_models.py` on every
run, and rendered into `results.md` by `evaluate.py`.

---

## 10. Evaluation Scripts

| Script | Purpose |
|---|---|
| `run_all_models.py` | Run all 12 CV evaluations, save models, write real CV results to `outputs/cv_results/cv_summary.json` |
| `evaluate.py` | Load saved models, compute in-sample per-class metrics, combine with the real CV results above, write `docs/reports/results.md` |
| `visualise.py` | Generate 10 diagnostic figures → `outputs/figures/` |
| `save_models.py` | Standalone: train finals on full data and save (no CV) |

---

## 11. Codebase Structure

The project was reorganized into a standard `data/` / `src/` / `outputs/` / `docs/`
layout to make room for planned EMG (and other signal) expansion:

```
d:\Infantile\
├── data/
│   ├── eeg/
│   │   ├── raw/                  # eeg.nspack, spasms time stamp.xlsx
│   │   └── cache/                # .cache_features.npz, .cache_raw.npz
│   ├── emg/                      # empty — reserved for future EMG data
│   └── other/                    # empty — reserved for other signal modalities
│
├── src/
│   ├── preprocessing.py          # Shared pipeline (load → filter → features → CV utils)
│   ├── model_01_rf.py            # Random Forest
│   ├── model_02_xgb.py           # XGBoost
│   ├── model_03_lgbm.py          # LightGBM
│   ├── model_04_svm.py           # SVM RBF
│   ├── model_05_extratrees.py    # Extra Trees
│   ├── model_06_mlp.py           # Deep MLP
│   ├── model_07_stacking.py      # Stacking ensemble
│   ├── model_08_voting.py        # Soft-voting ensemble
│   ├── model_09_bilstm.py        # BiLSTM (raw EEG, GPU)
│   ├── model_10_cnn1d.py         # 1D CNN (raw EEG, GPU)
│   ├── model_11_moe.py           # Mixture of Experts (GPU)
│   ├── model_12_eegnet.py        # EEGNet (raw EEG, GPU)
│   ├── run_all_models.py         # Run all + compare + save + write cv_summary.json
│   ├── evaluate.py               # Load saved models → docs/reports/results.md
│   ├── visualise.py              # Diagnostic figures → outputs/figures/
│   ├── save_models.py            # Standalone model saving (no CV)
│   └── build_report_docx.py      # Generates the Word-format project report
│
├── outputs/
│   ├── models/                   # Saved model artefacts (13 files)
│   ├── figures/                  # Visualisation outputs
│   └── cv_results/cv_summary.json  # Real, live cross-validation results
│
└── docs/
    ├── protocols/                # Research protocol documents
    ├── presentations/            # Slides / proposal PDFs
    └── reports/                  # This file, analysis.md, pipeline_breakdown.md, results.md
```

Scripts assume they're run from the project root (e.g. `python src/run_all_models.py`),
since they use paths relative to that root rather than to their own file location.

---

## 12. Hardware & Environment

| Property | Value |
|---|---|
| GPU | NVIDIA RTX 2050 (4 GB) |
| CUDA | 12.5 |
| Python | 3.x (venv at `d:\Infantile\venv`) |
| Key libraries | PyTorch, scikit-learn, imbalanced-learn, XGBoost, LightGBM, PyWavelets, SciPy, NumPy |

All PyTorch models use `torch.device('cuda')` automatically when available.

---

## 13. Limitations & Future Work

1. **Small dataset, single patient, single recording**: 74 spasm windows come from 23 real
   spasm events in one 13.9-minute recording of one infant. Even with the corrected
   `StratifiedGroupKFold` (§6), every number in this project describes consistency
   *within this one recording* — none of it is evidence the model generalizes to a
   different baby, cap, or day. A multi-patient study with leave-one-patient-out
   validation is required before any clinical generalization claim.
2. **No EMG / muscle-artifact channel**: infantile spasms are myoclonic events, so the
   movement itself contaminates EEG in the same frequency ranges the feature set
   analyzes. Nothing here can currently separate "genuine ictal electrodecrement" from
   "the baby's muscles moving." The project's `data/emg/` folder is reserved for exactly
   this — the recommended next step is EEG+EMG fusion, not further EEG-only tuning.
3. **Threshold optimisation**: all models use the default 0.5 threshold. For clinical use, operating point should be optimised for sensitivity (high recall on spasms).
4. **Online detection**: current pipeline processes offline windows; real-time adaptation would require streaming windowing and latency constraints.
5. **MoE expert specialisation**: the 4 experts are initialised identically — explicit initialisation with frequency-specific feature subsets could further improve performance.

See `pipeline_breakdown.md` for the full list of processing fixes applied in this pass,
and `results.md` for the current fold-by-fold cross-validation numbers.
