# Pipeline Breakdown — How the EEG Was Actually Processed

This document walks through the full EEG spasm-detection pipeline as it exists in
`src/` today: what happens to the raw signal at every stage, what the earlier
version got wrong, and exactly what was changed and why. It's meant to be read
alongside `results.md` (the numbers) and the original `analysis.md` (the raw
data description).

---

## 1. Data

- **Source**: one Neurosoft `.nspack` recording (`data/eeg/raw/eeg.nspack`) plus a
  clinician-annotated spasm timing spreadsheet (`spasms time stamp.xlsx`).
- **One recording, one infant**: 13.9 minutes (836.98 s) at 200 Hz, 23 annotated
  spasms clustered in the first ~5.4 minutes, then ~8.5 minutes with no spasms.
- **11 usable EEG channels + 1 ECG lead.** This was corrected late in the project;
  see §2A. The recording uses `FP1 FP2 FZ A1 T3 C3 CZ C4 T4 A2 PZ O1 O2` + ECG.
  Two electrodes (C4, CZ) are dead and excluded; curve 37 is the **ECG lead**, not
  a bad `P3` electrode. Full evidence in
  [`signal_inventory.md`](signal_inventory.md).

This single-recording, single-patient nature is the most important fact about
the whole pipeline — see §6.

---

## 2A. Channel identity — the largest correction

The channel map in `preprocessing.py` was hand-written and **wrong**. It claimed
the recording used `AF7, AF3, F7, F3, FT7, FC3, T3, C3, CP3, CP4, TP8, P3, P4, T6`.
Checking against the recording's own Neurosoft *Montage manager* showed the real
montage (`Pediatric EMG`, 20 derivations) uses:

```
FP1  FP2  FZ  A1  T3  C3  CZ  C4  T4  A2  PZ  O1  O2      (13 EEG)
ECG                                                        (1 cardiac lead)
EMG[E1]                                                    (enabled, never recorded)
```

Three separate defects followed from the bad map:

**1. The ECG lead was thrown away.** Curve 37 was labelled `P3` and excluded as an
"artifact channel (std ~1212 µV)". It is the cardiac lead: median HR 140 bpm
against the software's 128–147 bpm display, amplitude at cardiac scale, and
correlation ≤ 0.07 with every EEG curve. It is now a first-class modality (§5A).

**2. Two dead electrodes were treated as valid EEG.** C4 (curve 21) and CZ
(curve 34) are flat — median 1-second std of **0.000 µV** — for ~99 % of the
recording, carrying only sporadic artifact spikes. This is invisible in the
clinical display because bipolar derivations subtract: with C4 dead, `FP2-C4`
still shows FP2 and looks entirely normal.

**3. CAR turned those dead channels into convincing fake signal.** Because the
common average is subtracted from every channel, a dead channel emerges as the
*inverted average of every other channel*:

```
curve 21:  std BEFORE CAR = 63.0 µV → AFTER CAR = 73.1 µV
           correlation with −(mean of other channels) = +0.53
```

So each dead electrode produced 29 real-looking features per window of pure
crosstalk — 58 junk features in total — and inflated the cross-channel
correlation block. Their artifact spikes (up to 4002 µV) were simultaneously
divided across the montage and subtracted from every channel, injecting roughly
**308 µV of artifact** into all channels at the worst sample.

**What this did and did not invalidate.** No leakage was introduced, so the
earlier cross-validation numbers remain honest estimates *of that pipeline*. What
it invalidated was every anatomical claim — feature importances by region, the
"left-hemisphere-heavy montage" note, per-channel figure labels. Those were built
on electrode names that were never in the recording.

**Confidence.** The electrode *set* and *counts* are certain (Montage manager);
ECG and the two dead curves are confirmed from the signal itself. The per-curve
assignment of individual EEG names is inferred from curve ordering and remains
provisional.

---

## 2. Signal preprocessing (`preprocess_eeg`)

Applied per channel, in this order:

1. **Notch filter at 50 Hz** (`iirnotch`, Q=30) — removes Indian mains powerline
   interference (strong in this recording before filtering).
