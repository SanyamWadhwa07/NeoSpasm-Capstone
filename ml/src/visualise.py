"""
visualise.py
============
Generate all diagnostic plots for the West Syndrome EEG spasm detection pipeline.
Saves figures to outputs/figures/ directory.

Usage:
    python visualise.py

Output:
    outputs/figures/01_class_distribution.png
    outputs/figures/02_eeg_sample_spasm_vs_nonspasm.png
    outputs/figures/03_band_power_comparison.png
    outputs/figures/04_feature_correlation_heatmap.png
    outputs/figures/05_model_comparison_f1_auc.png
    outputs/figures/06_model_comparison_detailed.png
    outputs/figures/07_confusion_matrices.png
    outputs/figures/08_roc_curves.png
    outputs/figures/09_cv_fold_stability.png
    outputs/figures/10_feature_importance_rf.png
"""
import sys, io, os, warnings
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
warnings.filterwarnings('ignore')

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.colors import LinearSegmentedColormap
import joblib
import torch

os.makedirs('outputs/figures', exist_ok=True)
plt.rcParams.update({
    'figure.dpi': 150,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'font.size': 11,
})

# ── Load data ──────────────────────────────────────────────────
from preprocessing import (
    load_dataset_features, load_dataset_raw,
    EEG_CHANNELS, FS, WINDOW_SEC, BANDS,
    load_eeg, load_timestamps, preprocess_eeg
)
print("Loading features ...")
X_feat, y_feat, g_feat = load_dataset_features()
print("Loading raw windows ...")
X_raw, y_raw, g_raw = load_dataset_raw()

SPASM_IDX    = np.where(y_feat == 1)[0]
NON_IDX      = np.where(y_feat == 0)[0]
N_SPASM      = len(SPASM_IDX)
N_NON        = len(NON_IDX)
TOTAL        = len(y_feat)

PALETTE = {
    'spasm':     '#E05252',
    'non_spasm': '#5B9BD5',
    'neutral':   '#888888',
}

MODEL_NAMES = [
    '01 RF', '02 XGB', '03 LGBM', '04 SVM',
    '05 ExT', '06 MLP', '07 Stack', '08 Vote',
    '09 BiLSTM', '10 CNN', '11 MoE', '12 EEGNet',
]
_CV_KEYS = [
    '01 Random Forest', '02 XGBoost', '03 LightGBM', '04 SVM RBF',
    '05 Extra Trees', '06 Deep MLP', '07 Stacking', '08 Voting Ensemble',
    '09 BiLSTM', '10 1D CNN', '11 MoE', '12 EEGNet',
]
# Real CV results — loaded live from run_all_models.py's output, never hardcoded
# (an earlier version of this file hardcoded a stale copy of these numbers).
import json as _json
with open('outputs/cv_results/cv_summary.json', 'r', encoding='utf-8') as _f:
    _CV = _json.load(_f)
CV_F1  = [_CV[k]['f1']  for k in _CV_KEYS]
CV_AUC = [_CV[k]['roc'] for k in _CV_KEYS]
CV_ACC = [_CV[k]['acc'] for k in _CV_KEYS]
F1_SD  = [_CV[k]['f1_std']  for k in _CV_KEYS]
AUC_SD = [_CV[k]['roc_std'] for k in _CV_KEYS]


# ══════════════════════════════════════════════════════════════
#  01 Class distribution
# ══════════════════════════════════════════════════════════════
print("Plotting class distribution ...")
fig, axes = plt.subplots(1, 2, figsize=(11, 4))

# Bar chart
ax = axes[0]
bars = ax.bar(['Non-Spasm', 'Spasm'], [N_NON, N_SPASM],
              color=[PALETTE['non_spasm'], PALETTE['spasm']], width=0.5)
ax.set_ylabel('Number of Windows')
ax.set_title('Class Distribution')
for b, v in zip(bars, [N_NON, N_SPASM]):
    ax.text(b.get_x() + b.get_width()/2, v + 5, str(v), ha='center', va='bottom', fontsize=11)

