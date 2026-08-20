"""
evaluate.py
===========
Load every saved model from outputs/models/, run predictions on the full
dataset (in-sample "upper bound" numbers), load the REAL cross-validation
results written by run_all_models.py (outputs/cv_results/cv_summary.json),
and write a complete results.md report with the two kept strictly separate.

Usage:
    python evaluate.py
"""
import sys, io, os, json, warnings
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
warnings.filterwarnings('ignore')

import numpy as np
import torch
import joblib
from sklearn.metrics import (
    classification_report, confusion_matrix,
    roc_auc_score, f1_score, accuracy_score,
    precision_score, recall_score, average_precision_score
)

os.makedirs('outputs/models', exist_ok=True)

# ── Load data ──────────────────────────────────────────────────
from preprocessing import (
    load_dataset_features, load_dataset_raw, apply_raw_scaler
)

print("Loading feature dataset ...")
X_feat, y_feat, g_feat = load_dataset_features()
print("Loading raw window dataset ...")
X_raw,  y_raw,  g_raw  = load_dataset_raw()

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
N_SPASM     = int(y_feat.sum())
N_NONSPASM  = int((y_feat == 0).sum())
TOTAL       = len(y_feat)

# ── Load REAL cross-validation results (written by run_all_models.py) ──
CV_PATH = 'outputs/cv_results/cv_summary.json'
if not os.path.exists(CV_PATH):
    raise SystemExit(
        f"'{CV_PATH}' not found. Run `python run_all_models.py` first — "
        f"it performs the actual cross-validation and writes this file. "
        f"evaluate.py no longer computes or hardcodes CV numbers itself."
    )
with open(CV_PATH, 'r', encoding='utf-8') as f:
    CV_RESULTS = json.load(f)

# ── Deep learning helpers ────────────────────────────────────
def _dl_predict(model, X_np, batch=256):
    model.eval()
    from torch.utils.data import DataLoader, TensorDataset
    loader = DataLoader(TensorDataset(torch.tensor(X_np, dtype=torch.float32)),
                        batch_size=batch, shuffle=False)
    probs = []
    with torch.no_grad():
        for (xb,) in loader:
            xb = xb.to(DEVICE)
            out = model(xb)
            if isinstance(out, tuple):
                out = out[0]
            probs.append(torch.sigmoid(out).cpu().numpy())
    return np.concatenate(probs).ravel()


def _threshold_metrics(y_true, y_prob, thr=0.5):
    y_pred = (y_prob >= thr).astype(int)
    acc  = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec  = recall_score(y_true, y_pred, zero_division=0)
    f1   = f1_score(y_true, y_pred, zero_division=0)
    auc  = roc_auc_score(y_true, y_prob) if y_true.sum() > 0 else 0.0
    ap   = average_precision_score(y_true, y_prob) if y_true.sum() > 0 else 0.0
    cm   = confusion_matrix(y_true, y_pred)
    report = classification_report(y_true, y_pred,
                                   target_names=['Non-Spasm', 'Spasm'],
                                   zero_division=0)
    return dict(acc=acc, prec=prec, rec=rec, f1=f1, auc=auc, ap=ap, cm=cm, report=report)


# ══════════════════════════════════════════════════════════════
#  Evaluate each saved model — IN-SAMPLE metrics only.
#  (Real generalization estimate = CV_RESULTS loaded above.)
# ══════════════════════════════════════════════════════════════
results = {}   # name -> dict

def _sklearn_proba(path, X):
    pipe = joblib.load(path)
    return pipe.predict_proba(X)[:, 1]


def _load_raw_scaled(ck):
    """Apply the checkpoint's saved train-set scaler to the raw windows."""
    mu, std = ck['raw_mu'], ck['raw_std']
    if not isinstance(mu, np.ndarray):
        mu, std = np.asarray(mu), np.asarray(std)
    return apply_raw_scaler(X_raw, mu, std)


print("\n[01] Random Forest ...")
prob = _sklearn_proba('outputs/models/model_01_rf.pkl', X_feat)
results['01 Random Forest'] = _threshold_metrics(y_feat, prob)

print("[02] XGBoost ...")
prob = _sklearn_proba('outputs/models/model_02_xgb.pkl', X_feat)
results['02 XGBoost'] = _threshold_metrics(y_feat, prob)

