# Signal Inventory — What Is Actually In This Recording

**Authoritative reference for every channel in `data/eeg/raw/eeg.nspack`.**
Verified against the recording's own Neurosoft *Montage manager*, and cross-checked
against the signal itself. Read this before touching the channel map.

- **Patient / study:** Patient 01, [redacted], recorded 2022-01-13
- **Device:** Neuron-Spectrum-5 (4/EPM) №1202 · Neuron-Spectrum.NET
- **Montage name:** `Pediatric EMG` · 20 derivations · headbox 32-electrode · reference `Ref`
- **Sample rate:** 200 Hz · **Duration:** 836.98 s (13.9 min) · 167,396 samples/channel
- **Clinical display filters:** LFF (HPF) 1 Hz · HFF (LPF) 70 Hz · Notch 50 Hz on

---

## 1. Why this document exists

For most of this project's life the channel map in `preprocessing.py` was
hand-written and **wrong**. It claimed the recording used
`AF7, AF3, F7, F3, FT7, FC3, T3, C3, CP3, CP4, TP8, P3, P4, T6`.

Almost none of those electrodes were placed. Two consequences went unnoticed for
a long time:

1. The **ECG lead was labelled `P3`** and discarded as an "artifact channel".
2. **Two dead electrodes were treated as valid EEG**, and — worse — their
   artifact was being spread into every other channel by the common average.

Both were only caught by comparing against the software's Montage manager.
The lesson is recorded here so the file's own metadata, not a hand-written
constant, stays the source of truth.

---

## 2. Curve inventory (all 50 curves in the archive)

| Curves | Bytes each | Status |
|---|---|---|
| 14 curves — see §3 | 669,584 | **Real signal** (13 EEG + 1 ECG) |
| 18, 19, 22, 23, 26, 27, 30, 31, 60 | 669,584 | Allocated but **every byte `0x00`** |
| 32, 36, 40–59, 61–65 | 0 | Empty files |

Only 23 curves are allocated at all; of those, 9 contain nothing but zeros.

---

## 3. Channel map (corrected)

### EEG — 9 scalp electrodes used for features and the common average

| Curve | Electrode | Notes |
|---|---|---|
| 16 | FP1 | |
| 17 | FP2 | |
| 20 | C3 | correlates 0.94 with curve 28 |
| 24 | T3 | |
| 25 | T4 | |
| 28 | O1 | |
| 29 | O2 | |
| 33 | FZ | |
| 35 | PZ | |

### EEG — 2 ear references (recorded, kept out of the CAR average)

| Curve | Electrode | Notes |
|---|---|---|
| 38 | A1 | reference; averaging references into a CAR is incorrect |
| 39 | A2 | reference; elevated amplitude (std 249 µV) |

### ECG — 1 lead

| Curve | Channel | Notes |
|---|---|---|
| **37** | **ECG** | previously mislabelled `P3` and discarded |

### DEAD — 2 electrodes, excluded

| Curve | Electrode | Signal present |
|---|---|---|
| 21 | C4 | 9 / 836 s (**1.1 %**) — median 1-sec std **0.000 µV** |
| 34 | CZ | 11 / 836 s (**1.3 %**) — median 1-sec std **0.000 µV** |

### NOT RECORDED

| Channel | Montage state | Data |
|---|---|---|
| EMG `[E1]` | enabled (green) | curve all-`0x00`; flat row in clinical display |
| CHIN L/C/R, EOG L/R, SpO2, Actimeter, DC1–8 | defined in montage vocabulary | never recorded |

> **Confidence note.** The electrode *set* (13 EEG + ECG) and the *counts* are
> certain — confirmed from the Montage manager. `ECG` (curve 37) and the two
> dead curves are confirmed from the signal itself. The **per-curve assignment
> of individual EEG electrode names is inferred from curve ordering** and should
> be treated as provisional until a curve-number-to-electrode listing is read
> out of the software.

---

## 4. Evidence

### Curve 37 is ECG, not "P3"

