# Results — West Syndrome EEG Spasm Detection

> Full dataset: 1672 windows, 74 spasm [4.4%], 1598 non-spasm [95.6%]. Single 13.9-minute recording, single infant patient.

**These two tables are deliberately never merged into one row.**
- **Cross-validation** = real held-out generalization estimate, computed live by `run_all_models.py` via 5-fold `StratifiedGroupKFold` (see `outputs/cv_results/cv_summary.json`).
- **In-sample** = the same final model evaluated on the data it was trained on. This is a memorization ceiling, not a generalization estimate — reported only for reference.

Because this is a single patient / single recording, even the CV numbers only show consistency *within this one recording*, not generalization to a different infant. See `pipeline_breakdown.md` for the full caveat.

### Pipeline state for this run

- **11 EEG channels** (`FP1 FP2 C3 T3 T4 O1 O2 FZ PZ A1 A2`) — the channel map was corrected against the recording's Montage manager; two dead electrodes (**C4, CZ**, flat ~99% of the recording) are excluded. See `signal_inventory.md`.
- **ECG lead recovered** (curve 37, previously mislabelled `P3` and discarded) — 7 cardiac features added, processed by the separate `src/ecg_processing.py`.
- **381 features** = 319 per-channel EEG + 55 cross-channel + 7 cardiac (was 455).
- Bandpass **1–48 Hz** (was 0.5–40); CAR now averages **scalp electrodes only**.
- ECG context windows are clipped to the 60 s CV block so cardiac features cannot leak across folds.

> ⚠️ **Not comparable to earlier runs.** Channel set, filter band, referencing and feature count all changed. Treat these numbers as a fresh baseline.

> ⚠️ **The ECG features do not improve detection.** An ablation under this same CV gives Random Forest F1 0.7087 (EEG only) → 0.7139 (EEG+ECG) and Extra Trees 0.7302 → 0.7343 — gains ~0.005, an order of magnitude below the ±0.15 fold spread. ECG-only scores ROC-AUC 0.57–0.58, barely above chance. The improvement in this run comes from the **EEG** corrections (dead electrodes removed, CAR fixed, 1 Hz high-pass), not the cardiac block. See `signal_inventory.md`.

## Cross-Validation Results (held-out, StratifiedGroupKFold)

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Folds w/ positives |
|---|---|---|---|---|---|---|
| 01 Random Forest | 0.9813 ± 0.0117 | 0.9083 ± 0.1302 | 0.6146 ± 0.1847 | 0.7139 ± 0.1464 | 0.9853 ± 0.0157 | 5/5 |
| 02 XGBoost | 0.9749 ± 0.0100 | 0.7010 ± 0.2457 | 0.7910 ± 0.1672 | 0.7003 ± 0.1735 | 0.9868 ± 0.0154 | 5/5 |
| 03 LightGBM | 0.9780 ± 0.0092 | 0.7876 ± 0.2579 | 0.6470 ± 0.1543 | 0.6850 ± 0.1820 | 0.9841 ± 0.0151 | 5/5 |
| 04 SVM RBF | 0.9779 ± 0.0143 | 1.0000 ± 0.0000 | 0.4688 ± 0.2347 | 0.6050 ± 0.2091 | 0.9734 ± 0.0311 | 5/5 |
| 05 Extra Trees | 0.9827 ± 0.0130 | 1.0000 ± 0.0000 | 0.6012 ± 0.1835 | 0.7343 ± 0.1458 | 0.9828 ± 0.0192 | 5/5 |
| 06 Deep MLP | 0.9760 ± 0.0109 | 0.7689 ± 0.2441 | 0.6148 ± 0.1493 | 0.6626 ± 0.1588 | 0.9688 ± 0.0237 | 5/5 |
| 07 Stacking | 0.9744 ± 0.0127 | 0.6774 ± 0.2326 | 0.8285 ± 0.1747 | 0.7092 ± 0.1885 | 0.9865 ± 0.0155 | 5/5 |
| 08 Voting Ensemble | 0.9794 ± 0.0090 | 0.8077 ± 0.2234 | 0.7095 ± 0.1504 | 0.7195 ± 0.1421 | 0.9881 ± 0.0128 | 5/5 |
| 09 BiLSTM | 0.9685 ± 0.0102 | 0.6404 ± 0.2497 | 0.6595 ± 0.1691 | 0.6148 ± 0.1895 | 0.8922 ± 0.0791 | 5/5 |
| 10 1D CNN | 0.9824 ± 0.0135 | 0.8929 ± 0.0980 | 0.7258 ± 0.1719 | 0.7848 ± 0.1302 | 0.9435 ± 0.0692 | 5/5 |
| 11 MoE | 0.9802 ± 0.0070 | 0.7083 ± 0.1576 | 0.8584 ± 0.1548 | 0.7596 ± 0.1240 | 0.9467 ± 0.0726 | 5/5 |
| 12 EEGNet | 0.9421 ± 0.0301 | 0.4494 ± 0.1533 | 0.8260 ± 0.1812 | 0.5454 ± 0.1198 | 0.9504 ± 0.0467 | 5/5 |