2. **Bandpass filter 1–48 Hz** (Butterworth order 4, `filtfilt`) — was 0.5–40 Hz.
3. **Linear detrend** — removes residual DC offset/drift (O2 had a −60 µV offset).
4. **Common Average Reference (CAR)** — subtracts the instantaneous mean across
   the **9 scalp electrodes** from each channel, per timestep.

**Upper cutoff, 40 → 48 Hz.** The old pipeline computed a 30–40 Hz "gamma" band
feature from a signal that was itself low-pass filtered at 40 Hz — the top of the
gamma band sat exactly at the filter's own −3dB corner, and `filtfilt` applies the
filter twice, doubling the roll-off. That feature was partly measuring the filter's
shape rather than the signal. Gamma was also narrowed to 30–45 Hz so it sits with
margin inside the passband and stays clear of the 50 Hz notch.

**Lower cutoff, 0.5 → 1 Hz.** Measured on this recording, sub-1 Hz drift dominated
the old delta band:

| Sub-band | Share of 0.5–4 Hz power |
|---|---|
| 0.5–1 Hz (drift) | **61 %** |
| 1–4 Hz (true delta) | 39 % |

The clinical display high-passes at 1 Hz, so the clinician never sees that
component at all. The delta band is now defined as 1–4 Hz. **Consequence:** the
"delta = 91–93 % → hypsarrhythmia" claim in `analysis.md` was substantially
measuring drift and must be re-derived on the corrected band before being cited.

**CAR now averages scalp electrodes only.** Two fixes: the ear references A1/A2
are no longer folded into the average (averaging references into a CAR is
incorrect), and the two dead electrodes are gone entirely, so their artifact
spikes are no longer smeared across the montage (§2A). A1/A2 still have the CAR
subtracted, so all channels share one reference.

---

## 3. Windowing and labeling (`build_feature_matrix` / `build_raw_windows`)

- **Window length**: 1.0 s (200 samples), **step**: 0.5 s (50% overlap).
- A window is labeled **spasm (1)** if *any* sample inside it falls within an
  annotated spasm interval; otherwise **non-spasm (0)**.
- This produces **1672 windows total: 74 spasm (4.4%) / 1598 non-spasm (95.6%)**
  — matches the ~1:22 imbalance ratio noted in `analysis.md`.
- **Groups for cross-validation**: each window is tagged with a 60-second block
  index (`groups = floor(window_start_time / 60)`), giving **14 groups** across
  the recording. This exists so that overlapping windows (from the 50% step)
  never land in both the train and test side of a split — grouping by block
  guarantees no near-duplicate window leaks across the CV boundary.

The 1.0 s window length was kept as-is: it isn't a generic "seizure detection"
window, but it matches this patient's actual spasm durations (1.0–1.5 s per the
annotation sheet) better than the ~2–3 s windows more commonly used for
longer-duration seizure discharges in the literature.

---

## 4. Feature extraction (classical ML track) — 381 features

29 features per channel × 11 channels (319), plus 55 cross-channel correlation
pairs, plus the 7-feature cardiac block from §5A:

| Group | Features | Count |
|---|---|---|
| Time-domain | mean, std, min, max, peak-to-peak, RMS, line length, Hjorth activity/mobility/complexity, skewness, kurtosis | 12 |
| Spectral (Welch PSD) | relative band power: delta (1–4), theta (4–8), alpha (8–13), beta (13–30), gamma (30–45), peak frequency | 6 |
| Spectral entropy | Shannon entropy of the normalized 1–48 Hz PSD | 1 |
| Wavelet | DWT (db4, level 4) energy ratios: cA4, cD4, cD3, cD2, cD1 | 5 |
| Complexity | Higuchi fractal dimension, sample entropy | 2 |
| Permutation entropy | Bandt & Pompe (m=3), normalized | 1 |
| Phase-amplitude coupling | theta→gamma and alpha→gamma mean vector length | 2 |
| Cross-channel | Pearson correlation, upper triangle of the 11×11 matrix | 55 |
| Cardiac (ECG) | HR, HR trend, SDNN, RMSSD, R amplitude — see §5A | 7 |

