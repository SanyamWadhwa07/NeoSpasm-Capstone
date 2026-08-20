# FINAL REPORT — Automated Detection of Infantile Spasms from EEG

**Complete project record, from first principles to final results.**
Written to be readable without prior context. Every technical term is defined at
first use, and a full glossary sits in §12.

| | |
|---|---|
| **Project** | Machine-learning detection of epileptic spasms in West Syndrome from scalp EEG |
| **Data** | One 13.9-minute video-EEG recording, one infant patient |
| **Final best model** | 1D CNN — F1 **0.7848**, ROC-AUC 0.9435 |
| **Best ranking model** | Voting Ensemble — ROC-AUC **0.9881** |
| **Status** | Methodologically sound within this recording; **not** validated across patients |

---

# PART I — WHAT THIS IS

## 1. The clinical problem

### 1.1 West Syndrome

**West Syndrome** (also called *Infantile Epileptic Spasms Syndrome*, IESS) is a
severe form of epilepsy that begins in infancy, usually before age 1. It is
defined by three features:

1. **Infantile spasms** — sudden, brief muscle jerks (the body flexes or extends),
   lasting roughly 0.2–2 seconds. They occur in **clusters**: many spasms in a
   row over a few minutes, then a quiet period.
2. **Hypsarrhythmia** — a chaotic, very high-amplitude, disorganised EEG pattern
   seen *between* spasms. The name means "mountainous rhythm."
3. **Developmental regression** — the infant stops reaching milestones, or loses
   skills already gained.

It is a medical emergency. Every week of delay in effective treatment is
associated with worse cognitive outcome. Without treatment, roughly 5% of infants
die and most survivors have lasting intellectual disability.

### 1.2 Why automate detection

Spasms are short events buried in long recordings. Finding them currently requires
a clinician to watch hours of EEG. An automated detector could:

- flag events in real time, so treatment starts sooner
- reduce the review burden on scarce specialist time
- give an objective, reproducible measure of spasm frequency for tracking treatment response

### 1.3 What the EEG shows during a spasm

The characteristic ictal (= during-seizure) pattern is an **electrodecrement**: a
large slow wave followed by a sudden *flattening* of the EEG — voltage drops
sharply for a moment. Often superimposed with fast activity or sharp waves.

This is what the models are trained to recognise.

---

## 2. Definitions you need before reading further

| Term | Meaning |
|---|---|
| **EEG** (electroencephalogram) | Recording of the brain's electrical activity via electrodes on the scalp. Measured in **microvolts (µV)** — millionths of a volt. |
| **ECG** (electrocardiogram) | Recording of the heart's electrical activity. Much larger amplitude than EEG (millivolts vs microvolts). |
| **EMG** (electromyogram) | Recording of muscle electrical activity. Would capture the physical jerk of a spasm. |
| **Electrode** | A sensor placed on the scalp. Named by position using the international **10-20 system** (e.g. `FP1` = left frontopolar, `O2` = right occipital, `CZ` = centre-top). Odd numbers = left, even = right, `Z` = midline. |
| **Channel / curve** | One electrode's recorded signal over time. |
| **Montage** | The chosen set of electrodes and how they're combined for display. |
| **Derivation** | A displayed trace computed from two electrodes, e.g. `FP2-C4` means "voltage at FP2 minus voltage at C4." |
| **Sampling rate** | How many measurements per second. Here **200 Hz** = 200 samples/second/channel. |
| **Window** | A short slice of the recording that the model classifies. Here **1 second** = 200 samples. |
| **Ictal / interictal** | During a seizure / between seizures. |
| **Artifact** | Recorded signal that isn't brain activity — muscle movement, electrode problems, mains electricity, heartbeat. |

---

# PART II — THE DATA

## 3. The recording

| Property | Value |
|---|---|
| **Patient** | Patient 01, ward [redacted], CR [redacted] |
| **Age / sex** | 3 months, male |
| **Diagnosis** | West Syndrome |
| **Location** | [redacted], Punjab, India |
| **Recording date** | 2022-01-13 |
| **Device** | Neuron-Spectrum-5 (4/EPM) №1202, Neuron-Spectrum.NET software |
| **File** | `eeg.nspack` — a ZIP archive, 1.37 GB |
| **Duration** | 836.98 seconds (13.9 minutes) |
| **Sampling rate** | 200 Hz → 167,396 samples per channel |
| **Montage** | `Pediatric EMG`, 20 derivations, 32-electrode headbox, reference `Ref` |
| **Clinical display filters** | High-pass 1 Hz, low-pass 70 Hz, 50 Hz notch on |

The archive contains more than EEG: **1.38 GB of video** (4 segments × 2 cameras,
MP4) with synchronised audio, plus a time-alignment table linking video to the
EEG signal.

### 3.1 The spasm annotations

A clinician marked 23 spasms in `spasms time stamp.xlsx`:

| Metric | Value |
|---|---|
| Total spasms | **23** |
| First spasm | 58.0 s |
| Last spasm | 321.5 s |
| Cluster span | first ~5.4 minutes |
| After last spasm | ~8.5 minutes with none |
| Duration range | 1.0 – 1.5 s (mean 1.11 s) |
| Gap between spasms | 2.5 – 30.5 s (mean 10.8 s) |

**This uneven distribution matters enormously** — see §7.1. All spasms are in the
first 40% of the recording; the last 8.5 minutes are entirely spasm-free.

---

## 4. What channels actually exist

> This section is the single most important correction in the project. For most
> of its life, the code used a **hand-written channel map that was wrong**, and
> three serious defects followed from it.

### 4.1 The real channel set

Verified against the recording's own Neurosoft **Montage manager**:

**13 EEG electrodes:** `FP1 FP2 FZ A1 T3 C3 CZ C4 T4 A2 PZ O1 O2`
**Plus:** 1 ECG lead, and an EMG channel that was enabled but never recorded.

The archive holds 50 "curves" (channel slots). Only 14 contain real signal:

| Curve | Channel | Status |
|---|---|---|
| 16 | FP1 | ✅ scalp EEG |
| 17 | FP2 | ✅ scalp EEG |
| 20 | C3 | ✅ scalp EEG |
| **21** | **C4** | ❌ **DEAD** — flat 98.9% of recording |
| 24 | T3 | ✅ scalp EEG |
| 25 | T4 | ✅ scalp EEG |
| 28 | O1 | ✅ scalp EEG |
| 29 | O2 | ✅ scalp EEG |
| 33 | FZ | ✅ scalp EEG |
| **34** | **CZ** | ❌ **DEAD** — flat 98.7% of recording |
| 35 | PZ | ✅ scalp EEG |
| **37** | **ECG** | ⚕️ **cardiac lead** (was mislabelled `P3` and discarded) |
| 38 | A1 | ✅ ear reference |
| 39 | A2 | ✅ ear reference |

The other 36 curves are either all-zero bytes (unconnected slots: 18, 19, 22, 23,
26, 27, 30, 31, 60) or empty files (32, 36, 40–59, 61–65).

**Result: 11 usable EEG channels** (9 scalp + 2 ear references) **+ 1 ECG.**

### 4.2 The old (wrong) map

The code previously claimed:
`AF7, AF3, F7, F3, FT7, FC3, T3, C3, CP3, CP4, TP8, P3, P4, T6`

Almost none of those electrodes were placed. This produced three defects:

**Defect 1 — the ECG lead was thrown away.** Curve 37 was labelled `P3` and
excluded as "artifact channel (std ~1212 µV)."

*Evidence it's actually ECG:*

| Test | Result |
|---|---|
| Median heart rate | 140 bpm (clinical display shows 128–147) |
| Amplitude | std 1212 µV, peak 6269 µV — **cardiac scale**; infant EEG is 50–150 µV |
| Correlation with every EEG curve | ≤ 0.07 — electrically independent |
| RR-interval variability | CV = 0.105 (real ECG typically < 0.15) |
| Autocorrelation | clean harmonics at 2×, 3×, 4×, 5× the beat interval |

**Defect 2 — two dead electrodes treated as valid EEG.** C4 and CZ are flat
(median 1-second standard deviation = **0.000 µV**) for ~99% of the recording.

*Why nobody noticed:* bipolar derivations subtract. With C4 dead, the displayed
trace `FP2-C4` still shows FP2's activity and looks perfectly normal. The defect
is invisible on screen.

*Independent confirmation for CZ:*
```
corr(FZ-CZ, FZ)  = +0.944     # would be far below 1 if CZ carried signal
corr(CZ-PZ, -PZ) = +0.827
```

**Defect 3 — the common average turned dead channels into convincing fake signal.**
Explained fully in §6.4. Briefly: because the average of all channels is
subtracted from each channel, a dead channel comes out as *the inverted average of
every other channel* — looking like real EEG, producing 29 plausible-but-meaningless
features per window, while its artifact spikes contaminated every other channel.

### 4.3 EMG — enabled but never recorded