print("[03] LightGBM ...")
prob = _sklearn_proba('outputs/models/model_03_lgbm.pkl', X_feat)
results['03 LightGBM'] = _threshold_metrics(y_feat, prob)

print("[04] SVM RBF ...")
prob = _sklearn_proba('outputs/models/model_04_svm.pkl', X_feat)
results['04 SVM RBF'] = _threshold_metrics(y_feat, prob)

print("[05] Extra Trees ...")
prob = _sklearn_proba('outputs/models/model_05_extratrees.pkl', X_feat)
results['05 Extra Trees'] = _threshold_metrics(y_feat, prob)

print("[06] Deep MLP ...")
prob = _sklearn_proba('outputs/models/model_06_mlp.pkl', X_feat)
results['06 Deep MLP'] = _threshold_metrics(y_feat, prob)

print("[07] Stacking ...")
prob = _sklearn_proba('outputs/models/model_07_stacking.pkl', X_feat)
results['07 Stacking'] = _threshold_metrics(y_feat, prob)

print("[08] Voting Ensemble ...")
prob = _sklearn_proba('outputs/models/model_08_voting.pkl', X_feat)
results['08 Voting Ensemble'] = _threshold_metrics(y_feat, prob)

print("[09] BiLSTM ...")
import model_09_bilstm as m09
ck = torch.load('outputs/models/model_09_bilstm.pt', map_location=DEVICE, weights_only=False)
m09_model = m09.BiLSTMAttention(n_channels=ck['n_channels']).to(DEVICE)
m09_model.load_state_dict(ck['state_dict'])
prob = _dl_predict(m09_model, _load_raw_scaled(ck))
results['09 BiLSTM'] = _threshold_metrics(y_raw, prob)

print("[10] 1D CNN ...")
import model_10_cnn1d as m10
ck = torch.load('outputs/models/model_10_cnn1d.pt', map_location=DEVICE, weights_only=False)
m10_model = m10.MultiScaleCNN(n_channels=ck['n_channels']).to(DEVICE)
m10_model.load_state_dict(ck['state_dict'])
prob = _dl_predict(m10_model, _load_raw_scaled(ck))
results['10 1D CNN'] = _threshold_metrics(y_raw, prob)

print("[11] MoE ...")
import model_11_moe as m11
ck     = torch.load('outputs/models/model_11_moe.pt', map_location=DEVICE, weights_only=False)
scaler = joblib.load('outputs/models/model_11_moe_scaler.pkl')
m11_model = m11.MixtureOfExperts(in_dim=ck['in_dim'], n_experts=4, k=2, hidden=128).to(DEVICE)
m11_model.load_state_dict(ck['state_dict'])
X_sc = scaler.transform(X_feat).astype(np.float32)
prob = _dl_predict(m11_model, X_sc)
results['11 MoE'] = _threshold_metrics(y_feat, prob)

print("[12] EEGNet ...")
import model_12_eegnet as m12
ck = torch.load('outputs/models/model_12_eegnet.pt', map_location=DEVICE, weights_only=False)
m12_model = m12.EEGNet(n_channels=ck['n_channels'], n_timesteps=ck['n_timesteps']).to(DEVICE)
m12_model.load_state_dict(ck['state_dict'])
prob = _dl_predict(m12_model, _load_raw_scaled(ck))
results['12 EEGNet'] = _threshold_metrics(y_raw, prob)


# ══════════════════════════════════════════════════════════════
#  Write results.md
# ══════════════════════════════════════════════════════════════
CV_KEY = {  # map report display name -> key used when saved to JSON
    '01 Random Forest':   '01 Random Forest',
    '02 XGBoost':         '02 XGBoost',
    '03 LightGBM':        '03 LightGBM',
    '04 SVM RBF':         '04 SVM RBF',
    '05 Extra Trees':     '05 Extra Trees',
    '06 Deep MLP':        '06 Deep MLP',
    '07 Stacking':        '07 Stacking',
    '08 Voting Ensemble': '08 Voting Ensemble',
    '09 BiLSTM':          '09 BiLSTM',
    '10 1D CNN':          '10 1D CNN',
    '11 MoE':             '11 MoE',
    '12 EEGNet':          '12 EEGNet',
}

