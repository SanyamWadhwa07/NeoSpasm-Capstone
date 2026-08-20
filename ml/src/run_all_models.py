"""
run_all_models.py
=================
Runs all 12 models sequentially and prints a final comparison table.
"""
import sys
import io
import os
import time
import warnings
# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
warnings.filterwarnings("ignore")

import numpy as np
import torch
import joblib
from sklearn.preprocessing import StandardScaler

os.makedirs('outputs/models', exist_ok=True)

results = {}
_models = {}   # keyed by model name → saved artefact(s)

def _run(name, fn):
    print(f"\n{'#'*60}")
    print(f"#  {name}")
    print(f"{'#'*60}")
    t0 = time.time()
    try:
        sc = fn()
        elapsed = time.time() - t0
        results[name] = {**sc, 'time': elapsed, 'error': None}
        print(f"  Done in {elapsed:.1f}s  |  F1={sc['f1']:.4f}  AUC={sc['roc']:.4f}")
    except Exception as e:
        elapsed = time.time() - t0
        results[name] = {'acc': 0, 'f1': 0, 'roc': 0, 'time': elapsed, 'error': str(e)}
        print(f"  ERROR: {e}")


# Load data once (from cache after first run)
from preprocessing import (
    load_dataset_features, load_dataset_raw, augment_spasm_windows, eval_cv,
    fit_raw_scaler, apply_raw_scaler
)
X_feat, y_feat, g_feat = load_dataset_features()
X_raw,  y_raw,  g_raw  = load_dataset_raw()
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')


def _save_sklearn(tag, pipe, path):
    if results.get(tag, {}).get('error'):
        return
    print(f"  Saving {tag} -> {path}")
    pipe.fit(X_feat, y_feat)
    joblib.dump(pipe, path)


def _aug_full(X, y, factor=4):
    idx   = np.where(y == 1)[0]
    X_aug = augment_spasm_windows(X[idx], factor=factor)
    return (np.concatenate([X, augment_spasm_windows(X[idx], factor=factor)]),
            np.concatenate([y, np.ones(len(augment_spasm_windows(X[idx], factor=factor)), dtype=int)]))


def _save_dl(tag, model, path, meta=None):
    if results.get(tag, {}).get('error'):
        return
    print(f"  Saving {tag} -> {path}")
    payload = {'state_dict': model.state_dict()}
    if meta:
        payload.update(meta)
    torch.save(payload, path)


# ── 01 Random Forest ───────────────────────────────────────────
from model_01_rf import build_pipeline as rf_pipe
_run("01 Random Forest", lambda: eval_cv(rf_pipe(), X_feat, y_feat, g_feat, label="01 Random Forest"))
_save_sklearn("01 Random Forest", rf_pipe(), 'outputs/models/model_01_rf.pkl')

# ── 02 XGBoost ─────────────────────────────────────────────────
from model_02_xgb import build_pipeline as xgb_pipe, _pos_weight
_run("02 XGBoost", lambda: eval_cv(xgb_pipe(_pos_weight(y_feat)), X_feat, y_feat, g_feat, label="02 XGBoost"))
_save_sklearn("02 XGBoost", xgb_pipe(_pos_weight(y_feat)), 'outputs/models/model_02_xgb.pkl')

# ── 03 LightGBM ────────────────────────────────────────────────
from model_03_lgbm import build_pipeline as lgb_pipe
_run("03 LightGBM", lambda: eval_cv(lgb_pipe(), X_feat, y_feat, g_feat, label="03 LightGBM"))
_save_sklearn("03 LightGBM", lgb_pipe(), 'outputs/models/model_03_lgbm.pkl')

# ── 04 SVM ─────────────────────────────────────────────────────
from model_04_svm import build_pipeline as svm_pipe
_run("04 SVM RBF", lambda: eval_cv(svm_pipe(), X_feat, y_feat, g_feat, label="04 SVM RBF"))
_save_sklearn("04 SVM RBF", svm_pipe(), 'outputs/models/model_04_svm.pkl')

# ── 05 Extra Trees ─────────────────────────────────────────────
from model_05_extratrees import build_pipeline as et_pipe
_run("05 Extra Trees", lambda: eval_cv(et_pipe(), X_feat, y_feat, g_feat, label="05 Extra Trees"))
_save_sklearn("05 Extra Trees", et_pipe(), 'outputs/models/model_05_extratrees.pkl')

