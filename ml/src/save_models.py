"""
save_models.py
==============
Train each model on the FULL dataset and save to outputs/models/.
Run this once after run_all_models.py finishes CV evaluation.

Saved artefacts
  outputs/models/model_01_rf.pkl        sklearn Pipeline (joblib)
  outputs/models/model_02_xgb.pkl
  outputs/models/model_03_lgbm.pkl
  outputs/models/model_04_svm.pkl
  outputs/models/model_05_extratrees.pkl
  outputs/models/model_06_mlp.pkl
  outputs/models/model_07_stacking.pkl
  outputs/models/model_08_voting.pkl
  outputs/models/model_09_bilstm.pt     PyTorch state_dict
  outputs/models/model_10_cnn1d.pt
  outputs/models/model_11_moe.pt  +  outputs/models/model_11_moe_scaler.pkl
  outputs/models/model_12_eegnet.pt
"""
import sys, io, os, warnings
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
warnings.filterwarnings('ignore')

import numpy as np
import torch
import joblib
from sklearn.preprocessing import StandardScaler

os.makedirs('outputs/models', exist_ok=True)

from preprocessing import (
    load_dataset_features, load_dataset_raw,
    augment_spasm_windows, RANDOM_STATE, fit_raw_scaler, apply_raw_scaler
)

# ── Load data (served from cache) ──────────────────────────────
print("Loading features ...")
X_feat, y_feat, _ = load_dataset_features()
print("Loading raw windows ...")
X_raw,  y_raw,  _ = load_dataset_raw()


# ── Helper ──────────────────────────────────────────────────────
def _save_sklearn(name, pipe, X, y, path):
    print(f"\n[{name}] Fitting on full dataset ({X.shape[0]} windows) ...")
    pipe.fit(X, y)
    joblib.dump(pipe, path)
    print(f"  Saved -> {path}")


def _aug_full(X, y, factor=4):
    idx   = np.where(y == 1)[0]
    X_aug = augment_spasm_windows(X[idx], factor=factor)
    y_aug = np.ones(len(X_aug), dtype=int)
    return (np.concatenate([X, X_aug]),
            np.concatenate([y, y_aug]))


# ══════════════════════════════════════════════════════════════
#  01 – 08  sklearn models
# ══════════════════════════════════════════════════════════════
from model_01_rf       import build_pipeline as rf_pipe
from model_02_xgb      import build_pipeline as xgb_pipe, _pos_weight
from model_03_lgbm     import build_pipeline as lgb_pipe
from model_04_svm      import build_pipeline as svm_pipe
from model_05_extratrees import build_pipeline as et_pipe
from model_06_mlp      import build_pipeline as mlp_pipe
from model_07_stacking import build_pipeline as stack_pipe
from model_08_voting   import build_pipeline as vote_pipe

_save_sklearn("01 RF",       rf_pipe(),                            X_feat, y_feat, 'outputs/models/model_01_rf.pkl')
_save_sklearn("02 XGBoost",  xgb_pipe(_pos_weight(y_feat)),       X_feat, y_feat, 'outputs/models/model_02_xgb.pkl')
_save_sklearn("03 LightGBM", lgb_pipe(),                          X_feat, y_feat, 'outputs/models/model_03_lgbm.pkl')
_save_sklearn("04 SVM",      svm_pipe(),                          X_feat, y_feat, 'outputs/models/model_04_svm.pkl')
_save_sklearn("05 ExtraTrees", et_pipe(),                         X_feat, y_feat, 'outputs/models/model_05_extratrees.pkl')
_save_sklearn("06 MLP",      mlp_pipe(),                          X_feat, y_feat, 'outputs/models/model_06_mlp.pkl')
_save_sklearn("07 Stacking", stack_pipe(),                        X_feat, y_feat, 'outputs/models/model_07_stacking.pkl')
_save_sklearn("08 Voting",   vote_pipe(),                         X_feat, y_feat, 'outputs/models/model_08_voting.pkl')


# ══════════════════════════════════════════════════════════════
#  09  BiLSTM
# ══════════════════════════════════════════════════════════════
import model_09_bilstm as m09
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
torch.manual_seed(RANDOM_STATE); np.random.seed(RANDOM_STATE)

print("\n[09 BiLSTM] Training final model on full dataset ...")
raw_mu9, raw_std9 = fit_raw_scaler(X_raw)
X_raw_sc9 = apply_raw_scaler(X_raw, raw_mu9, raw_std9)
X_full, y_full = _aug_full(X_raw_sc9, y_raw, factor=4)
model = m09.BiLSTMAttention(n_channels=X_raw.shape[1]).to(DEVICE)
crit  = m09.FocalLoss(alpha=0.85, gamma=2.0)
opt   = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
loader = m09._make_loader(X_full, y_full, batch_size=32, oversample=True)
for ep in range(100):
    m09._train_epoch(model, loader, opt, crit)
    if (ep + 1) % 25 == 0:
        print(f"  Epoch {ep+1}/100")
torch.save({'state_dict': model.state_dict(),
            'n_channels': X_raw.shape[1],
            'raw_mu': raw_mu9, 'raw_std': raw_std9},
           'outputs/models/model_09_bilstm.pt')