| Test | Result |
|---|---|
| Heart rate | median **140 bpm**; block trend 143 → 148 → 140 → 132 → 119 → 130 |
| Clinical display, same window | **128 → 147 bpm** — match |
| Amplitude | std 1212 µV, peak 6269 µV — cardiac scale (infant EEG is 50–150 µV) |
| Correlation with every EEG curve | ≤ 0.07 — electrically independent |
| RR-interval coefficient of variation | 0.105 (real ECG typically < 0.15) |
| Autocorrelation | clean harmonics at 2×/3×/4×/5× the beat interval |
| R-peak detection | 1055 peaks, 90 % of intervals physiologically valid |

### C4 and CZ are dead

Flat for ~99 % of the recording, with sporadic artifact spikes (curve 21 peaks at
4002 µV). This is **invisible in the clinical display** because bipolar
derivations subtract: with C4 dead, `FP2-C4` still shows FP2 and looks normal.

Independent confirmation for CZ, using the displayed midline derivations:

```
corr(FZ-CZ, FZ)  = +0.944     # if CZ were alive this would be well below 1
corr(CZ-PZ, -PZ) = +0.827
corr(FZ-CZ, CZ-PZ) = -0.343   # explained by FZ↔PZ correlation, not shared CZ
```

### Why leaving them in was harmful

After the common average reference, a dead channel becomes the *inverted average
of every other channel*:

```
curve 21:  std BEFORE CAR = 63.0 µV → AFTER CAR = 73.1 µV
           correlation with −(mean of other channels) = +0.53
```

So each dead electrode emerged from preprocessing looking like plausible EEG and
produced 29 real-looking features per window of pure crosstalk. Their artifact
spikes were also divided across the montage and subtracted from every channel —
roughly **308 µV of injected artifact** at the worst sample.

---

## 5. Known signal-quality issues

| Issue | Detail |
|---|---|
| **Sub-1 Hz drift** | PSD 0.1–0.5 Hz ≈ 2058 vs 1–4 Hz ≈ 84. With the old 0.5 Hz high-pass, **61 % of "delta" power sat in 0.5–1 Hz** — drift the clinician never sees (their display high-passes at 1 Hz). The pipeline now high-passes at 1 Hz and defines delta as 1–4 Hz. Any claim that "delta dominance = hypsarrhythmia" must be re-derived on the corrected band. |
| **50 Hz powerline** | Strong; notch-filtered. Curve "CP3" in the old labelling showed 89 % of 0.5–95 Hz power in 30–60 Hz before filtering. |
| **Hardware low-pass** | PSD collapses above ~70 Hz, consistent with the recorder's 70 Hz setting. Nothing above ~70 Hz is trustworthy. |
| **Electrode locator values are defaults** | Head circumference **55.0 cm** (nasion–inion 37.0, tragus–tragus 39.0). A 3-month-old's head is ~40 cm — these are adult-sized software defaults, never measured. Electrode positions were therefore never individually verified; treat precise spatial/source claims with caution. |
| **Curves 20 & 28 correlate 0.94** | Unusually high for two distinct electrodes. Not resolved; flagged. |

---

## 6. Data layout

EEG and ECG are processed by separate modules and cached separately, so either
can be regenerated without touching the other.

```
data/
├── eeg/
│   ├── raw/     eeg.nspack  (source archive: EEG + ECG + video + metadata)
│   │            spasms time stamp.xlsx  (23 annotated spasm intervals)
│   └── cache/   .cache_features.npz   1672 × 381  (EEG + ECG feature matrix)
│                .cache_raw.npz        1672 × 11 × 200  (raw EEG windows)
├── ecg/
│   └── cache/   .cache_ecg.npz        1672 × 7 cardiac features
│                                      + per-sample HR series + R-peak indices
├── emg/         empty — EMG was enabled in the montage but never recorded
└── other/       reserved for future modalities
```

```
src/
├── preprocessing.py     EEG: load → notch → 1-48 Hz → detrend → CAR → features
└── ecg_processing.py    ECG: load → 5-35 Hz QRS band → R-peaks → HR/HRV features
```

`eeg.nspack` is the source for both modalities — the ECG lead lives inside the
same archive — so `data/ecg/raw/` stays empty by design.

---

## 7. Feature vector — 381 columns