# ── 06 Deep MLP ────────────────────────────────────────────────
from model_06_mlp import build_pipeline as mlp_pipe
_run("06 Deep MLP", lambda: eval_cv(mlp_pipe(), X_feat, y_feat, g_feat, label="06 Deep MLP"))
_save_sklearn("06 Deep MLP", mlp_pipe(), 'outputs/models/model_06_mlp.pkl')

# ── 07 Stacking ────────────────────────────────────────────────
from model_07_stacking import build_pipeline as stack_pipe
_run("07 Stacking", lambda: eval_cv(stack_pipe(), X_feat, y_feat, g_feat, label="07 Stacking"))
_save_sklearn("07 Stacking", stack_pipe(), 'outputs/models/model_07_stacking.pkl')

# ── 08 Voting ──────────────────────────────────────────────────
from model_08_voting import build_pipeline as vote_pipe
_run("08 Voting Ensemble", lambda: eval_cv(vote_pipe(), X_feat, y_feat, g_feat, label="08 Voting"))
_save_sklearn("08 Voting Ensemble", vote_pipe(), 'outputs/models/model_08_voting.pkl')

# ── 09 BiLSTM ──────────────────────────────────────────────────
import model_09_bilstm as m09
torch.manual_seed(42); np.random.seed(42)
_run("09 BiLSTM", lambda: m09.run_cv(X_raw, y_raw, g_raw))
if not results.get("09 BiLSTM", {}).get('error'):
    print("  Saving 09 BiLSTM -> outputs/models/model_09_bilstm.pt")
    raw_mu9, raw_std9 = fit_raw_scaler(X_raw)
    X_raw_sc9 = apply_raw_scaler(X_raw, raw_mu9, raw_std9)
    X_f, y_f = _aug_full(X_raw_sc9, y_raw, 4)
    mdl = m09.BiLSTMAttention(n_channels=X_raw.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(mdl.parameters(), lr=1e-3, weight_decay=1e-4)
    ldr = m09._make_loader(X_f, y_f, batch_size=32, oversample=True)
    for _ in range(100): m09._train_epoch(mdl, ldr, opt, m09.FocalLoss(0.85, 2.0))
    _save_dl("09 BiLSTM", mdl, 'outputs/models/model_09_bilstm.pt',
             {'n_channels': X_raw.shape[1], 'raw_mu': raw_mu9, 'raw_std': raw_std9})

# ── 10 1D CNN ──────────────────────────────────────────────────
import model_10_cnn1d as m10
torch.manual_seed(42); np.random.seed(42)
_run("10 1D CNN", lambda: m10.run_cv(X_raw, y_raw, g_raw))
if not results.get("10 1D CNN", {}).get('error'):
    print("  Saving 10 CNN1D -> outputs/models/model_10_cnn1d.pt")
    raw_mu10, raw_std10 = fit_raw_scaler(X_raw)
    X_raw_sc10 = apply_raw_scaler(X_raw, raw_mu10, raw_std10)
    X_f, y_f = _aug_full(X_raw_sc10, y_raw, 4)
    mdl = m10.MultiScaleCNN(n_channels=X_raw.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(mdl.parameters(), lr=1e-3, weight_decay=1e-4)
    ldr = m10._make_loader(X_f, y_f, batch_size=32, oversample=True)
    for _ in range(100): m09._train_epoch(mdl, ldr, opt, m09.FocalLoss(0.85, 2.0))
    _save_dl("10 1D CNN", mdl, 'outputs/models/model_10_cnn1d.pt',
             {'n_channels': X_raw.shape[1], 'raw_mu': raw_mu10, 'raw_std': raw_std10})

# ── 11 MoE ─────────────────────────────────────────────────────
import model_11_moe as m11
torch.manual_seed(42); np.random.seed(42)
_run("11 MoE", lambda: m11.run_cv(X_feat, y_feat, g_feat))
if not results.get("11 MoE", {}).get('error'):
    print("  Saving 11 MoE -> outputs/models/model_11_moe.pt")
    scaler = StandardScaler(); X_sc = scaler.fit_transform(X_feat)
    idx = np.where(y_feat == 1)[0]
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 0.01*X_sc[idx].std(), (3*len(idx), X_sc.shape[1])).astype(np.float32)
    X_f = np.concatenate([X_sc, X_sc[idx].repeat(3,axis=0)+noise])
    y_f = np.concatenate([y_feat, np.ones(3*len(idx), dtype=int)])
    mdl = m11.MixtureOfExperts(in_dim=X_sc.shape[1], n_experts=4, k=2, hidden=128).to(DEVICE)
    opt = torch.optim.AdamW(mdl.parameters(), lr=1e-3, weight_decay=1e-4)
    ldr = m11._make_loader(X_f, y_f, batch_size=64, oversample=True)
    crit = m09.FocalLoss(0.85, 2.0)
    for _ in range(120):
        mdl.train()
        for xb, yb in ldr:
            xb, yb = xb.to(DEVICE), yb.to(DEVICE)
            opt.zero_grad(); out, g = mdl(xb)
            (crit(out,yb) + 0.01*mdl.load_balance_loss(g)).backward()
            torch.nn.utils.clip_grad_norm_(mdl.parameters(), 1.0); opt.step()
    torch.save({'state_dict': mdl.state_dict(), 'in_dim': X_sc.shape[1]}, 'outputs/models/model_11_moe.pt')
    joblib.dump(scaler, 'outputs/models/model_11_moe_scaler.pkl')

# ── 12 EEGNet ──────────────────────────────────────────────────
import model_12_eegnet as m12
torch.manual_seed(42); np.random.seed(42)
_run("12 EEGNet", lambda: m12.run_cv(X_raw, y_raw, g_raw))
if not results.get("12 EEGNet", {}).get('error'):
    print("  Saving 12 EEGNet -> outputs/models/model_12_eegnet.pt")
    n_ch, n_t = X_raw.shape[1], X_raw.shape[2]
    raw_mu12, raw_std12 = fit_raw_scaler(X_raw)
    X_raw_sc12 = apply_raw_scaler(X_raw, raw_mu12, raw_std12)
    X_f, y_f = _aug_full(X_raw_sc12, y_raw, 5)
    mdl = m12.EEGNet(n_channels=n_ch, n_timesteps=n_t).to(DEVICE)
    opt = torch.optim.AdamW(mdl.parameters(), lr=1e-3, weight_decay=1e-4)
    ldr = m12._make_loader(X_f, y_f, batch_size=32, oversample=True)
    for _ in range(100): m09._train_epoch(mdl, ldr, opt, m09.FocalLoss(0.85, 2.0))
    _save_dl("12 EEGNet", mdl, 'outputs/models/model_12_eegnet.pt',
             {'n_channels': n_ch, 'n_timesteps': n_t, 'raw_mu': raw_mu12, 'raw_std': raw_std12})


# ── FINAL TABLE ────────────────────────────────────────────────
print("\n\n" + "=" * 70)
print("  FINAL MODEL COMPARISON  (5-fold StratifiedGroupKFold, no temporal leakage)")
print("=" * 70)
print(f"  {'Model':<28} {'Accuracy':>10} {'F1-Score':>10} {'ROC-AUC':>10} {'Time':>8}")
print("  " + "-" * 66)

best_f1 = max((v['f1'] for v in results.values()), default=0)
for name, sc in results.items():
    marker = " <<" if sc['f1'] == best_f1 and sc['error'] is None else ""
    if sc['error']:
        print(f"  {name:<28}  ERROR: {sc['error'][:40]}")
    else:
        print(f"  {name:<28} {sc['acc']:>10.4f} {sc['f1']:>10.4f} {sc['roc']:>10.4f} {sc['time']:>7.0f}s{marker}")

# ── EXPORT REAL CV RESULTS  ───────────────────────────────────
# This is the single source of truth for evaluate.py's report — no more
# hardcoded/stale numbers copy-pasted from a previous run.
import json


def _json_safe(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


os.makedirs('outputs/cv_results', exist_ok=True)
cv_export = {name: {k: v for k, v in sc.items() if k not in ('time', 'error')}
             for name, sc in results.items() if not sc.get('error')}
with open('outputs/cv_results/cv_summary.json', 'w', encoding='utf-8') as f:
    json.dump(cv_export, f, indent=2, default=_json_safe)
print(f"\n  CV summary written -> outputs/cv_results/cv_summary.json")

print("=" * 70)
best_name = max(results, key=lambda n: results[n]['f1'] if not results[n]['error'] else 0)
bc = results[best_name]
print(f"\n  Best by F1: {best_name}")
print(f"  Acc={bc['acc']:.4f}  F1={bc['f1']:.4f}  AUC={bc['roc']:.4f}")
print("=" * 70)