MODEL_TYPE = {
    '01 Random Forest':   ('sklearn', 'Feature-based'),
    '02 XGBoost':         ('sklearn', 'Feature-based'),
    '03 LightGBM':        ('sklearn', 'Feature-based'),
    '04 SVM RBF':         ('sklearn', 'Feature-based'),
    '05 Extra Trees':     ('sklearn', 'Feature-based'),
    '06 Deep MLP':        ('sklearn', 'Feature-based'),
    '07 Stacking':        ('sklearn', 'Feature-based'),
    '08 Voting Ensemble': ('sklearn', 'Feature-based'),
    '09 BiLSTM':          ('pytorch', 'Raw EEG'),
    '10 1D CNN':          ('pytorch', 'Raw EEG'),
    '11 MoE':             ('pytorch', 'Feature-based'),
    '12 EEGNet':          ('pytorch', 'Raw EEG'),
}

DESCRIPTIONS = {
    '01 Random Forest':   "500-tree Random Forest with SMOTE oversampling inside each CV fold. Class weight balanced via `class_weight='balanced_subsample'`.",
    '02 XGBoost':         "XGBoost gradient boosting, `scale_pos_weight` tuned to class imbalance ratio.",
    '03 LightGBM':        "LightGBM with `is_unbalance=True`. Histogram-based splits.",
    '04 SVM RBF':         "Support Vector Classifier with RBF kernel and `class_weight='balanced'`. Preceded by StandardScaler in a Pipeline.",
    '05 Extra Trees':     "Extremely Randomized Trees. Faster than RF due to random threshold selection; good variance reduction.",
    '06 Deep MLP':        "3-hidden-layer MLP (512-256-128) via sklearn `MLPClassifier` with `class_weight='balanced'`.",
    '07 Stacking':        "Stacking ensemble: RF + XGBoost + ExtraTrees as base learners (3, not 4 — no LightGBM); Logistic Regression meta-learner.",
    '08 Voting Ensemble': "Soft-voting ensemble of RF + XGBoost + LightGBM + SVM. Averages probabilities before thresholding.",
    '09 BiLSTM':          "2-layer Bidirectional LSTM with attention pooling on raw 11-channel x 200-timestep EEG. Focal loss, AdamW, WeightedRandomSampler. Raw windows scaled per-channel using train-fold statistics only (amplitude preserved).",
    '10 1D CNN':          "Multi-scale 1D CNN: three parallel conv branches on raw EEG. Concatenated features -> FC head. Focal loss. Same fold-safe raw scaling as BiLSTM.",
    '11 MoE':             "Mixture of Experts (4 expert MLPs, top-2 sparse gating). Feature-space input (381 features: 319 EEG + 55 cross-channel + 7 cardiac). Load-balancing auxiliary loss.",
    '12 EEGNet':          "EEGNet (Lawhern 2018): depthwise + separable convolutions designed for EEG. Same fold-safe raw scaling as BiLSTM.",
}

def _cm_str(cm):
    tn, fp, fn, tp = cm.ravel()
    return (f"| | Pred Non-Spasm | Pred Spasm |\n"
            f"|---|---|---|\n"
            f"| **True Non-Spasm** | {tn} | {fp} |\n"
            f"| **True Spasm** | {fn} | {tp} |")


lines = []
lines.append("# Results — West Syndrome EEG Spasm Detection")
lines.append("")
lines.append(f"> Full dataset: {TOTAL} windows, "
             f"{N_SPASM} spasm [{100*N_SPASM/TOTAL:.1f}%], "
             f"{N_NONSPASM} non-spasm [{100*N_NONSPASM/TOTAL:.1f}%]. "
             f"Single 13.9-minute recording, single infant patient.")
lines.append("")
lines.append("**These two tables are deliberately never merged into one row.**")
lines.append("- **Cross-validation** = real held-out generalization estimate, computed live by "
             "`run_all_models.py` via 5-fold `StratifiedGroupKFold` (see `outputs/cv_results/cv_summary.json`).")
lines.append("- **In-sample** = the same final model evaluated on the data it was trained on. "
             "This is a memorization ceiling, not a generalization estimate — reported only for reference.")
lines.append("")
lines.append("Because this is a single patient / single recording, even the CV numbers only show "
              "consistency *within this one recording*, not generalization to a different infant. "
              "See `pipeline_breakdown.md` for the full caveat.")
lines.append("")
lines.append("### Pipeline state for this run")
lines.append("")
lines.append("- **11 EEG channels** (`FP1 FP2 C3 T3 T4 O1 O2 FZ PZ A1 A2`) — the channel map was "
             "corrected against the recording's Montage manager; two dead electrodes (**C4, CZ**, "
             "flat ~99% of the recording) are excluded. See `signal_inventory.md`.")