print("  Saved -> outputs/models/model_09_bilstm.pt")


# ══════════════════════════════════════════════════════════════
#  10  1D CNN
# ══════════════════════════════════════════════════════════════
import model_10_cnn1d as m10
torch.manual_seed(RANDOM_STATE); np.random.seed(RANDOM_STATE)

print("\n[10 CNN1D] Training final model on full dataset ...")
raw_mu10, raw_std10 = fit_raw_scaler(X_raw)
X_raw_sc10 = apply_raw_scaler(X_raw, raw_mu10, raw_std10)
X_full, y_full = _aug_full(X_raw_sc10, y_raw, factor=4)
model  = m10.MultiScaleCNN(n_channels=X_raw.shape[1]).to(DEVICE)
crit   = m09.FocalLoss(alpha=0.85, gamma=2.0)
opt    = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
loader = m10._make_loader(X_full, y_full, batch_size=32, oversample=True)
for ep in range(100):
    m09._train_epoch(model, loader, opt, crit)
    if (ep + 1) % 25 == 0:
        print(f"  Epoch {ep+1}/100")
torch.save({'state_dict': model.state_dict(),
            'n_channels': X_raw.shape[1],
            'raw_mu': raw_mu10, 'raw_std': raw_std10},
           'outputs/models/model_10_cnn1d.pt')
print("  Saved -> outputs/models/model_10_cnn1d.pt")


# ══════════════════════════════════════════════════════════════
#  11  MoE  (needs scaler too)
# ══════════════════════════════════════════════════════════════
import model_11_moe as m11
torch.manual_seed(RANDOM_STATE); np.random.seed(RANDOM_STATE)

print("\n[11 MoE] Training final model on full dataset ...")
scaler  = StandardScaler()
X_sc    = scaler.fit_transform(X_feat)
in_dim  = X_sc.shape[1]

idx     = np.where(y_feat == 1)[0]
rng     = np.random.default_rng(RANDOM_STATE)
noise   = rng.normal(0, 0.01 * X_sc[idx].std(), (3 * len(idx), in_dim)).astype(np.float32)
X_extra = X_sc[idx].repeat(3, axis=0) + noise
X_full  = np.concatenate([X_sc, X_extra])
y_full  = np.concatenate([y_feat, np.ones(len(X_extra), dtype=int)])

model   = m11.MixtureOfExperts(in_dim=in_dim, n_experts=4, k=2, hidden=128).to(DEVICE)
crit    = m09.FocalLoss(alpha=0.85, gamma=2.0)
opt     = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
loader  = m11._make_loader(X_full, y_full, batch_size=64, oversample=True)
for ep in range(120):
    model.train()
    for xb, yb in loader:
        xb, yb = xb.to(DEVICE), yb.to(DEVICE)
        opt.zero_grad()
        out, gate = model(xb)
        loss = crit(out, yb) + 0.01 * model.load_balance_loss(gate)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
    if (ep + 1) % 30 == 0:
        print(f"  Epoch {ep+1}/120")
torch.save({'state_dict': model.state_dict(), 'in_dim': in_dim}, 'outputs/models/model_11_moe.pt')
joblib.dump(scaler, 'outputs/models/model_11_moe_scaler.pkl')
print("  Saved -> outputs/models/model_11_moe.pt + outputs/models/model_11_moe_scaler.pkl")


# ══════════════════════════════════════════════════════════════
#  12  EEGNet
# ══════════════════════════════════════════════════════════════
import model_12_eegnet as m12
torch.manual_seed(RANDOM_STATE); np.random.seed(RANDOM_STATE)

print("\n[12 EEGNet] Training final model on full dataset ...")
raw_mu12, raw_std12 = fit_raw_scaler(X_raw)
X_raw_sc12 = apply_raw_scaler(X_raw, raw_mu12, raw_std12)
X_full, y_full = _aug_full(X_raw_sc12, y_raw, factor=5)
n_ch, n_t = X_raw.shape[1], X_raw.shape[2]
model  = m12.EEGNet(n_channels=n_ch, n_timesteps=n_t).to(DEVICE)
crit   = m09.FocalLoss(alpha=0.85, gamma=2.0)
opt    = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
loader = m12._make_loader(X_full, y_full, batch_size=32, oversample=True)
for ep in range(100):
    m09._train_epoch(model, loader, opt, crit)
    if (ep + 1) % 25 == 0:
        print(f"  Epoch {ep+1}/100")
torch.save({'state_dict': model.state_dict(),
            'n_channels': n_ch, 'n_timesteps': n_t,
            'raw_mu': raw_mu12, 'raw_std': raw_std12},
           'outputs/models/model_12_eegnet.pt')
print("  Saved -> outputs/models/model_12_eegnet.pt")


# ══════════════════════════════════════════════════════════════
print("\n" + "=" * 50)
print("  All models saved to outputs/models/")
print("  Load examples:")
print("    sklearn:  pipe = joblib.load('outputs/models/model_01_rf.pkl')")
print("    PyTorch:  ck = torch.load('outputs/models/model_09_bilstm.pt')")
print("              model.load_state_dict(ck['state_dict'])")
print("=" * 50)