**What changed and why**: sample entropy was computed on only the first 50 of
200 samples per window (a speed shortcut). SampEn is already a noisy estimator;
50 samples (0.25 s) is well below the ~100+ samples generally needed for a
stable estimate, so that feature was closer to noise than signal. It now uses
the first 100 samples — a deliberate compromise between statistical stability
and the O(N²) cost of the vectorised implementation, not a full fix, but a
meaningfully better one.

---

## 5. Raw-window track (deep learning) — the amplitude problem

For the raw-EEG models (BiLSTM, 1D CNN, EEGNet), each window used to be
**z-scored per window, per channel** immediately after extraction — i.e. every
1-second window was independently rescaled to zero mean/unit variance before
any model ever saw it.

**Why that was wrong**: absolute amplitude is one of the primary diagnostic
markers of both hypsarrhythmia (high-amplitude chaotic slow waves) and the
ictal electrodecrement pattern (a large slow wave followed by voltage
suppression) — this is stated directly in `analysis.md` and confirmed in the
literature review. Z-scoring every window individually erases exactly that
signal: a genuinely high-amplitude spasm window and a genuinely low-amplitude
quiet window both get rescaled to the same unit variance, so the one feature
most likely to distinguish them is gone before the model ever trains.

**Fix**: `build_raw_windows()` now returns windows in real µV (post
notch/bandpass/detrend/CAR, no per-window rescaling). Two new helpers,
`fit_raw_scaler()` / `apply_raw_scaler()`, compute a single per-channel
mean/std and apply it to every window — preserving each window's amplitude
*relative to the others*. Critically, that mean/std is fit **only on the
training fold** inside cross-validation (and on the full dataset only for the
one final deployed model, where there's no held-out fold left to leak into).
This is also why the classical feature-based models had noticeably higher
ROC-AUC (0.94–0.97) than the raw-input deep models (0.84–0.91) in the previous
run: the feature pipeline computed std/p2p/rms/band-power from unmodified µV
signal the whole time, while the raw pipeline was quietly deleting that
information for the neural nets.

---

## 5A. ECG pipeline (`src/ecg_processing.py`) — new modality

The recovered ECG lead is processed by a **separate module**, because it needs a
different filter band, different artifact rejection, and a longer time scale than
the 1-second EEG window. It caches independently under `data/ecg/cache/`.

```
load curve 37 → 50 Hz notch + 5-35 Hz QRS band → squared-energy envelope
   → R-peak detection with refractory period → reject implausible RR intervals
   → per-sample instantaneous HR series → 7 window features
```

R-peak detection yields **1055 beats, median HR 135 bpm**, with 90 % of RR
intervals physiologically valid (bounds 70–220 bpm for a 3-month-old). Per-minute
HR tracks the clinical display closely (minute 0: 129 bpm, minute 1: 135 bpm vs
the software's 128–147 over the same span).

### The seven cardiac features

`ecg_hr_inst`, `ecg_hr_mean10s`, `ecg_hr_slope10s`, `ecg_hr_delta10s`,
`ecg_sdnn30s`, `ecg_rmssd30s`, `ecg_r_amp`

**Rationale:** ictal tachycardia is well documented around seizures, and autonomic
change often *precedes* electrographic onset — so cardiac features are a
genuinely independent second channel of evidence. In this recording HR visibly
climbs 128 → 147 across the annotated spasm cluster.

### Leakage guard — and why it was necessary

HRV is meaningless inside a 1-second window (~2.3 beats at 140 bpm), so these
features read from a longer context: ±5 s for rate trend, ±15 s for SDNN/RMSSD.
But cross-validation holds out whole **60-second blocks**, so an unclipped ±15 s
context at a block edge pulls cardiac data from a neighbouring block that may sit
in the opposite fold — precisely the cross-fold leakage fixed on the EEG side.

All ECG context is therefore clipped to the 60-second block containing the window.
The guard measurably mattered:

| Feature | p (spasm vs non-spasm) unclipped | p clipped |
|---|---|---|
| `ecg_hr_slope10s` | 6.7e-03 | **5.7e-02** — loses significance |
| `ecg_sdnn30s` | 2.0e-08 | 3.9e-06 |
| `ecg_rmssd30s` | 3.8e-09 | 3.7e-07 |

Part of the apparent HR-slope effect **was** leakage. Had the guard not been
added, that feature would have looked like a real physiological finding.

### Ablation — the honest result: cardiac features do not help

The p-values above look compelling. An ablation under the same CV shows they are
misleading:

| Model | Feature set | F1 | ROC-AUC |
|---|---|---|---|
| Random Forest | EEG + ECG (381) | 0.7139 ± 0.1464 | 0.9853 |
| Random Forest | EEG only (374) | 0.7087 ± 0.1523 | 0.9856 |
| Random Forest | **ECG only (7)** | **0.0220** | **0.5689** |
| Extra Trees | EEG + ECG (381) | 0.7343 ± 0.1458 | 0.9828 |
| Extra Trees | EEG only (374) | 0.7302 ± 0.1563 | 0.9842 |
| Extra Trees | **ECG only (7)** | **0.0105** | **0.5824** |

Adding ECG moves F1 by **+0.005 / +0.004** — an order of magnitude below the
±0.15 fold-to-fold spread, i.e. noise. ROC-AUC is flat or marginally worse. Alone,
the cardiac features reach **AUC 0.57–0.58**, barely above chance. RF importance
agrees: 0.8 % of total importance for 1.8 % of the features, best cardiac feature
ranked 90th of 381.

**Why the p-values misled.** With 1672 windows, a tiny effect clears p < 1e-6
easily. Significance describes group means; a classifier needs per-window
separability, and there isn't enough of it. Running the ablation instead of
trusting the p-values is the only reason this was caught.

**Attribution of the improvement.** The gains in this run come from the *EEG*
corrections — dropping the two dead electrodes, fixing the CAR, and the 1 Hz
high-pass — **not** from the cardiac block. The ECG work still earns its place:
it corrected a factual error about the recording and yields a validated
heart-rate track. It should not be claimed as a detection improvement.

Plausible reason: ictal tachycardia unfolds over seconds to tens of seconds,
which sits awkwardly against a 1-second detection window, even where the
physiological effect is genuine.

---

## 6. Cross-validation — the fold-composition bug

This is the most consequential fix. The groups described in §3 (60-second
blocks) were being split with plain `GroupKFold`, which assigns groups to folds
**without looking at the labels**. A direct count of the cached labels showed:

```
group  0- 5  (≈5.4 min, spasm cluster):  74 spasm windows total
group  6-13  (≈8.5 min, quiet tail):      0 spasm windows   ← 8 of 14 groups
```

With only 6 of 14 groups containing *any* positive example, a 5-fold split that
ignores labels routinely produced folds with **zero spasm windows in the test
set** — for those folds, F1/recall for the positive class is either undefined
or trivially 0. That is exactly why the previous run's F1 scores had standard
deviations (±0.27 to ±0.35) almost as large as the means (0.40–0.63): most of
that "instability" was a guaranteed artifact of the fold construction, not the
models being unstable.

**Fix**: `make_cv()` now returns `StratifiedGroupKFold` (shuffled,
`random_state=42`) instead of `GroupKFold`. It still respects group boundaries
(no overlapping-window leakage), but actively spreads the 6 positive-bearing
groups across the 5 folds instead of leaving some folds with none. Verified
directly on the regenerated data — every fold now gets at least 4 positive
test windows (previously several folds got 0):

```
fold 1  n_test=360  n_pos=16
fold 2  n_test=360  n_pos=23
fold 3  n_test=240  n_pos=4
fold 4  n_test=360  n_pos=16
fold 5  n_test=352  n_pos=15
```

`eval_cv()` (used by all 8 classical models) and each deep-learning script's
`run_cv()` were also rewritten to share one `summarize_folds()` helper, so
every model now reports the *same* thing: per-fold accuracy/precision/recall/
F1/ROC-AUC **and** how many positive test examples that fold actually had.
That last number is printed and saved for every fold of every model —
specifically so this kind of problem is visible in the output instead of
hidden inside a mean±std.

### Measured effect of the fix

After regenerating the caches and rerunning all 12 models with `StratifiedGroupKFold`,
every fold for every model has at least one positive test window (5/5) — verified
directly from `outputs/cv_results/cv_summary.json`, not just expected in theory:

| Model | F1 before | F1 after | ROC-AUC before | ROC-AUC after |
|---|---|---|---|---|
| 01 Random Forest | 0.4997 ± 0.2752 | 0.6413 ± 0.1312 | 0.9725 ± 0.0249 | 0.9669 ± 0.0345 |
| 06 Deep MLP | 0.6245 ± 0.1443 | 0.7103 ± 0.1929 | 0.8933 ± 0.0596 | 0.9421 ± 0.0565 |
| 09 BiLSTM | 0.4901 ± 0.2523 | 0.6933 ± 0.0646 | 0.8434 ± 0.0521 | 0.9085 ± 0.0596 |
| 11 MoE (best F1 both times) | 0.6303 ± 0.2594 | 0.7348 ± 0.1683 | 0.9346 ± 0.0427 | 0.9590 ± 0.0223 |

F1 improved for all 12 models, not just the ones shown above (full table in
`results.md`). Two effects are mixed together here and worth separating:
the CV fix (§6) means the number itself is now measuring something real instead
of being dragged down by structurally-empty folds; the raw-window amplitude fix
(§5) is the more likely explanation for *why BiLSTM's F1 std dropped from ±0.25
to ±0.06* specifically — a model that can now see genuine amplitude differences
between windows should be less erratic fold-to-fold than one working from
amplitude-erased input. Note ROC-AUC did **not** move by nearly as much for the
classical models (01, in particular, went essentially unchanged) — expected,
since those models were already computing amplitude-sensitive features from
unmodified signal and had nothing to gain from the raw-scaling fix.

### The reporting bug this exposed

`evaluate.py` previously didn't run any cross-validation itself — a
`_cv_metrics()` function existed but was **never called**; the CV numbers in
the old `evaluation_results.md` were a hardcoded dictionary copy-pasted from a
prior run. The summary table then merged those stale CV numbers with
**freshly computed in-sample metrics** (the final model scored on the same
data it was trained on) into the same row, under headers that made both look
like held-out results. `evaluate.py` has been rewritten to have no numbers of
its own: `run_all_models.py` is now the single source of truth for CV results
(written live to `outputs/cv_results/cv_summary.json` after every run), and
`evaluate.py` only adds the in-sample numbers, in a separate, clearly labeled
table.

---

## 7. Models and imbalance handling (unchanged in this pass)

12 models across two input tracks — verified to already be leakage-safe:

| # | Model | Input | Imbalance handling |
|---|---|---|---|
| 01 | Random Forest | 381 features | SMOTE + `class_weight='balanced_subsample'`, inside an `imblearn.Pipeline` refit per fold |
| 02 | XGBoost | 381 features | `scale_pos_weight` |
| 03 | LightGBM | 381 features | `is_unbalance=True` |
| 04 | SVM (RBF) | 381 features | `class_weight='balanced'` |
| 05 | Extra Trees | 381 features | `class_weight='balanced_subsample'` |
| 06 | Deep MLP (sklearn) | 381 features | `class_weight='balanced'` |
| 07 | Stacking (RF+XGB+ExtraTrees → LR) | 381 features | inherited from base learners |
| 08 | Voting (RF+XGB+LGBM+SVM) | 381 features | inherited from base learners |
| 09 | BiLSTM + attention | raw 11×200 | Focal loss, `WeightedRandomSampler`, ×4 augmentation |
| 10 | Multi-scale 1D CNN | raw 11×200 | Focal loss, `WeightedRandomSampler`, ×4 augmentation |
| 11 | Mixture of Experts | 381 features | Focal loss, `WeightedRandomSampler`, ×3 feature-space noise augmentation |
| 12 | EEGNet | raw 11×200 | Focal loss, `WeightedRandomSampler`, ×5 augmentation |

The SMOTE/StandardScaler placement inside `imblearn.Pipeline` (models 01–08)
was checked and is correctly fold-scoped — `cross_val_score`-style fitting only
ever sees the training fold, so there was no leakage there. That part didn't
need fixing.

---

## 8. What was *not* changed, and why (still open)

Two limitations from the earlier review are **not** fixable by editing the
pipeline, because they're properties of the dataset, not the code:

1. **Single patient, single 13.9-minute recording.** Every number anywhere in
   this project — before or after this fix — describes how consistently a
   model can separate spasm from non-spasm windows *within this one infant's
   recording*. None of it is evidence the model would work on a different
   baby, a different EEG cap, or a different day. Fixing the CV fold
   construction (§6) makes the *within-recording* estimate honest; it does
   not, and cannot, turn this into a patient-independent validation. That
   needs more patients — the recommended path is leave-one-patient-out CV once
   there are 2–3+ recordings, which is also what the literature review found
   the field itself moving toward.
2. **No EMG / muscle-artifact channel.** Infantile spasms are myoclonic events;
   the movement itself contaminates EEG in the same frequency ranges the
   feature set analyzes. Nothing in this pipeline can currently tell "the
   ictal electrodecrement pattern" apart from "the baby's muscles moving."
   EMG `[E1]` *is* enabled in the recording's montage — it is visible in the
   Neurosoft software — but **no samples were captured**: its curve is all
   `0x00` bytes and the row is flat in the clinical display. This is settled,
   not worth re-investigating. `data/emg/` is reserved for a future recording.
3. **Two dead electrodes (C4, CZ) cannot be recovered.** They are excluded, so
   the montage is effectively 9 scalp electrodes + 2 ear references. Any
   analysis wanting central/vertex coverage is out of luck for this recording.
4. **Individual EEG electrode names remain provisional.** The set and counts are
   confirmed; the per-curve assignment is inferred from curve ordering (§2A).
5. **Electrode positions were never measured** — the locator holds adult-sized
   defaults (55 cm head circumference for a 3-month-old). Precise spatial or
   source-localisation claims are not supportable.
6. **Synchronized video is unused.** The archive holds 1.38 GB of dual-camera
   MP4 plus a sync table. Since EMG is unavailable, video is the only remaining
   route to the motor component of each spasm, and multimodal EEG–video is an
   active direction in the literature. Not attempted here.

---

## 9. File-by-file summary of changes

| File | Change |
|---|---|
| **`ecg_processing.py`** | **New module.** ECG load → QRS-band filter → R-peak detection → HR series → 7 cardiac features, with context clipped to the CV block to prevent cross-fold leakage. Caches to `data/ecg/cache/`. |
| `preprocessing.py` | **Channel map corrected** (real electrodes; C4/CZ excluded as dead; curve 37 registered as ECG not "P3"); CAR now averages **scalp electrodes only**, excluding A1/A2; bandpass **1**–48 Hz (was 0.5–40); delta band 1–4 Hz; gamma 30–45 Hz; sample entropy window 50→100; `build_raw_windows()` no longer per-window z-scores (returns µV); added `fit_raw_scaler`/`apply_raw_scaler`; `make_cv()` now `StratifiedGroupKFold`; `eval_cv()` rewritten around `summarize_folds()`; ECG block concatenated into the feature matrix with a shape assertion |
| `model_09_bilstm.py`, `model_10_cnn1d.py`, `model_12_eegnet.py` | `run_cv()` now uses shared `make_cv`/`summarize_folds`; fold-safe raw scaling (fit on train fold only); final-model blocks fit a global scaler and save it into the checkpoint (`raw_mu`/`raw_std`) |
| `model_11_moe.py` | Switched to shared `make_cv`/`summarize_folds` (its own StandardScaler fold-scoping was already correct) |
| `run_all_models.py` | Applies the new raw scaler consistently for final BiLSTM/CNN/EEGNet fits; saves the scaler into each checkpoint; writes real CV results to `outputs/cv_results/cv_summary.json` |
| `save_models.py` | Same raw-scaler fix mirrored for the standalone "save finals only" path |
| `evaluate.py` | Removed the hardcoded/dead CV code; loads real CV results from the JSON `run_all_models.py` writes; applies each checkpoint's saved scaler before scoring raw-EEG models; CV and in-sample metrics are now in separate tables, never merged in one row; writes `docs/reports/results.md` |
| `visualise.py` | Applies each raw model's saved scaler before inference; the raw-EEG sample/band-power figures now plot true µV amplitude instead of per-window-normalized values |