| Block | Count | Detail |
|---|---|---|
| Per-channel EEG | 11 × 29 = **319** | time-domain, spectral, wavelet, complexity, entropy, PAC |
| Cross-channel EEG | **55** | upper triangle of the 11 × 11 correlation matrix |
| Cardiac (ECG) | **7** | `ecg_hr_inst`, `ecg_hr_mean10s`, `ecg_hr_slope10s`, `ecg_hr_delta10s`, `ecg_sdnn30s`, `ecg_rmssd30s`, `ecg_r_amp` |
| **Total** | **381** | (was 455 with 13 mislabelled channels and no ECG) |

### Cardiac feature leakage guard

HRV cannot be measured inside a 1-second window (~2.3 beats at 140 bpm), so the
cardiac features read from a longer context: ±5 s for rate trend, ±15 s for
SDNN/RMSSD. Cross-validation holds out whole **60-second blocks**, so an
unclipped ±15 s context at a block edge would pull data from a neighbouring
block sitting in the opposite fold.

All ECG context is therefore **clipped to the 60-second block containing the
window** (`ecg_processing.GROUP_SEC`). Contexts near a block edge become
asymmetric; that is the intended trade.

This guard measurably mattered:

| Feature | p (spasm vs non-spasm), unclipped | p, clipped |
|---|---|---|
| `ecg_hr_slope10s` | 6.7e-03 | **5.7e-02** (loses significance) |
| `ecg_sdnn30s` | 2.0e-08 | 3.9e-06 |
| `ecg_rmssd30s` | 3.8e-09 | 3.7e-07 |

Part of the apparent HR-slope effect **was** leakage.

### Caveat on SDNN / RMSSD

These remain strongly significant after the guard, but they are computed over a
±15 s context *within* a block. Spasms cluster in the first 5.4 minutes, so an
elevated value may partly encode "this block contains spasms" rather than "this
window is a spasm." That is not cross-fold leakage — but a model leaning on it
may flag whole blocks rather than individual windows.

### ⚠️ Ablation result: the cardiac features do **not** improve detection

The univariate p-values above look impressive. They are misleading. A direct
ablation under the same 5-fold `StratifiedGroupKFold`:

| Model | Feature set | F1 | ROC-AUC |
|---|---|---|---|
| Random Forest | EEG + ECG (381) | 0.7139 ± 0.1464 | 0.9853 |
| Random Forest | EEG only (374) | 0.7087 ± 0.1523 | 0.9856 |
| Random Forest | **ECG only (7)** | **0.0220** | **0.5689** |
| Extra Trees | EEG + ECG (381) | 0.7343 ± 0.1458 | 0.9828 |
| Extra Trees | EEG only (374) | 0.7302 ± 0.1563 | 0.9842 |
| Extra Trees | **ECG only (7)** | **0.0105** | **0.5824** |

Adding ECG changes F1 by **+0.005 / +0.004** — an order of magnitude smaller than
the ±0.15 fold-to-fold standard deviation, i.e. indistinguishable from noise.
ROC-AUC is unchanged or marginally *worse*. On their own the cardiac features
score **AUC 0.57–0.58**, barely above the 0.50 chance line.

Random Forest importance agrees: the 7 ECG features take **0.8 %** of total
importance while making up 1.8 % of the feature vector — below their share. The
best-ranked cardiac feature is 90th of 381.

**Why the p-values misled.** With 1672 windows, a very small effect reaches
p < 1e-6 easily. Statistical significance measured group means; the classifier
needs per-window separability, and there isn't enough. This is a textbook
significance-vs-usefulness gap, and it is the reason the ablation was run rather
than trusting the p-values.

**What this means.** The performance improvement in the current results comes
from the *EEG* corrections — removing the two dead electrodes, fixing the CAR,
and the 1 Hz high-pass — **not** from the cardiac features. The ECG work remains
worth having: it corrected a factual error about the recording, and it provides a
validated heart-rate track (1055 beats, median 135 bpm). But it should not be
presented as improving spasm detection, because on this recording it does not.

A plausible reason: the ECG lead is a single derivation sampled at 200 Hz with a
70 Hz hardware low-pass, and the annotated spasms are 1–1.5 s events. Ictal
tachycardia operates over seconds to tens of seconds — a time scale that a
1-second detection window is poorly matched to, even when the effect is real.
