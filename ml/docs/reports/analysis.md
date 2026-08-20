# EEG Dataset Analysis — Infantile Spasms (West Syndrome)

> ⚠️ **Correction notice.** The channel table and several signal-quality claims in
> the original version of this document were wrong. They were derived from a
> hand-written channel map, not from the recording's metadata. The recording does
> **not** use AF7/AF3/F7/F3/FT7/FC3/CP3/CP4/TP8/P3/P4/T6; it uses
> `FP1 FP2 FZ A1 T3 C3 CZ C4 T4 A2 PZ O1 O2` plus a dedicated **ECG** lead.
> Sections below are corrected inline and marked. See
> [`signal_inventory.md`](signal_inventory.md) for the authoritative channel
> reference and the evidence behind each correction.

---

## What Is This Dataset?

This dataset contains a **clinical EEG (Electroencephalogram) recording** of a baby with a serious brain condition, along with a manual log of when seizure-like events (called "infantile spasms") occurred.

### Files

| File | Description |
|------|-------------|
| `eeg.nspack` | EEG recording in Neurosoft format (a ZIP archive containing EEG signals, video, and patient metadata) |
| `spasms time stamp.xlsx` | Manual annotation spreadsheet — a clinician marked the exact start and end times of each spasm event |

---

## Patient Information

| Field | Value |
|-------|-------|
| **Patient** | Patient 01 |
| **Age** | 3 months |
| **Sex** | Male |
| **Diagnosis** | **West Syndrome** (also known as Infantile Spasm Syndrome) |
| **CR Number** | [redacted] |
| **Location** | [redacted], Punjab, India |
| **Recording Date** | 2022-01-13 |
| **Hospital** | APC 5C, ward [redacted] |

### What Is West Syndrome?
West Syndrome is a rare and severe form of epilepsy that affects infants (usually under 1 year old). It has three key features:
1. **Infantile Spasms** — sudden, brief jerking movements (flexion/extension of the body)
2. **Hypsarrhythmia** — a chaotic, high-amplitude EEG pattern between spasms (described below)
3. **Developmental regression** — the baby may stop achieving milestones

This is a medical emergency requiring urgent treatment. Without treatment, 5% of infants may die and most survivors have intellectual disabilities.

---

## EEG Recording Details

### What Is an EEG?
An EEG measures electrical activity in the brain by placing small sensors (electrodes) on the scalp. Different brain regions are measured simultaneously. The measurements are in **microvolts (µV)** — one-millionth of a volt — because brain signals are extremely tiny.

### Recording Metadata

| Parameter | Value |
|-----------|-------|
| **Format** | Neurosoft EEG, WPF (Encephalan system) |
| **Total Duration** | 836.98 seconds (~**13.9 minutes**) |
| **Sampling Rate** | **200 Hz** (200 measurements per second per channel) |
| **Total Samples per Channel** | 167,396 |
| **Recording System** | Neurosoft (REVIEW_5A workstation) |
| **Includes Video** | Yes (2 synchronized cameras) |

### Channels Recorded ✅ CORRECTED

The file contains **13 EEG electrodes plus one ECG lead**. The montage
(`Pediatric EMG`, confirmed in the Neurosoft Montage manager) is a standard
reduced pediatric set — *not* the high-density left-hemisphere array previously
listed here:

| Curve # | Channel | Role |
|---------|---------|------|
| 16 | FP1 | scalp EEG |
| 17 | FP2 | scalp EEG |
| 20 | C3  | scalp EEG |
| 21 | **C4** | ⚠️ **DEAD** — flat 98.9 % of recording, excluded |
| 24 | T3  | scalp EEG |
| 25 | T4  | scalp EEG |
| 28 | O1  | scalp EEG |
| 29 | O2  | scalp EEG |
| 33 | FZ  | scalp EEG |
| 34 | **CZ** | ⚠️ **DEAD** — flat 98.7 % of recording, excluded |
| 35 | PZ  | scalp EEG |
| **37** | **ECG** | ⚠️ **cardiac lead — was mislabelled `P3` and discarded** |
| 38 | A1  | ear reference (excluded from common average) |
| 39 | A2  | ear reference (excluded from common average) |

**Corrections to the original claims:**

- **Curve 37 is the ECG lead, not a bad `P3` electrode.** Its std of 1212 µV is
  cardiac scale, not artifact: median HR 140 bpm matches the software's 128–147 bpm
  display, and it correlates ≤ 0.07 with every EEG channel.
- **Two electrodes (C4, CZ) are dead** — flat for ~99 % of the recording. This was
  missed originally because bipolar derivations hide it: with C4 dead, `FP2-C4`
  still displays FP2 and looks perfectly normal.
- Curves 18, 19, 22, 23, 26, 27, 30, 31, 60 contain all zeros (unconnected slots).
- **EMG `[E1]` was enabled in the montage but never recorded** — its curve is
  all-zero bytes and the row is flat in the clinical display.