### Best Models (by CV score)

| Metric | Best Model | Score |
|---|---|---|
| F1-Score (CV) | **10 1D CNN** | 0.7848 |
| ROC-AUC (CV) | **08 Voting Ensemble** | 0.9881 |
| Accuracy (CV) | **05 Extra Trees** | 0.9827 |

## In-Sample Results (upper bound / memorization ceiling — NOT a generalization estimate)

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 01 Random Forest | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 02 XGBoost | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 03 LightGBM | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 04 SVM RBF | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 05 Extra Trees | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 06 Deep MLP | 0.9994 | 0.9867 | 1.0000 | 0.9933 | 1.0000 |
| 07 Stacking | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 08 Voting Ensemble | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 09 BiLSTM | 0.9976 | 0.9487 | 1.0000 | 0.9737 | 1.0000 |
| 10 1D CNN | 0.9994 | 0.9867 | 1.0000 | 0.9933 | 1.0000 |
| 11 MoE | 0.9904 | 0.8222 | 1.0000 | 0.9024 | 1.0000 |
| 12 EEGNet | 0.9904 | 0.8222 | 1.0000 | 0.9024 | 0.9997 |

---

## Per-Model Detail

### 01 Random Forest

**Type:** sklearn | **Input:** Feature-based

500-tree Random Forest with SMOTE oversampling inside each CV fold. Class weight balanced via `class_weight='balanced_subsample'`.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9813 | 0.0117 |
| Precision | 0.9083 | 0.1302 |
| Recall | 0.6146 | 0.1847 |
| F1-Score | 0.7139 | 0.1464 |
| ROC-AUC  | 0.9853 | 0.0157 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9889 | 0.8571 | 0.9947 |
| 2 | 360 | 23 | 0.9583 | 0.5161 | 0.9742 |
| 3 | 240 | 4 | 0.9875 | 0.5714 | 0.9597 |
| 4 | 360 | 16 | 0.9889 | 0.8750 | 0.9991 |
| 5 | 352 | 15 | 0.9830 | 0.7500 | 0.9988 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 02 XGBoost

**Type:** sklearn | **Input:** Feature-based

XGBoost gradient boosting, `scale_pos_weight` tuned to class imbalance ratio.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9749 | 0.0100 |
| Precision | 0.7010 | 0.2457 |
| Recall | 0.7910 | 0.1672 |
| F1-Score | 0.7003 | 0.1735 |
| ROC-AUC  | 0.9868 | 0.0154 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9778 | 0.7500 | 0.9949 |
| 2 | 360 | 23 | 0.9694 | 0.6857 | 0.9576 |
| 3 | 240 | 4 | 0.9583 | 0.3750 | 0.9852 |
| 4 | 360 | 16 | 0.9833 | 0.8421 | 0.9982 |
| 5 | 352 | 15 | 0.9858 | 0.8485 | 0.9984 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 03 LightGBM

**Type:** sklearn | **Input:** Feature-based