lines.append("- **ECG lead recovered** (curve 37, previously mislabelled `P3` and discarded) — "
             "7 cardiac features added, processed by the separate `src/ecg_processing.py`.")
lines.append("- **381 features** = 319 per-channel EEG + 55 cross-channel + 7 cardiac (was 455).")
lines.append("- Bandpass **1–48 Hz** (was 0.5–40); CAR now averages **scalp electrodes only**.")
lines.append("- ECG context windows are clipped to the 60 s CV block so cardiac features cannot "
             "leak across folds.")
lines.append("")
lines.append("> ⚠️ **Not comparable to earlier runs.** Channel set, filter band, referencing and "
             "feature count all changed. Treat these numbers as a fresh baseline.")
lines.append("")
lines.append("> ⚠️ **The ECG features do not improve detection.** An ablation under this same CV "
             "gives Random Forest F1 0.7087 (EEG only) → 0.7139 (EEG+ECG) and Extra Trees "
             "0.7302 → 0.7343 — gains ~0.005, an order of magnitude below the ±0.15 fold spread. "
             "ECG-only scores ROC-AUC 0.57–0.58, barely above chance. The improvement in this run "
             "comes from the **EEG** corrections (dead electrodes removed, CAR fixed, 1 Hz "
             "high-pass), not the cardiac block. See `signal_inventory.md`.")
lines.append("")

# ── CV summary table ──────────────────────────────────────────
lines.append("## Cross-Validation Results (held-out, StratifiedGroupKFold)")
lines.append("")
lines.append("| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Folds w/ positives |")
lines.append("|---|---|---|---|---|---|---|")
for name in results:
    cv = CV_RESULTS[CV_KEY[name]]
    lines.append(
        f"| {name} | {cv['acc']:.4f} ± {cv['acc_std']:.4f} | "
        f"{cv['prec']:.4f} ± {cv['prec_std']:.4f} | "
        f"{cv['rec']:.4f} ± {cv['rec_std']:.4f} | "
        f"{cv['f1']:.4f} ± {cv['f1_std']:.4f} | "
        f"{cv['roc']:.4f} ± {cv['roc_std']:.4f} | "
        f"{cv['n_folds_with_positives']}/5 |"
    )
lines.append("")

best_f1  = max(results, key=lambda n: CV_RESULTS[CV_KEY[n]]['f1'])
best_auc = max(results, key=lambda n: CV_RESULTS[CV_KEY[n]]['roc'])
best_acc = max(results, key=lambda n: CV_RESULTS[CV_KEY[n]]['acc'])
lines.append("### Best Models (by CV score)")
lines.append("")
lines.append("| Metric | Best Model | Score |")
lines.append("|---|---|---|")
lines.append(f"| F1-Score (CV) | **{best_f1}** | {CV_RESULTS[CV_KEY[best_f1]]['f1']:.4f} |")
lines.append(f"| ROC-AUC (CV) | **{best_auc}** | {CV_RESULTS[CV_KEY[best_auc]]['roc']:.4f} |")
lines.append(f"| Accuracy (CV) | **{best_acc}** | {CV_RESULTS[CV_KEY[best_acc]]['acc']:.4f} |")
lines.append("")

# ── In-sample table (clearly separate) ────────────────────────
lines.append("## In-Sample Results (upper bound / memorization ceiling — NOT a generalization estimate)")
lines.append("")
lines.append("| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |")
lines.append("|---|---|---|---|---|---|")
for name, m in results.items():
    lines.append(f"| {name} | {m['acc']:.4f} | {m['prec']:.4f} | {m['rec']:.4f} | "
                 f"{m['f1']:.4f} | {m['auc']:.4f} |")
lines.append("")

# ── Per-model detail ───────────────────────────────────────────
lines.append("---")
lines.append("")
lines.append("## Per-Model Detail")
lines.append("")