The montage has an `EMG [E1]` channel, visible in the software. **No samples were
captured**: its curve is entirely `0x00` bytes and the row is flat on screen.

This matters because spasms are *myoclonic* (muscle) events. EMG would capture
the physical jerk independently of the artifact it creates in the EEG — the single
most valuable missing signal. Current literature (e.g. IESS-FusionNet, 2025) fuses
EEG+EMG precisely for this reason.

### 4.4 Confidence levels

| Claim | Confidence |
|---|---|
| Electrode *set* is FP1/FP2/FZ/A1/T3/C3/CZ/C4/T4/A2/PZ/O1/O2 + ECG | **Certain** (Montage manager) |
| Curve 37 is ECG | **Certain** (signal evidence) |
| Curves 21 and 34 are dead | **Certain** (signal evidence) |
| EMG never recorded | **Certain** (all-zero + flat display) |
| *Which specific curve is which EEG electrode* | ⚠️ **Provisional** — inferred from curve ordering |

---

## 5. Known data-quality problems

| Issue | Detail | Handled? |
|---|---|---|
| **2 dead electrodes** | C4, CZ flat ~99% | ✅ excluded |
| **50 Hz mains noise** | Strong (India uses 50 Hz AC) | ✅ notch filter |
| **Sub-1 Hz drift** | PSD 0.1–0.5 Hz ≈ 2058 vs 1–4 Hz ≈ 84 | ✅ 1 Hz high-pass |
| **Hardware low-pass ~70 Hz** | Power collapses above 70 Hz | ⚠️ nothing above 70 Hz is trustworthy |
| **DC offset** | O2 has −60 µV mean | ✅ detrend |
| **Electrode positions never measured** | Locator holds adult defaults: 55 cm head circumference for a 3-month-old (should be ~40 cm) | ⚠️ no spatial claims supportable |
| **No EMG** | Never recorded | ❌ unfixable from this file |
| **Single patient** | One 13.9-min recording | ❌ unfixable from this file |

### 5.1 The hypsarrhythmia claim needs requalification

The original analysis reported **"delta activity = 91–93% of spectral power"** as
evidence of hypsarrhythmia. **Delta** = the 0.5–4 Hz frequency band (slow waves).

Breaking that band down:

| Sub-band | Share of 0.5–4 Hz power |
|---|---|
| 0.5–1 Hz (**drift, not brain activity**) | **61%** |
| 1–4 Hz (genuine delta) | 39% |

The clinician's display high-passes at 1 Hz, so they never see that 0.5–1 Hz
component. The pipeline now high-passes at 1 Hz and defines delta as 1–4 Hz.

**The 91–93% figure is not a valid measurement.** The hypsarrhythmia pattern may
well be genuinely present — it is a clinical diagnosis — but that specific number
must be re-derived on the corrected band before being cited.

---

# PART III — THE PIPELINE

## 6. Processing steps, in order

### 6.1 Load

Read the 11 EEG curves and the ECG curve from the ZIP archive, convert to µV.

### 6.2 Notch filter — 50 Hz

Removes mains electricity interference. A **notch filter** removes one narrow
frequency band and leaves everything else.

### 6.3 Bandpass filter — 1–48 Hz

A **bandpass filter** keeps frequencies inside a range and removes everything
outside it. **Butterworth order 4**, applied forward-and-backward (`filtfilt`) so
it introduces no time shift.

*Why 1 Hz on the low end* — matches the clinical display and removes the drift
that was inflating delta (§5.1). *Previously 0.5 Hz.*

*Why 48 Hz on the high end* — the gamma feature band is 30–45 Hz. The old filter
cut off at 40 Hz, so the top of the gamma band sat exactly on the filter's own
roll-off, meaning "gamma power" partly measured the filter rather than the brain.
*Previously 40 Hz.*

### 6.4 Common Average Reference (CAR)

EEG voltage is always *relative to something*. **CAR** re-references every channel
to the average of all scalp channels:

```
x_CAR(t) = x(t) − mean(all scalp channels at time t)
```

This suppresses noise common to the whole head (movement, mains) and emphasises
locally-specific activity.

**Two corrections were made here:**

1. **Ear references A1/A2 excluded from the average.** They aren't scalp EEG;
   folding references into a scalp average is methodologically wrong. They still
   *have* the CAR subtracted, so all channels share one reference.

2. **Dead electrodes removed from the average.** This was the serious one. With a
   dead channel (value ≈ 0) included, CAR gives:
   ```
   x_CAR = 0 − mean(others) = −mean(others)
   ```
   The dead channel emerges as **the inverted average of every other channel** —
   measured correlation **+0.53** — looking like plausible EEG. It then produced
   29 real-seeming features per window of pure crosstalk (58 total across both
   dead channels), and inflated the cross-channel correlation features.

   Simultaneously, the dead channels' sporadic artifact spikes (up to **4002 µV**)
   were divided across the montage and subtracted from every channel — injecting
   roughly **308 µV of artifact into all channels** at the worst sample.

### 6.5 Windowing and labelling

- **Window:** 1.0 second (200 samples)
- **Step:** 0.5 second → 50% overlap between consecutive windows
- **Label:** window = *spasm* if **any** sample inside falls in an annotated spasm interval

Result: **1672 windows — 74 spasm (4.4%), 1598 non-spasm (95.6%)**, an imbalance
ratio of about **1:22**.

*Why a 1-second window?* It isn't a generic choice — it matches this patient's
actual spasm durations (1.0–1.5 s). The literature more often uses 2–3 s windows,
which suit longer seizure discharges but would blur these short events.

### 6.6 Grouping for cross-validation

Each window is tagged with a **60-second block index**. Because consecutive
windows overlap by 50%, adjacent windows are near-duplicates — if one landed in
training and its neighbour in testing, the model would effectively be tested on
data it had already seen. Grouping by 60-second block prevents this.

This gives **14 groups** across the recording.

---

## 7. Feature extraction — 381 numbers per window

### 7.1 Per-channel EEG features (29 × 11 channels = 319)

| Group | Features | Count |
|---|---|---|
| **Time-domain** | mean, std, min, max, peak-to-peak, RMS, line length, Hjorth activity/mobility/complexity, skewness, kurtosis | 12 |
| **Spectral** | relative band power in delta (1–4 Hz), theta (4–8), alpha (8–13), beta (13–30), gamma (30–45), + peak frequency | 6 |
| **Spectral entropy** | Shannon entropy of the normalised power spectrum | 1 |
| **Wavelet** | Discrete wavelet transform (Daubechies db4, level 4) energy ratios | 5 |
| **Complexity** | Higuchi fractal dimension, sample entropy | 2 |
| **Permutation entropy** | Bandt & Pompe (m=3), robust for short windows | 1 |
| **Phase-amplitude coupling** | theta→gamma and alpha→gamma coupling strength | 2 |

**Feature definitions with formulas** (`x` = the windowed signal, `N` = 200 samples):

| Feature | Formula / method | What it captures | Why for spasms |
|---|---|---|---|
| **mean, std, min, max** | basic statistics | amplitude level and spread | electrodecrement = sudden amplitude drop |
| **peak-to-peak (p2p)** | `max(x) − min(x)` | total voltage swing | hypsarrhythmia is high-amplitude |
| **RMS** | `√(mean(x²))` | signal power | overall energy |
| **line length** | `Σ\|x[i+1] − x[i]\|` | waveform "wiggliness" — length of the traced curve | a classic seizure-detection feature; rises with both amplitude and frequency |
| **Hjorth activity** | `var(x)` | signal power | — |
| **Hjorth mobility** | `√(var(x′) / var(x))` | proxy for mean frequency | slowing during hypsarrhythmia |
| **Hjorth complexity** | `mobility(x′) / mobility(x)` | how far the shape departs from a pure sine | waveform morphology change |
| **skewness** | 3rd standardised moment | asymmetry of the amplitude distribution | spikes are asymmetric |
| **kurtosis** | 4th standardised moment | "peakedness" / heavy tails | sharp transients raise it |
| **band power** (×5) | Welch PSD integrated over each band ÷ total power | fraction of energy per frequency band | delta dominance is the hypsarrhythmia marker |
| **peak frequency** | `argmax(PSD)` over 0.5–30 Hz | dominant rhythm | — |
| **spectral entropy** | `−Σ pᵢ log₂ pᵢ`, `pᵢ` = normalised PSD | how spread-out the spectrum is | a flat/chaotic spectrum scores high; a single dominant rhythm scores low |
| **wavelet energy** (×5) | DWT (Daubechies db4, level 4) energy ratio per sub-band: cA4, cD4, cD3, cD2, cD1 | time–frequency localised energy | unlike Fourier, wavelets localise *when* a frequency occurs — suited to transient events |
| **Higuchi fractal dimension** | slope of `log L(k)` vs `log(1/k)`, k = 1…10 | waveform roughness / self-similarity | complexity drops during suppression |
| **sample entropy** | `−log(A/B)`, A/B = counts of matching sub-sequences at tolerance `r = 0.2σ`, `m = 2` | signal regularity — lower = more predictable | seizure activity is more rhythmic than background |
| **permutation entropy** | Shannon entropy of ordinal patterns (Bandt & Pompe, `m = 3`, normalised) | complexity from rank ordering only | robust to noise and amplitude; validated for short infant-EEG windows |
| **PAC** (×2) | Mean Vector Length: `\|mean(A_hi · e^{i·φ_lo})\|` via Butterworth + Hilbert | whether slow-wave *phase* modulates fast-wave *amplitude* | cross-frequency coupling is a documented hypsarrhythmia signature |