LightGBM with `is_unbalance=True`. Histogram-based splits.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9780 | 0.0092 |
| Precision | 0.7876 | 0.2579 |
| Recall | 0.6470 | 0.1543 |
| F1-Score | 0.6850 | 0.1820 |
| ROC-AUC  | 0.9841 | 0.0151 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9833 | 0.7857 | 0.9902 |
| 2 | 360 | 23 | 0.9639 | 0.6061 | 0.9561 |
| 3 | 240 | 4 | 0.9708 | 0.3636 | 0.9809 |
| 4 | 360 | 16 | 0.9833 | 0.8125 | 0.9962 |
| 5 | 352 | 15 | 0.9886 | 0.8571 | 0.9972 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 04 SVM RBF

**Type:** sklearn | **Input:** Feature-based

Support Vector Classifier with RBF kernel and `class_weight='balanced'`. Preceded by StandardScaler in a Pipeline.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9779 | 0.0143 |
| Precision | 1.0000 | 0.0000 |
| Recall | 0.4688 | 0.2347 |
| F1-Score | 0.6050 | 0.2091 |
| ROC-AUC  | 0.9734 | 0.0311 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9861 | 0.8148 | 0.9991 |
| 2 | 360 | 23 | 0.9528 | 0.4138 | 0.9161 |
| 3 | 240 | 4 | 0.9875 | 0.4000 | 0.9650 |
| 4 | 360 | 16 | 0.9917 | 0.8966 | 0.9962 |
| 5 | 352 | 15 | 0.9716 | 0.5000 | 0.9907 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 05 Extra Trees

**Type:** sklearn | **Input:** Feature-based

Extremely Randomized Trees. Faster than RF due to random threshold selection; good variance reduction.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9827 | 0.0130 |
| Precision | 1.0000 | 0.0000 |
| Recall | 0.6012 | 0.1835 |
| F1-Score | 0.7343 | 0.1458 |
| ROC-AUC  | 0.9828 | 0.0192 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9917 | 0.8966 | 0.9983 |
| 2 | 360 | 23 | 0.9583 | 0.5161 | 0.9555 |
| 3 | 240 | 4 | 0.9917 | 0.6667 | 0.9635 |
| 4 | 360 | 16 | 0.9917 | 0.8966 | 0.9978 |
| 5 | 352 | 15 | 0.9801 | 0.6957 | 0.9990 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 06 Deep MLP

**Type:** sklearn | **Input:** Feature-based

3-hidden-layer MLP (512-256-128) via sklearn `MLPClassifier` with `class_weight='balanced'`.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9760 | 0.0109 |
| Precision | 0.7689 | 0.2441 |
| Recall | 0.6148 | 0.1493 |
| F1-Score | 0.6626 | 0.1588 |
| ROC-AUC  | 0.9688 | 0.0237 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9861 | 0.8148 | 0.9991 |
| 2 | 360 | 23 | 0.9556 | 0.5789 | 0.9604 |
| 3 | 240 | 4 | 0.9750 | 0.4000 | 0.9470 |
| 4 | 360 | 16 | 0.9833 | 0.8235 | 0.9945 |
| 5 | 352 | 15 | 0.9801 | 0.6957 | 0.9428 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 0.9994 | **Precision:** 0.9867 | **Recall:** 1.0000 | **F1:** 0.9933 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       0.99      1.00      0.99        74

    accuracy                           1.00      1672
   macro avg       0.99      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1597 | 1 |
| **True Spasm** | 0 | 74 |

---

### 07 Stacking

**Type:** sklearn | **Input:** Feature-based

Stacking ensemble: RF + XGBoost + ExtraTrees as base learners (3, not 4 — no LightGBM); Logistic Regression meta-learner.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9744 | 0.0127 |
| Precision | 0.6774 | 0.2326 |
| Recall | 0.8285 | 0.1747 |
| F1-Score | 0.7092 | 0.1885 |
| ROC-AUC  | 0.9865 | 0.0155 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9861 | 0.8571 | 0.9967 |
| 2 | 360 | 23 | 0.9639 | 0.6486 | 0.9594 |
| 3 | 240 | 4 | 0.9583 | 0.3750 | 0.9788 |
| 4 | 360 | 16 | 0.9722 | 0.7619 | 0.9985 |
| 5 | 352 | 15 | 0.9915 | 0.9032 | 0.9988 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 08 Voting Ensemble

