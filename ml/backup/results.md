# Infantile Spasms EEG Classifier — Run Results

## What We Did

We trained a machine learning classifier to automatically detect infantile spasm events from a clinical EEG recording of a 3-month-old baby diagnosed with **West Syndrome**.

The goal: given a short window of EEG signal, predict whether a spasm is occurring (label = 1) or not (label = 0).

---

## Pipeline (Step by Step)

### 1. Data Loading

| Parameter | Value |
|-----------|-------|
| Source file | `eeg.nspack` (Neurosoft ZIP archive) |
| Channels loaded | 13 active EEG channels |
| Total samples | 167,396 per channel |
| Duration | 837 seconds (~13.9 minutes) at 200 Hz |

### 2. Spasm Timestamp Parsing

- Source file: `spasms time stamp.xlsx`
- Loaded **23 manually annotated spasm intervals**
- Spasm cluster range: **58.0 s → 321.5 s** (first ~4.4 minutes of recording)
- Remaining ~8.5 minutes is spasm-free background EEG

### 3. Preprocessing

Applied two filters to every channel:

- **Notch filter at 50 Hz** — removes Indian powerline interference
- **Bandpass filter 0.5–40 Hz** — keeps only clinically relevant brain frequencies, discards DC drift and high-frequency noise

### 4. Feature Extraction (Sliding Window)

- Slid a **1-second window** over the recording with **0.5-second step** (50% overlap)
- Each window labeled spasm (1) or non-spasm (0) based on annotated intervals
- Features extracted per window from all 13 channels:
  - **Time-domain**: mean, variance, std deviation, skewness, kurtosis, peak-to-peak amplitude, zero-crossing rate, line length
  - **Frequency-domain**: relative power in Delta (0.5–4 Hz), Theta (4–8 Hz), Alpha (8–13 Hz), Beta (13–30 Hz) bands

**Result:** 1,672 total windows — 74 spasm (4.4%) | 1,598 non-spasm (95.6%)

### 5. Class Balancing + Cross-Validation (Leak-Free)

Two fixes were applied to prevent inflated scores:

**Fix 1 — SMOTE inside the CV fold (prevents synthetic leakage)**
SMOTE generates synthetic spasm samples to balance the 4%/96% class split. In the naive approach, SMOTE ran on all data before CV, meaning synthetic copies of validation samples appeared in training — artificially boosting scores. The fix wraps each model in an `ImbPipeline` (scaler → SMOTE → classifier) so SMOTE only sees training data within each fold. Validation folds always contain real samples only.

**Fix 2 — GroupKFold by 60-second time blocks (prevents temporal leakage)**
Standard random CV splits can put window #100 in training and window #101 in validation. Because adjacent EEG windows are highly correlated, the model effectively "sees" the answer. The fix assigns each window to a 60-second time block and uses `GroupKFold` to ensure entire time blocks stay together — train and validation sets are separated in time.

Result: **14 time blocks**, **5 folds**, SMOTE applied per fold only.

### 6. Model Training & Evaluation

Three classifiers were evaluated:

| Model | Accuracy | F1-Score | ROC-AUC |
|-------|----------|----------|---------|
| Random Forest | 0.9724 ± 0.0137 | 0.5097 ± 0.2794 | 0.9606 ± 0.0309 |
| Gradient Boosting | 0.9693 ± 0.0151 | 0.5822 ± 0.1851 | 0.9636 ± 0.0289 |
| **SVM (RBF)** | **0.9760 ± 0.0131** | **0.5848 ± 0.2550** | **0.9587 ± 0.0256** |

**Best model by F1: SVM (RBF)**

---

## How Scores Changed After Fixing Leakage

| Metric | Naive (leaked) | Fixed (honest) | Change |
|--------|---------------|----------------|--------|
| Accuracy | 0.993 | 0.976 | −0.017 |
| **F1-Score** | **0.994** | **0.585** | **−0.409** |
| ROC-AUC | 0.9999 | 0.960 | −0.040 |

The F1 drop from 0.994 → 0.585 is large and expected. The naive pipeline was unknowingly training on synthetic copies of its own test samples and on temporally adjacent windows — both are forms of data leakage that make the task artificially easy.

---

## Final Classification Report (SVM, in-sample fit on full data)

> **Note:** This report is in-sample only (fit and predict on the same data). It shows the model's capacity to separate the classes, not its generalisation ability. The CV scores above are the correct measure of expected real-world performance.

| Class | Precision | Recall | F1-Score | Support |
|-------|-----------|--------|----------|---------|
| Non-Spasm | 1.00 | 1.00 | 1.00 | 1598 |
| Spasm | 0.91 | 1.00 | 0.95 | 74 |
| **Overall accuracy** | | | **1.00** | **1672** |

---

## Interpreting the Honest Results

**ROC-AUC ~0.96** is genuinely strong. It means the model can rank spasm windows above non-spasm windows with 96% reliability — useful for a detection system that outputs a probability score.

**F1 ~0.58 ± 0.28** means binary classification is inconsistent across time blocks. The high variance (±0.28) indicates some time blocks are easy to detect and others are not — likely because spasm morphology and background EEG vary within the session.

**What this tells us clinically:** The model has learned real signal (delta power, amplitude bursts) that separates spasms from background EEG. But it is not robust enough to deploy — it would miss spasms or raise false alarms unpredictably on new time segments, let alone a new patient.

---

## Output

- Plot saved to: `results.png` — EEG trace with spasm annotations, confusion matrix, ROC curve, cross-validation scores, power spectrum, class distribution

---

## Caveats

- **Single patient, single session** — results cannot be generalised. A real detector needs multi-patient, multi-session data with leave-one-patient-out CV.
- **In-sample classification report** — the final confusion matrix is fit and evaluated on the same data. The 5-fold GroupKFold CV scores are the honest performance estimate.
- **14 time blocks is a small CV pool** — with only ~14 minutes of data, each fold has very few spasm-containing blocks, making F1 variance high.
- **P3 channel excluded** — electrode was disconnected (std = 1212 µV vs ~50–115 µV for clean channels).
- **50 Hz powerline noise** was present in several channels before filtering.