**Definition — PSD (power spectral density):** how signal power is distributed
across frequencies. Estimated here by **Welch's method** — split the window into
overlapping segments, compute each one's spectrum, average them. Averaging reduces
noise in the estimate at the cost of frequency resolution.

**Definition — Hilbert transform:** a mathematical operation that extracts the
*instantaneous phase* and *instantaneous amplitude* (envelope) of a signal. PAC
needs the phase of the slow band and the amplitude of the fast band, so both come
from Hilbert transforms of separately bandpass-filtered copies.

**Definition — DWT (discrete wavelet transform):** repeatedly splits the signal
into low- and high-frequency halves. `cA4` is the level-4 approximation (lowest
frequencies retained); `cD4`…`cD1` are the detail coefficients at successively
higher frequency bands.

*Fix applied:* sample entropy was computed on only the first 50 of 200 samples (a
speed shortcut) — below the ~100 samples needed for a stable estimate. Raised to 100.

### 7.2 Cross-channel features (55)

Pearson correlation between every pair of the 11 channels (upper triangle of the
11×11 matrix). Captures **inter-channel synchrony**, which is pathologically
increased during hypsarrhythmia.

### 7.3 Cardiac features from ECG (7)

Processed by a **separate module** (`src/ecg_processing.py`) because ECG needs a
different filter band and a different time scale from EEG.

```
load curve 37 → 50 Hz notch + 5–35 Hz QRS band → squared-energy envelope
   → R-peak detection with refractory period → reject implausible RR intervals
   → per-sample heart-rate series → 7 features
```

**Definitions:**
- **R-peak** — the tall spike of each heartbeat in an ECG.
- **RR interval** — time between consecutive R-peaks. Its inverse is heart rate.
- **SDNN** — standard deviation of RR intervals; overall heart-rate variability.
- **RMSSD** — root mean square of successive RR differences; short-term variability.

| Feature | Meaning |
|---|---|
| `ecg_hr_inst` | heart rate in this window |
| `ecg_hr_mean10s` | mean heart rate over ±5 s |
| `ecg_hr_slope10s` | heart-rate trend (bpm/s) — tachycardia onset |
| `ecg_hr_delta10s` | heart rate now minus 10 s ago |
| `ecg_sdnn30s` | RR standard deviation over ±15 s |
| `ecg_rmssd30s` | RMS of successive RR differences |
| `ecg_r_amp` | R-peak amplitude in window |