> ❌ **Retracted:** the original claim of a *"one-sided recording — most active
> channels on the left hemisphere"* was an artifact of the wrong channel names.
> The real montage is symmetric (FP1/FP2, C3/C4, T3/T4, O1/O2, A1/A2) with a
> midline chain (FZ/CZ/PZ). There is no hemispheric sampling bias.

---

## Signal Characteristics

### Per-Channel Amplitude Statistics (in µV)

✅ **Relabelled.** The amplitude numbers below are unchanged — they were measured
correctly — but the channel each belongs to was wrong. Corrected names:

| Curve | Channel | Std Dev (µV) | Min (µV) | Max (µV) | Notes |
|---|---------|--------------|----------|----------|-------|
| 16 | FP1 | 81.3 | -602.6 | 1022.7 | |
| 17 | FP2 | 53.6 | -570.8 | 540.7 | |
| 20 | C3  | 109.2 | -991.5 | 1153.5 | correlates 0.94 with O1 — unresolved |
| 21 | **C4** | 63.0 | -4002.4 | 3682.1 | ⚠️ **DEAD** — flat 98.9 %; the ±4000 µV extremes are its only content |
| 24 | T3  | 70.7 | -887.9 | 362.0 | |
| 25 | T4  | 68.6 | -828.0 | 341.2 | |
| 28 | O1  | 114.9 | -1049.1 | 1154.4 | |
| 29 | O2  | 70.3 | -1017.3 | 323.2 | DC offset present |
| 33 | FZ  | 150.7 | -1257.0 | 1335.7 | |
| 34 | **CZ** | 50.8 | -2148.3 | 1986.8 | ⚠️ **DEAD** — flat 98.7 % |
| 35 | PZ  | 75.3 | -1101.2 | 693.2 | |
| **37** | **ECG** | **1212.0** | **-6268.6** | **6092.4** | ✅ **cardiac lead** — not artifact. Median HR 140 bpm |
| 38 | A1  | 69.8 | -1108.5 | 679.9 | ear reference |
| 39 | A2  | 248.8 | -1555.2 | 5725.9 | ear reference; elevated amplitude |

> The two "occasional spike artifact" / high-amplitude notes originally attached
> to `F3` and `CP4` were the *only* signal those curves contain — they are the
> dead electrodes C4 and CZ, whose sporadic spikes were being spread into every
> other channel by the common average reference (~308 µV injected at the worst
> sample) until they were excluded.

### Spectral (Frequency) Analysis — What Frequencies Dominate?

Brain waves are classified by their frequency:

| Band | Frequency | What it means |
|------|-----------|----------------|
| **Delta** | 0.5–4 Hz | Deep sleep / brain abnormality in awake infants |
| **Theta** | 4–8 Hz | Drowsiness / some normal infant activity |
| **Alpha** | 8–13 Hz | Relaxed wakefulness |
| **Beta** | 13–30 Hz | Active thinking / concentration |

**⚠️ Key Finding — REQUIRES REQUALIFICATION.** The original claim was that
**delta activity accounts for 91–93 %** of total spectral power, presented as a
hallmark of **hypsarrhythmia** (the chaotic high-amplitude slow-wave pattern that
defines West Syndrome between spasms).

That number was measured over a 0.5–4 Hz delta band, and a later audit found the
band was dominated by drift rather than neural activity:

| Sub-band | Share of 0.5–4 Hz power |
|---|---|
| 0.5–1 Hz (drift) | **61 %** |
| 1–4 Hz (true delta) | 39 % |

The clinical display high-passes at **1 Hz**, so the clinician never sees the
0.5–1 Hz component at all. The pipeline now high-passes at 1 Hz and defines delta
as 1–4 Hz. **The delta-dominance figure must be re-derived on the corrected band
before it is cited as evidence of hypsarrhythmia** — the underlying pattern may
well be real, but the 91–93 % number is not a valid measurement of it.

**Powerline interference** is confirmed: strong 50 Hz contamination (India uses
50 Hz AC), notch-filtered in preprocessing. Spectral analysis also shows power
collapsing above ~70 Hz, consistent with the recorder's 70 Hz hardware low-pass —
nothing above ~70 Hz in this recording is trustworthy.

---

## Spasm Events (from `spasms time stamp.xlsx`)

### Overview

| Metric | Value |
|--------|-------|
| **Total spasms annotated** | **23** |
| **First spasm** | at 0:58 (58 seconds into recording) |
| **Last spasm** | at 5:20–5:21.5 (320–321.5 seconds) |
| **Spasm cluster window** | First ~5.4 minutes of a 13.9-minute recording |
| **After spasm 23** | ~8.5 minutes of spasm-free EEG |

### Individual Spasm Timing