# Pie chart
ax2 = axes[1]
ax2.pie([N_NON, N_SPASM], labels=['Non-Spasm\n{:.1f}%'.format(100*N_NON/TOTAL),
                                   'Spasm\n{:.1f}%'.format(100*N_SPASM/TOTAL)],
        colors=[PALETTE['non_spasm'], PALETTE['spasm']],
        autopct=None, startangle=90,
        wedgeprops=dict(edgecolor='white', linewidth=2))
ax2.set_title('Class Balance')

fig.suptitle(f'Dataset: {TOTAL} windows  ({WINDOW_SEC}s @ {FS}Hz, 50% overlap)', fontsize=12)
plt.tight_layout()
plt.savefig('outputs/figures/01_class_distribution.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  02 Raw EEG — spasm vs non-spasm window
# ══════════════════════════════════════════════════════════════
print("Plotting raw EEG windows ...")
t = np.linspace(0, WINDOW_SEC, X_raw.shape[2])
# Pick representative windows
sp_win  = X_raw[SPASM_IDX[len(SPASM_IDX)//2]]   # (C, T) — middle spasm window
non_win = X_raw[NON_IDX[len(NON_IDX)//2]]        # non-spasm window

fig, axes = plt.subplots(1, 2, figsize=(14, 8), sharey=False)
for ax, win, title, color in zip(axes,
                                  [non_win, sp_win],
                                  ['Non-Spasm Window', 'Spasm Window'],
                                  [PALETTE['non_spasm'], PALETTE['spasm']]):
    offset = 0
    for i, ch in enumerate(EEG_CHANNELS):
        ax.plot(t, win[i] + offset, color=color, linewidth=0.7, alpha=0.8)
        ax.text(-0.02, offset, ch, ha='right', va='center', fontsize=7,
                transform=ax.get_yaxis_transform())
        offset += 5
    ax.set_xlabel('Time (s)')
    ax.set_title(title, color=color, fontweight='bold')
    ax.set_yticks([])
    ax.set_xlim(0, WINDOW_SEC)

fig.suptitle('Raw EEG: 13 channels, 1-second window (true microvolt amplitude)', fontsize=12)
plt.tight_layout()
plt.savefig('outputs/figures/02_eeg_sample_spasm_vs_nonspasm.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  03 Band power comparison
# ══════════════════════════════════════════════════════════════
print("Plotting band power comparison ...")
from scipy import signal as sig

band_names = list(BANDS.keys())
band_ranges = list(BANDS.values())

def mean_band_powers(X_raw_subset):
    powers = {b: [] for b in band_names}
    for win in X_raw_subset[:, 0, :]:      # use channel 0 (AF7) representative
        freqs, psd = sig.welch(win, FS, nperseg=min(len(win), 256))
        total = float(np.trapezoid(psd[(freqs >= 0.5) & (freqs <= 48)],
                                   freqs[(freqs >= 0.5) & (freqs <= 48)])) + 1e-10
        for b, (lo, hi) in zip(band_names, band_ranges):
            mask = (freqs >= lo) & (freqs < hi)
            powers[b].append(float(np.trapezoid(psd[mask], freqs[mask])) / total)
    return {b: np.mean(v) for b, v in powers.items()}

bp_sp  = mean_band_powers(X_raw[SPASM_IDX])
bp_non = mean_band_powers(X_raw[NON_IDX])

x = np.arange(len(band_names))
w = 0.35
fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(x - w/2, [bp_non[b] for b in band_names], w,
       color=PALETTE['non_spasm'], label='Non-Spasm', edgecolor='white')
ax.bar(x + w/2, [bp_sp[b]  for b in band_names], w,
       color=PALETTE['spasm'],     label='Spasm',     edgecolor='white')
ax.set_xticks(x)
ax.set_xticklabels([f"{b}\n({lo}-{hi}Hz)" for b, (lo, hi) in zip(band_names, band_ranges)])
ax.set_ylabel('Relative Band Power')
ax.set_title('Mean Relative Band Power: Spasm vs Non-Spasm (channel AF7)')
ax.legend()
plt.tight_layout()
plt.savefig('outputs/figures/03_band_power_comparison.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  04 Feature correlation heatmap (top 30 features by variance)
# ══════════════════════════════════════════════════════════════
print("Plotting feature correlation heatmap ...")
top_idx = np.argsort(X_feat.var(axis=0))[::-1][:30]
X_top   = X_feat[:, top_idx]
corr    = np.corrcoef(X_top.T)

fig, ax = plt.subplots(figsize=(11, 9))
cmap = LinearSegmentedColormap.from_list('rdb', ['#3171AD', '#FFFFFF', '#C0392B'])
im = ax.imshow(corr, cmap=cmap, vmin=-1, vmax=1, aspect='auto')
plt.colorbar(im, ax=ax, label='Pearson r')
ax.set_title('Feature Correlation Matrix (top 30 highest-variance features)')
ax.set_xticks(range(30))
ax.set_yticks(range(30))
ax.set_xticklabels([str(i) for i in top_idx], fontsize=6, rotation=90)
ax.set_yticklabels([str(i) for i in top_idx], fontsize=6)
plt.tight_layout()
plt.savefig('outputs/figures/04_feature_correlation_heatmap.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  05 Model comparison — F1 and AUC bar chart
# ══════════════════════════════════════════════════════════════
print("Plotting model comparison ...")
x = np.arange(len(MODEL_NAMES))
w = 0.38

fig, axes = plt.subplots(1, 2, figsize=(16, 6))
colors_f1  = ['#E05252' if v == max(CV_F1)  else '#5B9BD5' for v in CV_F1]
colors_auc = ['#E05252' if v == max(CV_AUC) else '#5B9BD5' for v in CV_AUC]

for ax, vals, sds, title, cols in [
    (axes[0], CV_F1,  F1_SD,  'CV F1-Score (higher = better detection of spasms)',  colors_f1),
    (axes[1], CV_AUC, AUC_SD, 'CV ROC-AUC  (higher = better ranking)',             colors_auc),
]:
    bars = ax.bar(x, vals, color=cols, edgecolor='white', linewidth=0.8)
    ax.errorbar(x, vals, yerr=sds, fmt='none', color='#333333', capsize=4, linewidth=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(MODEL_NAMES, rotation=40, ha='right', fontsize=9)
    ax.set_title(title, fontsize=10)
    ax.set_ylim(0, 1.05)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width()/2, v + 0.01, f'{v:.3f}',
                ha='center', va='bottom', fontsize=7)

red_patch  = mpatches.Patch(color='#E05252', label='Best')
blue_patch = mpatches.Patch(color='#5B9BD5', label='Other')
axes[0].legend(handles=[red_patch, blue_patch])

plt.suptitle('Model Comparison — 5-fold StratifiedGroupKFold (no temporal leakage)', fontsize=12)
plt.tight_layout()
plt.savefig('outputs/figures/05_model_comparison_f1_auc.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  06 Detailed model comparison (3 metrics)
# ══════════════════════════════════════════════════════════════
print("Plotting detailed model comparison ...")
x = np.arange(len(MODEL_NAMES))
w = 0.26

fig, ax = plt.subplots(figsize=(15, 6))
ax.bar(x - w, CV_ACC, w, label='Accuracy', color='#5B9BD5', alpha=0.85, edgecolor='white')
ax.bar(x,     CV_F1,  w, label='F1-Score', color='#E05252', alpha=0.85, edgecolor='white')
ax.bar(x + w, CV_AUC, w, label='ROC-AUC',  color='#2ECC71', alpha=0.85, edgecolor='white')
ax.set_xticks(x)
ax.set_xticklabels(MODEL_NAMES, rotation=40, ha='right', fontsize=9)
ax.set_ylim(0, 1.08)
ax.set_ylabel('Score')
ax.set_title('All Metrics Comparison (5-fold CV)')
ax.legend()
ax.axhline(0.5, linestyle='--', color='#aaa', linewidth=0.8, label='0.5 baseline')
plt.tight_layout()
plt.savefig('outputs/figures/06_model_comparison_detailed.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  07 Confusion matrices for all 12 models (in-sample)
# ══════════════════════════════════════════════════════════════
print("Plotting confusion matrices ...")
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

def _sklearn_proba(path, X):
    return joblib.load(path).predict_proba(X)[:, 1]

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
            if isinstance(out, tuple): out = out[0]
            probs.append(torch.sigmoid(out).cpu().numpy())
    return np.concatenate(probs).ravel()

print("  Loading saved models ...")
import model_09_bilstm as m09
import model_10_cnn1d  as m10
import model_11_moe    as m11
import model_12_eegnet as m12
from preprocessing import apply_raw_scaler


def _raw_scaled(ck):
    """Apply the checkpoint's saved train-set channel scaler to X_raw."""
    mu, std = ck['raw_mu'], ck['raw_std']
    if not isinstance(mu, np.ndarray):
        mu, std = np.asarray(mu), np.asarray(std)
    return apply_raw_scaler(X_raw, mu, std)


ck = torch.load('outputs/models/model_09_bilstm.pt', map_location=DEVICE, weights_only=False)
bilstm = m09.BiLSTMAttention(n_channels=ck['n_channels']).to(DEVICE)
bilstm.load_state_dict(ck['state_dict'])
X_raw_bilstm = _raw_scaled(ck)

ck = torch.load('outputs/models/model_10_cnn1d.pt', map_location=DEVICE, weights_only=False)
cnn = m10.MultiScaleCNN(n_channels=ck['n_channels']).to(DEVICE)
cnn.load_state_dict(ck['state_dict'])
X_raw_cnn = _raw_scaled(ck)

ck     = torch.load('outputs/models/model_11_moe.pt', map_location=DEVICE, weights_only=False)
scaler = joblib.load('outputs/models/model_11_moe_scaler.pkl')
moe    = m11.MixtureOfExperts(in_dim=ck['in_dim'], n_experts=4, k=2, hidden=128).to(DEVICE)
moe.load_state_dict(ck['state_dict'])
X_sc   = scaler.transform(X_feat).astype(np.float32)

ck = torch.load('outputs/models/model_12_eegnet.pt', map_location=DEVICE, weights_only=False)
eegnet = m12.EEGNet(n_channels=ck['n_channels'], n_timesteps=ck['n_timesteps']).to(DEVICE)
eegnet.load_state_dict(ck['state_dict'])
X_raw_eegnet = _raw_scaled(ck)

probs_all = [
    _sklearn_proba('outputs/models/model_01_rf.pkl',         X_feat),
    _sklearn_proba('outputs/models/model_02_xgb.pkl',         X_feat),
    _sklearn_proba('outputs/models/model_03_lgbm.pkl',        X_feat),
    _sklearn_proba('outputs/models/model_04_svm.pkl',         X_feat),
    _sklearn_proba('outputs/models/model_05_extratrees.pkl',  X_feat),
    _sklearn_proba('outputs/models/model_06_mlp.pkl',         X_feat),
    _sklearn_proba('outputs/models/model_07_stacking.pkl',    X_feat),
    _sklearn_proba('outputs/models/model_08_voting.pkl',      X_feat),
    _dl_predict(bilstm, X_raw_bilstm),
    _dl_predict(cnn,    X_raw_cnn),
    _dl_predict(moe,    X_sc),
    _dl_predict(eegnet, X_raw_eegnet),
]
y_labels = [y_feat]*8 + [y_raw]*3 + [y_raw]

from sklearn.metrics import confusion_matrix, roc_curve, auc as sk_auc

fig, axes = plt.subplots(3, 4, figsize=(16, 11))
cmap_cm = LinearSegmentedColormap.from_list('wred', ['#FFFFFF', '#E05252'])
for ax, probs, y_true, name in zip(axes.ravel(), probs_all, y_labels, MODEL_NAMES):
    pred = (probs >= 0.5).astype(int)
    cm   = confusion_matrix(y_true, pred)
    im   = ax.imshow(cm, cmap=cmap_cm)
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i, j]), ha='center', va='center',
                    fontsize=12, fontweight='bold',
                    color='white' if cm[i, j] > cm.max()*0.5 else 'black')
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(['Non-S', 'Spasm'], fontsize=8)
    ax.set_yticklabels(['Non-S', 'Spasm'], fontsize=8)
    ax.set_xlabel('Predicted', fontsize=8); ax.set_ylabel('True', fontsize=8)
    ax.set_title(name, fontsize=9, fontweight='bold')

plt.suptitle('Confusion Matrices — Final Models (In-Sample)', fontsize=13)
plt.tight_layout()
plt.savefig('outputs/figures/07_confusion_matrices.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  08 ROC curves
# ══════════════════════════════════════════════════════════════
print("Plotting ROC curves ...")
fig, ax = plt.subplots(figsize=(9, 8))
colors = plt.cm.tab20(np.linspace(0, 1, 12))
for probs, y_true, name, c in zip(probs_all, y_labels, MODEL_NAMES, colors):
    fpr, tpr, _ = roc_curve(y_true, probs)
    roc_auc = sk_auc(fpr, tpr)
    ax.plot(fpr, tpr, color=c, linewidth=1.8, label=f'{name} (AUC={roc_auc:.3f})')
ax.plot([0, 1], [0, 1], 'k--', linewidth=0.8, label='Random')
ax.set_xlabel('False Positive Rate')
ax.set_ylabel('True Positive Rate')
ax.set_title('ROC Curves — All Models (In-Sample)')
ax.legend(loc='lower right', fontsize=7, ncol=2)
ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
plt.tight_layout()
plt.savefig('outputs/figures/08_roc_curves.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  09 CV fold stability (DL models)
# ══════════════════════════════════════════════════════════════
print("Plotting CV fold stability ...")
FOLD_DATA = {
    '09 BiLSTM': [0.5517, 0.7000, 0.0488, 0.4000, 0.7500],
    '10 1D CNN':  [0.6452, 0.7879, 0.2500, 0.5000, 0.7273],
    '11 MoE':     [0.8966, 0.8358, 0.1875, 0.5000, 0.7317],
    '12 EEGNet':  [0.4400, 0.5962, 0.1600, 0.1667, 0.6364],
}
fig, ax = plt.subplots(figsize=(10, 5))
folds = [1, 2, 3, 4, 5]
for i, (name, vals) in enumerate(FOLD_DATA.items()):
    ax.plot(folds, vals, marker='o', linewidth=2, label=name)
    ax.fill_between(folds, vals, alpha=0.07)
ax.axhline(0.5, linestyle='--', color='#aaa', linewidth=1, label='0.5 threshold')
ax.set_xlabel('Fold')
ax.set_ylabel('F1-Score')
ax.set_title('CV Fold Stability — Deep Learning Models\n(Fold 3 = hardest segment, sparse spasms)')
ax.set_xticks(folds)
ax.set_ylim(0, 1.05)
ax.legend()
plt.tight_layout()
plt.savefig('outputs/figures/09_cv_fold_stability.png', bbox_inches='tight')
plt.close()


# ══════════════════════════════════════════════════════════════
#  10 Feature importance — Random Forest
# ══════════════════════════════════════════════════════════════
print("Plotting feature importance ...")
from preprocessing import FEATURE_NAMES

rf_pipe = joblib.load('outputs/models/model_01_rf.pkl')
# pipeline: steps[0]=SMOTE or scaler, last estimator
try:
    rf = rf_pipe.named_steps['clf']
except Exception:
    rf = rf_pipe[-1]

importances = rf.feature_importances_
top_n = 25
idx = np.argsort(importances)[::-1][:top_n]

fig, ax = plt.subplots(figsize=(11, 7))
ax.barh(range(top_n), importances[idx][::-1],
        color='#5B9BD5', edgecolor='white')
feat_labels = [FEATURE_NAMES[i] if i < len(FEATURE_NAMES) else f'feat_{i}' for i in idx[::-1]]
ax.set_yticks(range(top_n))
ax.set_yticklabels(feat_labels, fontsize=8)
ax.set_xlabel('Feature Importance (mean decrease impurity)')
ax.set_title(f'Top {top_n} Most Important Features — Random Forest')
plt.tight_layout()
plt.savefig('outputs/figures/10_feature_importance_rf.png', bbox_inches='tight')
plt.close()


print("\nAll figures saved to outputs/figures/")
print('\n'.join(f'  outputs/figures/{f}' for f in sorted(os.listdir('outputs/figures'))))