for name, m in results.items():
    cv = CV_RESULTS[CV_KEY[name]]
    kind, data_type = MODEL_TYPE[name]
    lines.append(f"### {name}")
    lines.append("")
    lines.append(f"**Type:** {kind} | **Input:** {data_type}")
    lines.append("")
    lines.append(DESCRIPTIONS[name])
    lines.append("")
    lines.append("#### Cross-Validation (5-fold StratifiedGroupKFold)")
    lines.append("")
    lines.append("| Metric | Mean | Std |")
    lines.append("|---|---|---|")
    lines.append(f"| Accuracy | {cv['acc']:.4f} | {cv['acc_std']:.4f} |")
    lines.append(f"| Precision | {cv['prec']:.4f} | {cv['prec_std']:.4f} |")
    lines.append(f"| Recall | {cv['rec']:.4f} | {cv['rec_std']:.4f} |")
    lines.append(f"| F1-Score | {cv['f1']:.4f} | {cv['f1_std']:.4f} |")
    lines.append(f"| ROC-AUC  | {cv['roc']:.4f} | {cv['roc_std']:.4f} |")
    lines.append("")
    lines.append(f"#### Fold-by-Fold Breakdown ({cv['n_folds_with_positives']}/5 folds had >=1 positive test window)")
    lines.append("")
    lines.append("| Fold | n_test | n_pos_test | Accuracy | F1-Score | ROC-AUC |")
    lines.append("|---|---|---|---|---|---|")
    for r in cv['folds']:
        auc_disp = "NA (0 positives)" if (isinstance(r['roc'], str) or r['roc'] != r['roc']) else f"{r['roc']:.4f}"
        lines.append(f"| {r['fold']} | {r['n_test']} | {r['n_pos_test']} | {r['acc']:.4f} | {r['f1']:.4f} | {auc_disp} |")
    lines.append("")

    lines.append("#### In-Sample Classification Report (final model, full dataset — memorization ceiling)")
    lines.append("")
    lines.append(f"**Accuracy:** {m['acc']:.4f} | **Precision:** {m['prec']:.4f} | "
                 f"**Recall:** {m['rec']:.4f} | **F1:** {m['f1']:.4f} | "
                 f"**ROC-AUC:** {m['auc']:.4f} | **Avg Precision:** {m['ap']:.4f}")
    lines.append("")
    lines.append("```")
    lines.append(m['report'].strip())
    lines.append("```")
    lines.append("")
    lines.append("#### Confusion Matrix (in-sample)")
    lines.append("")
    lines.append(_cm_str(m['cm']))
    lines.append("")
    lines.append("---")
    lines.append("")

# ── Class imbalance note ──────────────────────────────────────
lines.append("## Class Imbalance & Group Structure Notes")
lines.append("")
lines.append(f"- Dataset: {TOTAL} windows, **{N_SPASM} spasm** ({100*N_SPASM/TOTAL:.1f}%) / "
             f"**{N_NONSPASM} non-spasm** ({100*N_NONSPASM/TOTAL:.1f}%)")
lines.append("- Imbalance ratio: ~1 : {:.0f}".format(N_NONSPASM / max(N_SPASM, 1)))
lines.append("- Groups = 60-second blocks of the single recording. Only 6 of the 14 blocks contain "
             "any spasm window (the rest are the quiet tail after the spasm cluster ends). "
             "StratifiedGroupKFold spreads those 6 blocks across folds as evenly as it can, but with "
             "only 6 positive-bearing groups for 5 folds, perfect balance isn't achievable — see the "
             "'Folds w/ positives' column above for exactly how each model's CV run split out.")
lines.append("")
lines.append("| Model type | Imbalance strategy |")
lines.append("|---|---|")
lines.append("| sklearn (01-08) | SMOTE inside each CV fold + `class_weight='balanced'` |")
lines.append("| PyTorch DL (09-10, 12) | Focal Loss (α=0.85, γ=2.0) + WeightedRandomSampler + augmentation (noise + shift), fold-safe channel scaling |")
lines.append("| MoE (11) | Focal Loss + WeightedRandomSampler + feature-space noise augmentation (×3 spasm copies) |")
lines.append("")

os.makedirs('docs/reports', exist_ok=True)
out_path = 'docs/reports/results.md'
with open(out_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print(f"\nSaved -> {out_path}")
print(f"\nQuick CV summary (real, from outputs/cv_results/cv_summary.json):")
print(f"{'Model':<28} {'CV F1':>8} {'CV AUC':>8} {'Pos folds':>10}")
print("-" * 58)
for name in results:
    cv = CV_RESULTS[CV_KEY[name]]
    print(f"  {name:<26} {cv['f1']:.4f} {cv['roc']:.4f} {cv['n_folds_with_positives']}/5")