| # | Start | End | Duration |
|---|-------|-----|----------|
| 1 | 0:58 | 0:59 | 1.0 s |
| 2 | 1:14 | 1:15 | 1.0 s |
| 3 | 1:23.5 | 1:24.5 | 1.0 s |
| 4 | 1:32.5 | 1:33.5 | 1.0 s |
| 5 | 1:43 | 1:44 | 1.0 s |
| 6 | 1:53 | 1:54 | 1.0 s |
| 7 | 2:07 | 2:08 | 1.0 s |
| 8 | 2:14.5 | 2:16 | 1.5 s |
| 9 | 2:28.5 | 2:29.5 | 1.0 s |
| 10 | 2:38.5 | 2:39.5 | 1.0 s |
| 11 | 2:53.5 | 2:54.5 | 1.0 s |
| 12 | 3:00.5 | 3:01.5 | 1.0 s |
| 13 | 3:12 | 3:13 | 1.0 s |
| 14 | 3:21 | 3:22 | 1.0 s |
| 15 | 3:38 | 3:39 | 1.0 s |
| 16 | 3:54 | 3:55.5 | 1.5 s |
| 17 | 4:07 | 4:08 | 1.0 s |
| 18 | 4:18 | 4:19.5 | 1.5 s |
| 19 | 4:26 | 4:27.5 | 1.5 s |
| 20 | 4:39 | 4:40 | 1.0 s |
| 21 | 4:45 | 4:46 | 1.0 s |
| 22 | 4:48.5 | 4:49.5 | 1.0 s |
| 23 | 5:20 | 5:21.5 | 1.5 s |

### Spasm Statistics

| Metric | Value |
|--------|-------|
| **Min duration** | 1.0 s |
| **Max duration** | 1.5 s |
| **Mean duration** | 1.11 s |
| **Min inter-spasm interval** | 2.5 s (spasms 21→22) |
| **Max inter-spasm interval** | 30.5 s (spasms 22→23) |
| **Mean inter-spasm interval** | 10.8 s |

### What Are Infantile Spasms?
These brief (1–2 second) events are epileptic seizures. In West Syndrome they occur in **clusters** — the baby has many spasms in a row, then a period of recovery, then more spasms. The EEG during a spasm typically shows a large slow wave followed by sudden voltage suppression (called "electrodecrement"). This is what the model will be trained to detect.

---

## Data Split Summary (for Machine Learning)

| Class | Samples (200 Hz) | Percentage |
|-------|-----------------|------------|
| **Spasm (label = 1)** | ~5,100 | **3.0%** |
| **Non-spasm (label = 0)** | ~162,296 | **97.0%** |
| **Total** | 167,396 | 100% |

> **Important:** The dataset is **severely imbalanced** — only 3% of time is during a spasm. Any machine learning model must account for this (using oversampling, weighted loss, or appropriate metrics like F1-score instead of accuracy).

---

## Known Data Quality Issues

1. **Two dead electrodes — C4 (curve 21) and CZ (curve 34).** Flat for ~99 % of
   the recording. Excluded from the pipeline. Invisible in the clinical display
   because bipolar derivations subtract, so `FP2-C4` still shows FP2.
2. **50 Hz powerline noise** — strong, notch-filtered in preprocessing.
3. **Sub-1 Hz drift** — dominates the old 0.5–4 Hz delta band (61 % of its power).
   High-pass raised to 1 Hz to match the clinical display.
4. **Hardware low-pass at ~70 Hz** — nothing above that is trustworthy.
5. **DC offset** — present on O2 (curve 29), mean −60 µV.
6. **Electrode locator values are software defaults** — head circumference recorded
   as 55.0 cm, but a 3-month-old's head is ~40 cm. Positions were never measured,
   so precise spatial/source claims are unreliable.
7. **Single recording session** — one patient, 13.9 minutes. A deployable model
   would need many patients, validated leave-one-patient-out.
8. **No EMG** — enabled in the montage but never recorded, so the motor component
   of each spasm is unavailable.

> ❌ **Retracted item 2 (original):** *"Channel P3 (curve 37) — electrode likely
> disconnected or contaminated with EMG muscle artifact."* Curve 37 is the **ECG
> lead**. Its 1212 µV std is normal cardiac amplitude, not artifact.
>
> ❌ **Retracted item 4 (original):** *"One-sided recording — most active channels
> on the left hemisphere."* An artifact of the wrong channel names; the real
> montage is bilaterally symmetric.

---

## Summary / What Is Happening Here

This EEG captures a **3-month-old baby with West Syndrome** during a session where **23 infantile spasms** occurred in a cluster over about 4.5 minutes. 

The EEG background (between spasms) shows the classic **hypsarrhythmia** pattern — dominated by high-amplitude, chaotic slow (delta) waves that indicate severely abnormal brain activity.

The goal of the accompanying machine learning script (`train_model.py`) is to:
1. Extract feature-based windows from the EEG
2. Train a binary classifier to detect spasm vs non-spasm periods
3. Report accuracy, F1-score, and per-class performance

This is a stepping stone toward **automated seizure detection** — a clinically valuable tool that could alert doctors to seizures in real time without requiring a clinician to watch the EEG continuously.