**Type:** sklearn | **Input:** Feature-based

Soft-voting ensemble of RF + XGBoost + LightGBM + SVM. Averages probabilities before thresholding.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9794 | 0.0090 |
| Precision | 0.8077 | 0.2234 |
| Recall | 0.7095 | 0.1504 |
| F1-Score | 0.7195 | 0.1421 |
| ROC-AUC  | 0.9881 | 0.0128 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9833 | 0.7857 | 0.9958 |
| 2 | 360 | 23 | 0.9639 | 0.6061 | 0.9657 |
| 3 | 240 | 4 | 0.9750 | 0.5000 | 0.9820 |
| 4 | 360 | 16 | 0.9861 | 0.8485 | 0.9982 |
| 5 | 352 | 15 | 0.9886 | 0.8571 | 0.9988 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 1.0000 | **Precision:** 1.0000 | **Recall:** 1.0000 | **F1:** 1.0000 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       1.00      1.00      1.00        74

    accuracy                           1.00      1672
   macro avg       1.00      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1598 | 0 |
| **True Spasm** | 0 | 74 |

---

### 09 BiLSTM

**Type:** pytorch | **Input:** Raw EEG

2-layer Bidirectional LSTM with attention pooling on raw 11-channel x 200-timestep EEG. Focal loss, AdamW, WeightedRandomSampler. Raw windows scaled per-channel using train-fold statistics only (amplitude preserved).

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9685 | 0.0102 |
| Precision | 0.6404 | 0.2497 |
| Recall | 0.6595 | 0.1691 |
| F1-Score | 0.6148 | 0.1895 |
| ROC-AUC  | 0.8922 | 0.0791 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9750 | 0.7097 | 0.9715 |
| 2 | 360 | 23 | 0.9611 | 0.5882 | 0.8160 |
| 3 | 240 | 4 | 0.9542 | 0.2667 | 0.7797 |
| 4 | 360 | 16 | 0.9833 | 0.8235 | 0.9297 |
| 5 | 352 | 15 | 0.9688 | 0.6857 | 0.9640 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 0.9976 | **Precision:** 0.9487 | **Recall:** 1.0000 | **F1:** 0.9737 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       0.95      1.00      0.97        74

    accuracy                           1.00      1672
   macro avg       0.97      1.00      0.99      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1594 | 4 |
| **True Spasm** | 0 | 74 |

---

### 10 1D CNN

**Type:** pytorch | **Input:** Raw EEG

Multi-scale 1D CNN: three parallel conv branches on raw EEG. Concatenated features -> FC head. Focal loss. Same fold-safe raw scaling as BiLSTM.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9824 | 0.0135 |
| Precision | 0.8929 | 0.0980 |
| Recall | 0.7258 | 0.1719 |
| F1-Score | 0.7848 | 0.1302 |
| ROC-AUC  | 0.9435 | 0.0692 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9944 | 0.9333 | 0.9942 |
| 2 | 360 | 23 | 0.9583 | 0.5455 | 0.8092 |
| 3 | 240 | 4 | 0.9958 | 0.8571 | 0.9905 |
| 4 | 360 | 16 | 0.9806 | 0.7879 | 0.9764 |
| 5 | 352 | 15 | 0.9830 | 0.8000 | 0.9474 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 0.9994 | **Precision:** 0.9867 | **Recall:** 1.0000 | **F1:** 0.9933 | **ROC-AUC:** 1.0000 | **Avg Precision:** 1.0000