**Detection quality:** 1055 R-peaks, median HR **135 bpm**, 90% of RR intervals
physiologically valid. Per-minute HR matches the clinical display (minute 0:
129 bpm, minute 1: 135 bpm vs display's 128–147).

**Rationale:** *ictal tachycardia* — heart rate rising around seizures — is well
documented, and autonomic change often precedes electrographic onset. HR visibly
climbs **128 → 147 bpm** across the spasm cluster in this recording.

**Leakage guard:** heart-rate variability is meaningless inside a 1-second window
(~2.3 beats), so these features read from a ±5 s / ±15 s context. But
cross-validation holds out whole 60-second blocks — an unclipped ±15 s context at
a block edge would pull data from a block in the *opposite* fold. All context is
therefore **clipped to the window's own block**.

*This mattered:* `ecg_hr_slope10s` fell from p=0.0067 to p=0.057 once clipped.
Part of its apparent effect **was** leakage.

### 7.4 Total

**319 (per-channel EEG) + 55 (cross-channel) + 7 (cardiac) = 381 features**
*(previously 455, with 13 mislabelled channels and no ECG)*

---

# PART IV — VALIDATION

## 8. Cross-validation — and the bug that invalidated it

### 8.1 What cross-validation is

Split the data into 5 parts ("folds"). Train on 4, test on the held-out 1. Repeat
5 times so every part gets tested once. Average the results. This estimates how
well the model performs on **data it has not seen**.

### 8.2 The bug

The project used `GroupKFold`, which assigns groups to folds **without looking at
the labels**. Counting the actual data:

```
groups 0–5  (first ~5.4 min, spasm cluster):  74 spasm windows
groups 6–13 (last ~8.5 min, quiet tail):       0 spasm windows   ← 8 of 14 groups
```

Only **6 of 14 groups contain any spasm at all**. A label-blind 5-fold split
therefore produced folds with **zero spasm windows in the test set** — for those
folds, F1 and recall for the positive class are undefined or trivially zero.

**This is why the original F1 standard deviations (±0.27 to ±0.35) were nearly as
large as the means (0.40–0.63).** Most of that apparent "model instability" was a
guaranteed artifact of fold construction, not the models.

### 8.3 The fix

Switched to **`StratifiedGroupKFold`** — still respects group boundaries (no
overlapping-window leakage) but actively spreads the 6 spasm-bearing groups
across folds.

Verified on the real data:

| Fold | Test windows | Spasm windows |
|---|---|---|
| 1 | 360 | 16 |
| 2 | 360 | 23 |
| 3 | 240 | 4 |
| 4 | 360 | 16 |
| 5 | 352 | 15 |

**Every fold now has positive examples.** Previously several had none.

### 8.4 The reporting bug this exposed

`evaluate.py` contained a cross-validation function that was **never called**. The
CV numbers in the old report were a **hardcoded dictionary copy-pasted from an
earlier run**, then merged into the same table row as freshly computed *in-sample*
numbers (the model scored on its own training data), under headers that made both
look like held-out results.

`visualise.py` had the same defect — a hardcoded stale copy of the CV numbers that
it plotted into the comparison figures regardless of what the real run produced.

**Fixed:** `run_all_models.py` is now the single source of truth, writing real CV
results to `outputs/cv_results/cv_summary.json` on every run. `evaluate.py` and
`visualise.py` both read from it and compute no numbers of their own. CV and
in-sample metrics are now in separate, clearly labelled tables.

---

## 9. Other fixes applied

### 9.1 Raw-window amplitude was being erased

For the deep-learning models, each 1-second window was **z-scored individually**
(rescaled to zero mean, unit variance) — on the reasoning that it avoided leaking
statistics between windows.

That reasoning was right about leakage but wrong about cost. **Absolute amplitude
is the primary marker of both hypsarrhythmia and electrodecrement.** Z-scoring
every window separately means a genuinely high-amplitude spasm window and a
genuinely quiet window both come out at unit variance — the single most
discriminative property, deleted before the model ever sees it.

**Fixed:** windows stay in real µV. A single per-channel mean/std is fit on the
**training fold only** and applied to all windows, preserving relative amplitude
without leaking test statistics. The final deployed model uses a global scaler
saved into its checkpoint.

### 9.2 Complete list of defects found and fixed

| # | Defect | Fix |
|---|---|---|
| 1 | `GroupKFold` left folds with zero positives | → `StratifiedGroupKFold` |
| 2 | `evaluate.py` reported hardcoded stale CV numbers merged with in-sample | Live JSON, separate tables |
| 3 | `visualise.py` plotted hardcoded stale CV numbers | Reads live JSON |
| 4 | Per-window z-score erased amplitude | Fold-safe per-channel scaler |
| 5 | Gamma band (30–40 Hz) sat on the 40 Hz filter roll-off | Bandpass → 48 Hz, gamma → 30–45 Hz |
| 6 | Sample entropy used only 50 of 200 samples | → 100 samples |
| 7 | **Channel map entirely wrong** | Corrected against Montage manager |
| 8 | **ECG lead mislabelled `P3` and discarded** | Registered as ECG, new modality |
| 9 | **Two dead electrodes treated as valid EEG** | Excluded |
| 10 | CAR included dead channels + ear references | Scalp electrodes only |
| 11 | Delta band contaminated by sub-1 Hz drift | High-pass 0.5 → 1 Hz |
| 12 | ECG context windows crossed CV fold boundaries | Clipped to block |

---

# PART V — RESULTS

## 10. Final model performance

**5-fold StratifiedGroupKFold · 1672 windows · 74 spasm (4.4%) · single patient**

| # | Model | F1 | ROC-AUC | Precision | Recall | Accuracy |
|---|---|---|---|---|---|---|
| 🏆 **10** | **1D CNN** | **0.7848** ±0.13 | 0.9435 | 0.893 | 0.726 | 0.9824 |
| 11 | MoE (Mixture of Experts) | 0.7596 ±0.12 | 0.9467 | 0.708 | 0.858 | 0.9802 |
| 05 | Extra Trees | 0.7343 ±0.15 | 0.9828 | 1.000 | 0.601 | 0.9827 |
| 08 | Voting Ensemble | 0.7195 ±0.14 | **0.9881** 🏆 | 0.808 | 0.709 | 0.9794 |
| 01 | Random Forest | 0.7139 ±0.15 | 0.9853 | 0.908 | 0.615 | 0.9813 |
| 07 | Stacking | 0.7092 ±0.19 | 0.9865 | 0.677 | 0.829 | 0.9744 |
| 02 | XGBoost | 0.7003 ±0.17 | 0.9868 | 0.701 | 0.791 | 0.9749 |
| 03 | LightGBM | 0.6850 ±0.18 | 0.9841 | 0.788 | 0.647 | 0.9780 |
| 06 | Deep MLP | 0.6626 ±0.16 | 0.9688 | 0.769 | 0.615 | 0.9760 |
| 09 | BiLSTM | 0.6148 ±0.19 | 0.8922 | 0.640 | 0.659 | 0.9685 |
| 04 | SVM (RBF) | 0.6050 ±0.21 | 0.9734 | 1.000 | 0.469 | 0.9779 |
| 12 | EEGNet | 0.5454 ±0.12 | 0.9504 | 0.449 | 0.826 | 0.9421 |

### 10.1 Metric definitions

- **Precision** — of the windows flagged as spasm, what fraction really were. Low precision = many false alarms.
- **Recall (sensitivity)** — of the real spasms, what fraction were found. Low recall = missed spasms.
- **F1** — harmonic mean of precision and recall. The primary metric here.
- **ROC-AUC** — probability the model ranks a random spasm above a random non-spasm. 1.0 = perfect, 0.5 = coin flip. Threshold-independent.
- **Accuracy** — fraction of all windows classified correctly. **Misleading here**: always predicting "no spasm" scores 95.6%.

### 10.2 Which model to choose

| Need | Model | Why |
|---|---|---|
| **Best overall detector** | 1D CNN | Best F1 (0.7848), balanced 89% precision / 73% recall |
| **Best risk score** | Voting Ensemble | ROC-AUC 0.9881 — ranks near-perfectly, threshold tunable |
| **Fewest missed spasms** | MoE | 86% recall. Clinically often preferred — a missed spasm is worse than a false alarm |
| **Fewest false alarms** | Extra Trees / SVM | 100% precision, but recall drops to 60% / 47% |

### 10.3 Progression across the project

| Stage | Best F1 | Best ROC-AUC |
|---|---|---|
| Original (broken CV, wrong channels) | 0.6303 | 0.9725 |
| After CV fix | 0.7348 | 0.9688 |
| **After channel/CAR/filter fixes** | **0.7848** | **0.9881** |

Roughly **+24% F1** overall.

---

## 11. The ECG result — an honest negative

### 11.1 ECG alone cannot detect spasms

Using only the 7 cardiac features:

| Model | F1 | ROC-AUC | PR-AUC | Precision | Recall |
|---|---|---|---|---|---|
| SVM RBF | 0.0771 | **0.6140** | 0.0877 | 0.059 | 0.165 |
| XGBoost | **0.0887** | 0.5597 | 0.0684 | 0.070 | 0.143 |
| LightGBM | 0.0479 | 0.5588 | 0.0613 | 0.045 | 0.060 |
| Deep MLP | 0.0426 | 0.5497 | 0.0535 | 0.032 | 0.065 |
| Random Forest | 0.0220 | 0.5689 | 0.0623 | 0.019 | 0.026 |
| Extra Trees | 0.0105 | 0.5824 | 0.0640 | 0.009 | 0.013 |
| *random baseline* | — | *0.500* | *0.0443* | — | — |

**PR-AUC** (precision-recall area under curve) is the honest metric for rare
events. Random guessing at 4.4% prevalence gives 0.0443. The models reach
0.053–0.088 — at best twice random, and near-zero in absolute terms.

### 11.2 Adding ECG to EEG changes nothing

| Model | Feature set | F1 | ROC-AUC |
|---|---|---|---|
| Random Forest | EEG + ECG (381) | 0.7139 | 0.9853 |
| Random Forest | EEG only (374) | 0.7087 | 0.9856 |
| Extra Trees | EEG + ECG (381) | 0.7343 | 0.9828 |
| Extra Trees | EEG only (374) | 0.7302 | 0.9842 |

**Gain: +0.005 F1** — an order of magnitude below the ±0.15 fold-to-fold spread.
Indistinguishable from noise. ROC-AUC is flat or marginally *worse*.

Random Forest importance agrees: the 7 ECG features take **0.8%** of total
importance while being 1.8% of the feature vector. Best cardiac feature ranks
**90th of 381**.

### 11.3 Why the statistics misled

The cardiac features looked highly significant in isolation:

| Feature | p-value (spasm vs non-spasm) |
|---|---|
| `ecg_sdnn30s` | 3.9e-06 |
| `ecg_rmssd30s` | 3.7e-07 |

**With 1672 windows, a very small effect clears p < 1e-6 easily.** Statistical
significance describes a difference in *group means*. A classifier needs
*per-window separability* — and at AUC 0.57 the distributions overlap almost
entirely.

This is a textbook significance-vs-usefulness gap. Running the ablation instead of
trusting the p-values is the only reason it was caught. **Had it not been run, the
ECG would have been reported as a successful addition.**

### 11.4 Why cardiac features fail here — and what they're good for

The physiology is real (HR climbs 128→147 across the cluster), but:

1. **Time-scale mismatch.** Spasms are 1–1.5 s; the window is 1 s. Ictal tachycardia unfolds over seconds to tens of seconds — heart rate simply doesn't change fast enough to localise *which second* holds the spasm.
2. **7 features vs 374.** A tiny feature space describing a slow scalar.

**What the ECG track *is* good for:** a validated heart-rate signal (1055 beats,
median 135 bpm, 90% valid intervals). Useful for cluster-level analysis, autonomic
characterisation, or clinical monitoring — just not 1-second window classification.

**If pursuing this:** reframe to **cluster-level or onset-prediction on a 30–60 s
scale**. That matches the physiology instead of fighting it.

---

# PART VI — REFERENCE

## 12. Glossary

### Clinical / signal terms

| Term | Definition |
|---|---|
| **Artifact** | Recorded signal that isn't brain activity — muscle, movement, mains, heartbeat. |
| **Bandpass filter** | Keeps a frequency range, removes the rest. |
| **Butterworth filter** | A filter design with maximally flat response in the passband. "Order 4" = steepness of the cutoff. |
| **CAR** | Common Average Reference — re-reference each channel to the average of all scalp channels. |
| **Delta / theta / alpha / beta / gamma** | EEG frequency bands: 1–4, 4–8, 8–13, 13–30, 30–45 Hz. |
| **Derivation** | A displayed trace computed as the difference between two electrodes (e.g. `FP2-C4`). |
| **DWT** | Discrete Wavelet Transform — decomposes a signal into time-localised frequency bands. |
| **ECG / EEG / EMG** | Recording of heart / brain / muscle electrical activity. |
| **Electrodecrement** | Sudden EEG flattening — the hallmark ictal spasm pattern. |
| **`filtfilt`** | Applies a filter forward then backward, cancelling phase distortion (but doubling the effective roll-off). |
| **Hilbert transform** | Extracts instantaneous phase and amplitude envelope of a signal. |
| **Hypsarrhythmia** | Chaotic, high-amplitude, disorganised interictal EEG defining West Syndrome. |
| **Ictal / interictal** | During a seizure / between seizures. |
| **10-20 system** | International electrode-naming convention. Odd = left, even = right, `Z` = midline. |
| **Montage** | The chosen set of electrodes and how they are combined for display. |
| **Notch filter** | Removes one narrow frequency band (here 50 Hz mains). |
| **PSD** | Power Spectral Density — how power is distributed across frequency. |
| **Reference electrode** | The electrode all voltages are measured against. EEG has no absolute zero. |
| **R-peak / RR interval** | The tall spike of a heartbeat / time between consecutive beats. |
| **SDNN / RMSSD** | Heart-rate variability: overall RR standard deviation / short-term successive differences. |
| **Tachycardia** | Elevated heart rate. *Ictal tachycardia* = heart-rate rise around a seizure. |
| **Welch's method** | PSD estimation by averaging spectra of overlapping segments. |
| **µV (microvolt)** | Millionth of a volt. EEG: 50–150 µV. ECG: ~1000+ µV. |

### Machine-learning terms

| Term | Definition |
|---|---|
| **Ablation** | Removing a component to measure its actual contribution. |
| **AdamW** | Optimiser; Adam with decoupled weight decay for better regularisation. |
| **Attention pooling** | Learning which timesteps to weight when collapsing a sequence to a vector. |
| **Augmentation** | Creating extra training examples by perturbing real ones (noise, scaling, shifting). |
| **Bagging** | Training models on random resamples and averaging — reduces variance. |
| **BatchNorm / LayerNorm** | Normalisation layers that stabilise and speed up training. |
| **Boosting** | Training models sequentially, each correcting the last — reduces bias. |
| **Class imbalance** | One class far rarer than the other (here 1:22). |
| **Class weight** | Multiplier making errors on the rare class cost more. |
| **Convolution (1D)** | Sliding a learned filter along the time axis to detect local patterns. |
| **Cross-validation** | Train/test on rotating data splits to estimate unseen-data performance. |
| **Depthwise / separable convolution** | Factorised convolutions that cut parameter count sharply. |
| **Dropout** | Randomly zeroing units during training to prevent co-adaptation. |
| **Early stopping** | Halting training when validation performance stops improving. |
| **ELU / GELU / ReLU** | Activation functions introducing non-linearity. |
| **Ensemble** | Combining several models' predictions. |
| **F1 score** | Harmonic mean of precision and recall: `2PR/(P+R)`. |
| **Focal loss** | `−α(1−p)^γ log(p)` — down-weights easy examples so training focuses on hard ones. |
| **Fold** | One train/test split in cross-validation. |
| **Gating network** | In a Mixture of Experts, the component that routes each input to experts. |
| **Gradient clipping** | Capping gradient magnitude to prevent unstable updates. |
| **Hyperparameter** | A setting chosen before training (vs a *parameter*, learned from data). |
| **Inductive bias** | The assumptions a model makes in order to generalise. |
| **Kernel trick** | Computing similarities in a high-dimensional space without constructing it. |
| **Leakage** | Test information reaching training — inflates results dishonestly. |
| **LSTM** | Recurrent network with gates that retain information across long sequences. |
| **Meta-learner** | In stacking, the model trained on base models' predictions. |
| **Out-of-fold prediction** | A prediction made on data the model didn't train on — required for honest stacking. |
| **Overfitting** | Learning the training set's noise rather than generalisable structure. |
| **PR-AUC** | Precision-Recall area under curve; the honest metric for rare events. Baseline = prevalence. |
| **Precision** | Of predicted positives, how many were right: `TP/(TP+FP)`. |
| **Recall (sensitivity)** | Of real positives, how many were found: `TP/(TP+FN)`. |
| **Regularisation** | Any technique discouraging overfitting (L2, dropout, early stopping). |
| **ROC-AUC** | Probability a random positive is ranked above a random negative. 1.0 perfect, 0.5 chance. |
| **Scheduler** | Adjusts learning rate over training (e.g. cosine annealing). |
| **SMOTE** | Synthetic Minority Over-sampling — interpolates new rare-class examples between neighbours. |
| **Softmax** | Converts scores into probabilities summing to 1. |
| **Squeeze-and-Excitation (SE)** | Learns a per-channel importance weight. |
| **Stacking** | Ensemble where a meta-learner combines base learners' predictions. |
| **StratifiedGroupKFold** | CV respecting group boundaries *and* balancing classes across folds. |
| **Soft voting** | Averaging predicted probabilities across models (vs *hard* = majority label). |
| **Window** | Short signal slice classified by the model (here 1 s / 200 samples). |

## 13. Project layout

```
d:\Infantile\
├── data/
│   ├── eeg/raw/      eeg.nspack (EEG+ECG+video), spasms time stamp.xlsx
│   ├── eeg/cache/    .cache_features.npz (1672×381), .cache_raw.npz (1672×11×200)
│   ├── ecg/cache/    .cache_ecg.npz (1672×7 + HR series + R-peaks)
│   ├── emg/          empty — EMG enabled in montage but never recorded
│   ├── other/        reserved
│   └── README.md     layout + rationale
│
├── src/
│   ├── preprocessing.py     EEG: load → notch → 1-48 Hz → detrend → CAR → features
│   ├── ecg_processing.py    ECG: load → QRS band → R-peaks → HR/HRV features
│   ├── model_01..12_*.py    the 12 classifiers
│   ├── run_all_models.py    CV + train + write cv_summary.json
│   ├── evaluate.py          → docs/reports/results.md
│   ├── visualise.py         → outputs/figures/
│   ├── save_models.py       standalone final-model training
│   └── build_report_docx.py → West_Syndrome_EEG_Report.docx
│
├── outputs/
│   ├── models/       13 trained artefacts
│   ├── figures/      10 diagnostic plots
│   └── cv_results/   cv_summary.json ← single source of truth for CV numbers
│
└── docs/reports/
    ├── FINAL.md              this document
    ├── signal_inventory.md   authoritative channel reference + evidence
    ├── pipeline_breakdown.md full methodology and every fix
    ├── results.md            per-fold results (auto-generated)
    ├── analysis.md           original dataset analysis (corrected)
    ├── report.md             project report
    └── West_Syndrome_EEG_Report.docx
```

### Running it

```bash
# from project root
python src/run_all_models.py     # CV + train all 12 → cv_summary.json
python src/evaluate.py           # → docs/reports/results.md
python src/visualise.py          # → outputs/figures/
python src/build_report_docx.py  # → Word report
python src/ecg_processing.py     # ECG only — prints HR summary

# force cache rebuild
rm -f data/eeg/cache/*.npz data/ecg/cache/*.npz
```

## 14. Model architectures, hyperparameters, and design rationale

### 14.0 Why 12 models, and the two-track design

The project deliberately runs **two parallel tracks** on the same windows, because
they test different hypotheses about *where the discriminative information lives*:

| Track | Input | Hypothesis being tested |
|---|---|---|
| **Feature-based** (01–08, 11) | 381 hand-engineered numbers | "Domain knowledge about EEG — band power, complexity, coupling — captures what matters. A model just needs to combine those numbers well." |
| **Raw-signal** (09, 10, 12) | 11 × 200 raw waveform | "The relevant pattern is a *shape in time* that hand-engineered summaries destroy. A network should learn its own filters." |

Within the feature track, models are chosen to span **different inductive biases** —
different built-in assumptions about how data behaves — so that if one family's
assumption is wrong, another's may hold:

- **Tree ensembles** (01, 02, 03, 05): assume the decision boundary is axis-aligned
  and piecewise-constant. Excellent for tabular data with mixed feature scales.
- **Kernel methods** (04): assume a smooth boundary in a high-dimensional implicit
  space. Strong when features ≫ samples.
- **Neural** (06, 11): assume smooth, learnable non-linear interactions between features.
- **Ensembles of ensembles** (07, 08): assume different models make *different*
  mistakes, so combining them cancels error.

**Definition — inductive bias:** the set of assumptions a model makes to
generalise beyond training data. No model is assumption-free; choosing a model
*is* choosing assumptions.

**Definition — hyperparameter:** a setting chosen before training (tree count,
learning rate, layer width), as opposed to a *parameter*, which is learned from
data.

---

### 14.1 Shared components for the feature-based models (01–08)

Every classical model is wrapped in the same **`imblearn.Pipeline`**, which
applies three stages *inside each cross-validation fold*:

```
StandardScaler → SMOTE → classifier
```

**Why a pipeline rather than preprocessing up front:** if scaling or oversampling
were applied to the whole dataset before splitting, information from the test fold
would influence the training data — **leakage**. A pipeline refits every stage on
the training fold alone, each fold.

| Stage | What it does | Why |
|---|---|---|
| **StandardScaler** | Rescales each feature to mean 0, std 1 | The 381 features have wildly different units (µV, Hz, dimensionless ratios). SVM and MLP are scale-sensitive; without it, large-magnitude features dominate. |
| **SMOTE** (`k_neighbors=3`) | *Synthetic Minority Over-sampling Technique* — creates synthetic spasm examples by interpolating between a real spasm window and one of its 3 nearest spasm neighbours in feature space | With 74 positives vs 1598 negatives, most classifiers would minimise loss by predicting "never a spasm." SMOTE rebalances the training set without simply duplicating rows. `k=3` (rather than the default 5) because there are so few positives that distant neighbours would produce unrealistic synthetic points. |
| **Classifier** | The model itself | — |

---

### 14.2 Model 01 — Random Forest

**What it is.** An ensemble of decision trees. Each tree is trained on a bootstrap
resample of the data and considers a random subset of features at each split; the
forest averages their votes.

**Definition — bagging:** training many models on random resamples and averaging,
which reduces *variance* (sensitivity to the particular training sample).

```python
RandomForestClassifier(
    n_estimators        = 500,                    # number of trees
    max_depth           = None,                   # grow until pure
    min_samples_leaf    = 2,                      # ≥2 samples per leaf — mild regularisation
    class_weight        = 'balanced_subsample',   # reweight classes per bootstrap
    random_state        = 42,
    n_jobs              = -1,
)
```

**Why chosen.** The strongest general-purpose baseline for tabular data. It handles
non-linear interactions, is insensitive to feature scaling and outliers, and
provides **feature importances** — which is how we discovered the ECG features
contribute only 0.8% of total importance.

**`class_weight='balanced_subsample'`** recomputes class weights for each tree's
bootstrap sample, which pairs better with bagging than a single global weighting.

**Result:** F1 0.7139, ROC-AUC 0.9853, precision 0.908, recall 0.615 — high
precision, conservative on recall.

---

### 14.3 Model 02 — XGBoost

**What it is.** *Gradient boosting* — trees built **sequentially**, each new tree
trained to correct the residual errors of the ensemble so far.

**Definition — boosting vs bagging:** bagging builds trees independently and
averages (reduces variance); boosting builds them in sequence, each fixing the
last (reduces *bias*). Boosting is usually more accurate but more prone to
overfitting.

```python
XGBClassifier(
    n_estimators      = 500,
    max_depth         = 6,        # shallow trees — boosting prefers weak learners
    learning_rate     = 0.05,     # small steps; more trees, less overfitting
    subsample         = 0.8,      # row sampling per tree
    colsample_bytree  = 0.8,      # feature sampling per tree
    min_child_weight  = 3,        # min summed instance weight in a leaf
    gamma             = 1,        # min loss reduction to make a split
    scale_pos_weight  = ~21,      # ratio of negatives to positives
    eval_metric       = 'logloss',
    device            = 'cuda',
)
```

**Why chosen.** State of the art for tabular classification. Included specifically
to contrast *boosting* against Random Forest's *bagging* on the same features.

**`scale_pos_weight ≈ 21`** is XGBoost's native imbalance handling — it multiplies
the gradient of positive examples by ~21, matching the 1:22 class ratio. Used
*in addition to* SMOTE.

**Result:** F1 0.7003, ROC-AUC 0.9868 — among the best rankers.

---

### 14.4 Model 03 — LightGBM

**What it is.** Another gradient-boosting library, differing from XGBoost in two
ways: it bins continuous features into **histograms** (faster splits), and grows
trees **leaf-wise** (splitting the leaf with highest loss reduction) rather than
level-wise.

```python
LGBMClassifier(
    n_estimators      = 500,
    max_depth         = 8,
    num_leaves        = 63,       # leaf-wise growth control
    learning_rate     = 0.05,
    subsample         = 0.8,
    colsample_bytree  = 0.8,
    min_child_samples = 5,        # low, because positives are scarce
    is_unbalance      = True,     # auto-reweight classes
)
```

**Why chosen.** Tests whether a *different boosting strategy* (leaf-wise,
histogram-based) beats XGBoost's on a wide feature vector. Leaf-wise growth can
capture asymmetric structure that level-wise growth misses.

**`min_child_samples=5`** is deliberately low — the default (20) would prevent the
tree from ever isolating the rare spasm class.

**Result:** F1 0.6850, ROC-AUC 0.9841 — very close to XGBoost; the boosting
strategy difference didn't matter much here.

---

### 14.5 Model 04 — SVM with RBF kernel

**What it is.** A *Support Vector Machine* finds the boundary that maximises the
**margin** — the gap between the boundary and the nearest examples of each class.
The **RBF (radial basis function) kernel** implicitly maps data into an
infinite-dimensional space where a linear boundary can represent a highly
non-linear one in the original space.

**Definition — kernel trick:** computing similarities in a high-dimensional space
without ever explicitly constructing the coordinates.

```python
SVC(
    kernel       = 'rbf',
    C            = 10.0,          # penalty for misclassification; high = tight fit
    gamma        = 'scale',       # kernel width = 1/(n_features · X.var())
    class_weight = 'balanced',
    probability  = True,          # enables predict_proba (needed for ROC-AUC)
)
```

**Why chosen.** SVMs are strongest precisely when the feature count is large
relative to the sample count — exactly this situation (381 features, 1672 samples,
only 74 positives). A margin-maximising boundary is a genuinely different
assumption from trees' axis-aligned splits.

**`probability=True`** costs extra training time (internally runs Platt scaling
with its own cross-validation) but is required to produce the ranked scores that
ROC-AUC needs.

**Result:** F1 0.6050, ROC-AUC 0.9734 — **precision 1.000, recall 0.469.** The
most conservative model: never wrong when it fires, but misses over half the
spasms.

---

### 14.6 Model 05 — Extra Trees

**What it is.** *Extremely Randomised Trees.* Like Random Forest, but at each
split it picks the threshold **at random** rather than searching for the optimal
one.

```python
ExtraTreesClassifier(
    n_estimators     = 500,
    max_depth        = None,
    min_samples_leaf = 1,
    class_weight     = 'balanced_subsample',
    bootstrap        = True,
)
```

**Why chosen.** The extra randomness reduces variance further than Random Forest,
which is valuable when the training signal is noisy — and with 74 positives, it
is. Also much faster, since no threshold search is performed.

**Result:** F1 0.7343, ROC-AUC 0.9828, **precision 1.000**, recall 0.601 — best
of the tree family on F1, and perfectly precise.

---

### 14.7 Model 06 — Deep MLP

**What it is.** A *Multi-Layer Perceptron* — a fully-connected feed-forward neural
network operating on the 381-feature vector.

```python
MLPClassifier(
    hidden_layer_sizes   = (512, 256, 128, 64),   # 4 hidden layers, tapering
    activation           = 'relu',
    solver               = 'adam',
    alpha                = 1e-3,                  # L2 weight regularisation
    batch_size           = 64,
    learning_rate        = 'adaptive',
    learning_rate_init   = 1e-3,
    max_iter             = 300,
    early_stopping       = True,
    validation_fraction  = 0.15,
    n_iter_no_change     = 20,
)
```

**Why chosen.** Tests whether *smooth non-linear interactions* between features —
the kind trees approximate only as staircases — carry extra signal. The tapering
width (512→256→128→64) progressively compresses the representation.

**`early_stopping=True`** holds out 15% of the training fold and halts when
validation stops improving for 20 iterations — essential, since a 4-layer network
on 74 positives would otherwise memorise the training set.

**Result:** F1 0.6626, ROC-AUC 0.9688 — respectable but below the tree ensembles.

---

### 14.8 Model 07 — Stacking ensemble

**What it is.** *Stacked generalisation.* Several **base learners** make
predictions; a **meta-learner** is then trained on those predictions to decide how
to combine them.

```
base learners (each its own SMOTE pipeline):
    ├── Random Forest
    ├── XGBoost
    └── Extra Trees
                 ↓  out-of-fold predicted probabilities (internal 3-fold CV)
meta-learner: LogisticRegression(C=1.0, class_weight='balanced', max_iter=500)
```

**Why chosen.** Different model families make *different* mistakes. Where Random
Forest and XGBoost disagree, the meta-learner can learn which to trust in that
region of feature space — something simple averaging cannot do.

**`cv=3` (internal)** means base learners generate **out-of-fold** predictions to
train the meta-learner. Critical: if the meta-learner saw base predictions on data
the bases had trained on, those predictions would be unrealistically good and the
meta-learner would over-trust them.

**`passthrough=False`** — the meta-learner sees only the 3 base probabilities, not
the original 381 features. This keeps the meta-learner simple and avoids
overfitting.

> ⚠️ **Documentation correction.** Earlier project docs described this as
> "RF + XGBoost + LightGBM + ExtraTrees." The code uses **three** base learners —
> RF, XGBoost, Extra Trees. **No LightGBM.**

**Result:** F1 0.7092, ROC-AUC 0.9865.

---

### 14.9 Model 08 — Soft Voting ensemble

**What it is.** Four independent models each output a probability; the ensemble
averages them.

```
├── Random Forest  (300 trees, balanced_subsample)
├── XGBoost        (300 trees, depth 6, lr 0.05, scale_pos_weight 20)
├── LightGBM       (300 trees, is_unbalance=True)
└── SVM RBF        (C=10, gamma='scale', balanced)
        ↓
   soft voting = mean of the four probabilities
```

**Why chosen.** A simpler, more robust alternative to stacking — no meta-learner
means no risk of the meta-learner overfitting. Averaging reduces variance
mechanically. Including the SVM matters: its assumptions differ most from the
three tree models, so its errors are least correlated with theirs.

**Definition — soft vs hard voting:** *hard* voting counts predicted labels
(majority wins); *soft* voting averages probabilities. Soft is preferred here
because it preserves confidence, which ROC-AUC needs.

**Result:** F1 0.7195, **ROC-AUC 0.9881 — the best ranker of all 12 models.**

---

### 14.10 Shared training procedure for the deep models (09, 10, 12)

All three raw-signal networks share one training recipe:

| Component | Setting | Why |
|---|---|---|
| **Optimiser** | AdamW, lr 1e-3, weight_decay 1e-4 | AdamW decouples weight decay from the gradient update — better regularisation than plain Adam |
| **Loss** | Focal Loss (α=0.85, γ=2.0) | see below |
| **Scheduler** | CosineAnnealingLR (EEGNet: CosineAnnealingWarmRestarts, T₀=20) | smoothly decays the learning rate, helping convergence |
| **Sampler** | WeightedRandomSampler | each mini-batch is drawn so spasm windows appear far more often than their 4.4% base rate |
| **Augmentation** | ×4 (×5 for EEGNet) on spasm windows | Gaussian noise (σ = 5% of signal std), amplitude scaling (±15%), time shift (±100 ms) |
| **Gradient clipping** | max-norm 1.0 | prevents exploding gradients, especially in the LSTM |
| **Early stopping** | patience 15 epochs on validation F1 | max 80 epochs; restores the best checkpoint |
| **Scaling** | per-channel mean/std fit on the **training fold only** | preserves amplitude (§9.1) without leaking test statistics |

**Focal Loss — definition and why.** Standard cross-entropy treats all examples
equally, so 1598 easy negatives drown out 74 hard positives. Focal loss
down-weights examples the model already classifies confidently:

```
FL(p_t) = −α_t · (1 − p_t)^γ · log(p_t)
```

- `p_t` — the predicted probability of the *correct* class
- `(1 − p_t)^γ` with **γ = 2.0** — an example already predicted at p=0.9 contributes
  (0.1)² = 1% of its normal weight; a hard example at p=0.1 keeps (0.9)² = 81%.
  Training focuses on what it's getting wrong.
- **α = 0.85** — additionally up-weights the positive class.

**Why augmentation is safe here.** Noise, mild amplitude scaling and small time
shifts produce windows that remain physiologically plausible EEG. Augmentation is
applied **only to training-fold spasm windows**, never to validation.

---

### 14.11 Model 09 — BiLSTM with attention

**What it is.** A *Bidirectional Long Short-Term Memory* network. An **LSTM** is a
recurrent network with gates that let it retain information across long sequences;
**bidirectional** means one LSTM reads the 200 timesteps forward and another reads
backward, so every timestep has both past and future context.

```
input (batch, 11 channels, 200 timesteps)
   → permute → (batch, 200, 11)          # LSTM expects (time, features)
   → LSTM(input=11, hidden=128, layers=2, bidirectional, dropout=0.4)
                                          → (batch, 200, 256)
   → attention: Linear(256 → 1) → softmax over time
   → context = Σ (output × attention weight)      → (batch, 256)
   → Dropout(0.4) → Linear(256 → 64) → BatchNorm → ReLU
   → Dropout(0.4) → Linear(64 → 1) → sigmoid
```

**Parameters: 556,546**

**Why chosen.** Tests whether the *temporal order* of the waveform matters — the
electrodecrement is a sequence (large slow wave, **then** flattening), and feature
extraction discards that ordering entirely.

**Why attention pooling** rather than taking the final LSTM state: a spasm may
occupy any part of the 1-second window. Attention lets the network learn *which
timesteps to weight*, instead of assuming the end of the window is most
informative.

**Result:** F1 0.6148, ROC-AUC 0.8922 — **the weakest ROC-AUC of all 12.** With
only 74 positive sequences, the recurrent model has too little data to learn
reliable temporal dynamics.

---

### 14.12 Model 10 — Multi-scale 1D CNN 🏆

**What it is.** A convolutional network that slides learned filters along the time
axis. **Multi-scale** means each block runs four different filter widths in
parallel and concatenates their outputs.

```
input (batch, 11, 200)

stem:      Conv1d(11 → 64, kernel=7) → BatchNorm → GELU

block 1:   MultiScaleConv(64 → 128)  → SEBlock(128)   → AvgPool(2) → (batch,128,100)
block 2:   MultiScaleConv(128 → 256) → SEBlock(256)   → AvgPool(2) → (batch,256, 50)
block 3:   MultiScaleConv(256 → 256) → SEBlock(256)                → (batch,256, 50)

           → AdaptiveAvgPool1d(1) → (batch, 256)
           → Dropout(0.4) → Linear(256 → 64) → BatchNorm → ReLU
           → Dropout(0.4) → Linear(64 → 1) → sigmoid

MultiScaleConv(in → out):
    four parallel branches, kernels 3 / 7 / 15 / 31, each producing out/4 channels
    concatenate → add 1×1 residual projection of the input

SEBlock (Squeeze-and-Excitation, reduction=4):
    global average pool → Linear(C → C/4) → ReLU → Linear(C/4 → C) → Sigmoid
    → multiply each channel by its learned weight
```

**Parameters: 1,629,409**

**Why chosen.** At 200 Hz, the four kernel widths cover **15 ms, 35 ms, 75 ms and
155 ms** simultaneously. This matters because a spasm has structure at multiple
timescales at once — sharp transients *and* a slow envelope. A single fixed kernel
would have to choose.

**Why Squeeze-and-Excitation.** SE learns a per-channel importance weight,
effectively letting the network decide *which EEG electrodes matter* for a given
window — a learned, data-driven version of channel selection.

**Why residual connections.** The 1×1 projection added to each block's output
gives gradients a direct path backward, allowing deeper stacking without
degradation.

**Result: F1 0.7848 — best of all 12 models.** ROC-AUC 0.9435, precision 0.893,
recall 0.726.

> **A caveat worth stating.** This is 1.6 M parameters trained on 74 positive
> examples — roughly 22,000 parameters per positive. That is extreme
> over-parameterisation. It works here because augmentation, weighted sampling,
> dropout, and early-stopping-on-validation-F1 do the regularising, but the
> result should be treated as *this recording's* best model, not a demonstration
> that the architecture is right-sized for the problem.

---

### 14.13 Model 11 — Mixture of Experts

**What it is.** Several small "expert" networks plus a **gating network** that
decides, per input, which experts to consult.

```
input (batch, 381 features)   [StandardScaler applied per fold]

4 × Expert:
    Linear(381 → 128) → LayerNorm → GELU → Dropout(0.3)
    Linear(128 → 64)  → LayerNorm → GELU → Dropout(0.3)
    Linear(64  → 1)

SparseGate (top-k = 2):
    logits = Linear(381 → 4, no bias)
    + training-time noise: randn × softplus(Linear(381 → 4)) × noise_std
    keep top-2 logits, set the rest to −inf, softmax
        → each sample is routed to only its 2 most relevant experts

output = Σ (gate weight × expert output)
loss   = FocalLoss + 0.01 × load_balance_loss
```

**Parameters: 233,452**

**Why chosen.** The 381 features are heterogeneous — spectral, temporal,
complexity, coupling, cardiac. A single network must find one representation that
serves all of them. MoE lets **different experts specialise** on different feature
regimes, with the gate learning which specialist to trust for each window.

**Why top-2 sparse gating** rather than using all four: sparsity forces
specialisation. If every expert saw every sample they would converge to
near-identical functions.

**Why the load-balancing loss.** Without it, gating **collapse** occurs — the gate
sends everything to one expert, which then does all the work while the others
atrophy. The auxiliary term penalises deviation from uniform average expert usage:

```
load_balance_loss = MSE(mean softmax gate probability per expert, 1/4)
```

weighted at 0.01 so it nudges rather than dominates.

**Why gating noise during training.** Adding noise to the gate logits encourages
exploration, so the gate doesn't lock in a routing decision prematurely.

**Result:** F1 0.7596, ROC-AUC 0.9467, **recall 0.858 — the highest recall of any
model with usable precision (0.708).** Clinically this is arguably the most useful
operating point: it misses the fewest spasms.

---

### 14.14 Model 12 — EEGNet

**What it is.** A compact convolutional architecture designed specifically for EEG
(Lawhern et al., 2018), built around the idea that EEG classification decomposes
into *temporal filtering* then *spatial filtering*.

```
input (batch, 1, 11 channels, 200 timesteps)

Block 1 — temporal:
    Conv2d(1 → F1=8, kernel=(1, 64))     # 8 learned bandpass-like filters, 64 samples = 320 ms
    BatchNorm2d(8)

Block 2 — depthwise spatial:
    Conv2d(8 → 16, kernel=(11, 1), groups=8)   # D=2 spatial filters per temporal filter
    BatchNorm2d(16) → ELU → AvgPool(1, 4) → Dropout(0.5)

Block 3 — separable:
    Conv2d(16 → F2=16, kernel=(1, 16))         # depthwise temporal
    Conv2d(16 → 16, kernel=1)                  # pointwise mixing
    BatchNorm2d(16) → ELU → AvgPool(1, 8) → Dropout(0.5)

Classifier:
    Flatten → Linear(→ 1) → sigmoid
```

**Parameters: 5,217** — by far the smallest model, ~300× smaller than the 1D CNN.

**Why chosen.** It is the **reference architecture** for EEG deep learning,
included as a published benchmark. Its design directly encodes EEG domain
knowledge:

- **Temporal convolution first** learns frequency-selective filters — the network's
  own learned equivalent of a bandpass filter bank.
- **Depthwise spatial convolution** (kernel spanning *all channels*, `groups=F1`)
  learns spatial patterns — effectively a learned montage or source projection —
  separately for each temporal filter.
- **Separable convolution** factorises an expensive full convolution into a cheap
  depthwise + pointwise pair, drastically cutting parameters.

**Why so few parameters.** Deliberate. EEGNet was designed for small datasets where
large models overfit.

**Result:** F1 0.5454, ROC-AUC 0.9504 — **lowest F1**, with precision 0.449 and
recall 0.826. It finds most spasms but raises many false alarms.

> **Why the smallest model does worst, and the largest does best.** This inverts
> the usual small-data intuition. The likely explanation: EEGNet's parameter
> economy comes from strong architectural constraints (a fixed temporal→spatial
> factorisation), and those constraints suit multi-subject BCI data — its design
> target — better than a single-subject spasm recording with two dead electrodes
> and no vertex coverage. The 1D CNN's multi-scale, unconstrained filters are
> freer to fit *this* recording's idiosyncrasies. That freedom is also why its
> result should be read as recording-specific rather than architecture-general.

---

### 14.15 Architecture comparison at a glance

| # | Model | Family | Input | Params / Trees | F1 | ROC-AUC |
|---|---|---|---|---|---|---|
| 01 | Random Forest | bagged trees | 381 feat | 500 trees | 0.7139 | 0.9853 |
| 02 | XGBoost | boosted trees | 381 feat | 500 trees | 0.7003 | 0.9868 |
| 03 | LightGBM | boosted trees | 381 feat | 500 trees | 0.6850 | 0.9841 |
| 04 | SVM RBF | kernel | 381 feat | — | 0.6050 | 0.9734 |
| 05 | Extra Trees | randomised trees | 381 feat | 500 trees | 0.7343 | 0.9828 |
| 06 | Deep MLP | feed-forward NN | 381 feat | ~350 K | 0.6626 | 0.9688 |
| 07 | Stacking | meta-ensemble | 381 feat | 3 bases + LR | 0.7092 | 0.9865 |
| 08 | Voting | ensemble | 381 feat | 4 bases | 0.7195 | **0.9881** |
| 09 | BiLSTM | recurrent | raw 11×200 | 556,546 | 0.6148 | 0.8922 |
| 10 | **1D CNN** | convolutional | raw 11×200 | 1,629,409 | **0.7848** | 0.9435 |
| 11 | MoE | sparse NN | 381 feat | 233,452 | 0.7596 | 0.9467 |
| 12 | EEGNet | convolutional | raw 11×200 | 5,217 | 0.5454 | 0.9504 |

### 14.16 What the model comparison actually tells us

1. **Feature engineering wins on ranking; raw signal wins on decision.** The
   classical models dominate ROC-AUC (0.97–0.99) while the raw-signal 1D CNN and
   MoE lead on F1. Interpretation: hand-crafted features produce excellent
   *ordering* of windows by risk, but the CNN places a better *threshold*.

2. **Temporal order helps less than expected.** BiLSTM — the model built
   specifically to exploit sequence order — scores worst on ROC-AUC. With 74
   positive sequences there is not enough data to learn temporal dynamics.

3. **The precision/recall split is the real choice.** SVM and Extra Trees reach
   **precision 1.000** but recall 0.47–0.60. MoE reaches **recall 0.858** at
   precision 0.708. Clinically these are very different tools, and F1 alone hides
   the distinction.

4. **Ensembling helps modestly, not dramatically.** Voting (0.7195) and Stacking
   (0.7092) sit mid-table, below plain Extra Trees (0.7343) on F1 — though Voting
   does take the best ROC-AUC. The base learners' errors are evidently correlated,
   limiting what combination can recover.

5. **Differences under ~0.05 F1 are not meaningful** given fold-to-fold standard
   deviations of ±0.12–0.21. The honest reading is a *tier* structure: 1D CNN and
   MoE at the top, most classical models clustered around 0.68–0.73, and
   BiLSTM/SVM/EEGNet trailing.

---

# PART VII — WHAT THIS DOES AND DOESN'T PROVE

## 15. Limitations — read before citing any number

### 15.1 Single patient (the big one)

Every number in this document describes **one 13.9-minute recording of one
3-month-old infant**, containing **23 real spasm events**.

The cross-validation is now methodologically sound, so these are honest estimates
of *consistency within this recording*. They are **not** evidence the model works
on:
- a different infant
- a different EEG cap or electrode placement
- a different recording session, even for the same child

**Nothing in the code can fix this.** It requires more patients, validated with
**leave-one-patient-out** cross-validation — which is what the field itself uses.

### 15.2 Statistical fragility

74 positive windows from 23 events is very thin. The **±0.12–0.21 F1 spread across
folds** shows fold composition still swings the result substantially. Treat
differences under ~0.05 F1 between models as not meaningful.

### 15.3 No EMG

Spasms are muscle events; the movement contaminates EEG in the same frequency
ranges analysed. **Nothing in this pipeline can distinguish genuine ictal
electrodecrement from the baby's muscles moving.** EMG would resolve this — it was
enabled in the montage but never recorded.

### 15.4 Reduced montage

Only 9 usable scalp electrodes (after removing 2 dead), no central/vertex coverage
(C4 and CZ are the dead ones). Spatial analysis is limited.

### 15.5 Provisional electrode names

The electrode *set* is confirmed; the mapping of specific curves to specific names
is inferred from ordering. Region-specific claims should be treated cautiously.

### 15.6 Unverified electrode positions

The locator holds adult defaults (55 cm head circumference for an infant whose
head is ~40 cm). No source-localisation claims are supportable.

### 15.7 Threshold not optimised

All metrics use the default 0.5 probability threshold. For clinical use the
operating point should be tuned for sensitivity — a missed spasm costs more than
a false alarm.

### 15.8 Retracted claims

| Original claim | Status |
|---|---|
| "P3 (curve 37) is a disconnected/EMG-contaminated electrode" | ❌ **Retracted** — it's the ECG lead |
| "One-sided recording, left-hemisphere heavy" | ❌ **Retracted** — artifact of wrong names; montage is symmetric |
| "Delta = 91–93%, hallmark hypsarrhythmia" | ⚠️ **Requires requalification** — 61% of it was sub-1 Hz drift |
| "Fold 3 is universally hard" | ❌ **Obsolete** — fold composition changed entirely |

---

## 16. Recommended next steps, in priority order

1. **Get more patients.** Nothing else meaningfully advances this. Target 2–3+ recordings, validate leave-one-patient-out. Everything else is refinement of a single-subject result.

2. **Chase a re-export with EMG.** EMG is the highest-value missing signal — it captures the motor event independently of the EEG artifact it creates. Check whether the hospital's Neurosoft database holds EMG that the export dropped.

3. **Confirm the electrode mapping.** One lookup in the software's channel-assignment table would upgrade the names from provisional to definitive, and likely confirm which two electrodes had bad impedance.

4. **Re-derive the hypsarrhythmia measure** on the corrected 1–4 Hz band, so the clinical characterisation rests on a valid number.

5. **Tune the decision threshold** for clinical sensitivity rather than leaving it at 0.5, and report a precision-recall curve.

6. **Consider the video.** 1.38 GB of synchronised dual-camera footage is unused. With EMG unavailable, video is the only remaining route to the motor component — and multimodal EEG-video is an active research direction.

7. **If pursuing ECG**, reframe to cluster-level or onset prediction on a 30–60 s scale. Window-level detection is settled: it doesn't work.

---

## 17. Summary in one page

**What was built:** A complete pipeline that reads a raw clinical EEG archive,
filters and re-references the signal, extracts 381 features per 1-second window,
and trains 12 classifiers to detect infantile spasms — with honest, leakage-free
cross-validation.

**Best result:** 1D CNN, **F1 0.7848**, ROC-AUC 0.9435. For a tunable risk score,
Voting Ensemble at **ROC-AUC 0.9881**.

**What was wrong and got fixed:** 12 distinct defects, including a cross-validation
scheme that left entire folds with no positive examples, reported numbers that were
hardcoded copies of an earlier run, per-window normalisation that erased the most
diagnostic feature, a completely incorrect channel map, a discarded ECG lead, two
dead electrodes contaminating every other channel, and a delta-band measurement
dominated by drift.

**The most important methodological lesson:** every one of those defects was
invisible from inside the pipeline. Metrics looked reasonable, code ran without
error, figures rendered cleanly. They surfaced only when the pipeline's assumptions
were checked against the **source recording and the clinical software**. Verify the
channel map against recording metadata before trusting a single downstream number.

**The most important scientific caution:** the ECG features were statistically
significant (p < 1e-6) and practically useless (AUC 0.57). Significance tests
measure group means; classifiers need per-window separability. **Always run the
ablation.**

**The most important limitation:** this is one recording of one baby. The methods
are now sound; the evidence base is not yet. More patients is the only path to a
clinically meaningful claim.