```
precision    recall  f1-score   support

   Non-Spasm       1.00      1.00      1.00      1598
       Spasm       0.99      1.00      0.99        74

    accuracy                           1.00      1672
   macro avg       0.99      1.00      1.00      1672
weighted avg       1.00      1.00      1.00      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1597 | 1 |
| **True Spasm** | 0 | 74 |

---

### 11 MoE

**Type:** pytorch | **Input:** Feature-based

Mixture of Experts (4 expert MLPs, top-2 sparse gating). Feature-space input (381 features: 319 EEG + 55 cross-channel + 7 cardiac). Load-balancing auxiliary loss.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9802 | 0.0070 |
| Precision | 0.7083 | 0.1576 |
| Recall | 0.8584 | 0.1548 |
| F1-Score | 0.7596 | 0.1240 |
| ROC-AUC  | 0.9467 | 0.0726 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.9917 | 0.9143 | 0.9991 |
| 2 | 360 | 23 | 0.9694 | 0.7179 | 0.9479 |
| 3 | 240 | 4 | 0.9792 | 0.5455 | 0.8061 |
| 4 | 360 | 16 | 0.9806 | 0.8205 | 0.9951 |
| 5 | 352 | 15 | 0.9801 | 0.8000 | 0.9852 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 0.9904 | **Precision:** 0.8222 | **Recall:** 1.0000 | **F1:** 0.9024 | **ROC-AUC:** 1.0000 | **Avg Precision:** 0.9996

```
precision    recall  f1-score   support

   Non-Spasm       1.00      0.99      0.99      1598
       Spasm       0.82      1.00      0.90        74

    accuracy                           0.99      1672
   macro avg       0.91      0.99      0.95      1672
weighted avg       0.99      0.99      0.99      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1582 | 16 |
| **True Spasm** | 0 | 74 |

---

### 12 EEGNet

**Type:** pytorch | **Input:** Raw EEG

EEGNet (Lawhern 2018): depthwise + separable convolutions designed for EEG. Same fold-safe raw scaling as BiLSTM.

#### Cross-Validation (5-fold StratifiedGroupKFold)

| Metric | Mean | Std |
|---|---|---|
| Accuracy | 0.9421 | 0.0301 |
| Precision | 0.4494 | 0.1533 |
| Recall | 0.8260 | 0.1812 |
| F1-Score | 0.5454 | 0.1198 |
| ROC-AUC  | 0.9504 | 0.0467 |

#### Fold-by-Fold Breakdown (5/5 folds had >=1 positive test window)

| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |
|---|---|---|---|---|---|
| 1 | 360 | 16 | 0.8861 | 0.4384 | 0.9686 |
| 2 | 360 | 23 | 0.9389 | 0.5217 | 0.8586 |
| 3 | 240 | 4 | 0.9500 | 0.4000 | 0.9841 |
| 4 | 360 | 16 | 0.9667 | 0.7000 | 0.9806 |
| 5 | 352 | 15 | 0.9688 | 0.6667 | 0.9600 |

#### In-Sample Classification Report (final model, full dataset — memorization ceiling)

**Accuracy:** 0.9904 | **Precision:** 0.8222 | **Recall:** 1.0000 | **F1:** 0.9024 | **ROC-AUC:** 0.9997 | **Avg Precision:** 0.9945

```
precision    recall  f1-score   support

   Non-Spasm       1.00      0.99      0.99      1598
       Spasm       0.82      1.00      0.90        74

    accuracy                           0.99      1672
   macro avg       0.91      0.99      0.95      1672
weighted avg       0.99      0.99      0.99      1672
```

#### Confusion Matrix (in-sample)

| | Pred Non-Spasm | Pred Spasm |
|---|---|---|
| **True Non-Spasm** | 1582 | 16 |
| **True Spasm** | 0 | 74 |

---

## Class Imbalance & Group Structure Notes

- Dataset: 1672 windows, **74 spasm** (4.4%) / **1598 non-spasm** (95.6%)
- Imbalance ratio: ~1 : 22
- Groups = 60-second blocks of the single recording. Only 6 of the 14 blocks contain any spasm window (the rest are the quiet tail after the spasm cluster ends). StratifiedGroupKFold spreads those 6 blocks across folds as evenly as it can, but with only 6 positive-bearing groups for 5 folds, perfect balance isn't achievable — see the 'Folds w/ positives' column above for exactly how each model's CV run split out.

| Model type | Imbalance strategy |
|---|---|
| sklearn (01-08) | SMOTE inside each CV fold + `class_weight='balanced'` |
| PyTorch DL (09-10, 12) | Focal Loss (α=0.85, γ=2.0) + WeightedRandomSampler + augmentation (noise + shift), fold-safe channel scaling |
| MoE (11) | Focal Loss + WeightedRandomSampler + feature-space noise augmentation (×3 spasm copies) |
