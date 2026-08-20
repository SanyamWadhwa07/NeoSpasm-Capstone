"""
model_10_cnn1d.py  —  1D Temporal CNN  (PyTorch, GPU)
Multi-scale temporal convolutions + channel-wise attention + focal loss.
Input: raw EEG windows (N × C × T)
Architecture: Inception-style multi-scale conv → SE attention → global pool → FC
"""
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset, WeightedRandomSampler
from sklearn.metrics import f1_score, roc_auc_score, accuracy_score, precision_score, recall_score

from preprocessing import (
    load_dataset_raw, augment_spasm_windows, RANDOM_STATE, print_report,
    make_cv, summarize_folds, fit_raw_scaler, apply_raw_scaler
)
from model_09_bilstm import FocalLoss, _predict as _bilstm_predict, _train_epoch

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"[CNN1D] Using device: {DEVICE}")


# ----------------------------------------------
# Squeeze-and-Excitation channel attention
# ----------------------------------------------
class SEBlock(nn.Module):
    def __init__(self, channels, reduction=4):
        super().__init__()
        self.fc = nn.Sequential(
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Linear(channels, channels // reduction),
            nn.ReLU(),
            nn.Linear(channels // reduction, channels),
            nn.Sigmoid(),
        )

    def forward(self, x):
        w = self.fc(x).unsqueeze(-1)   # (B, C, 1)
        return x * w


# ----------------------------------------------
# Multi-scale convolution block
# ----------------------------------------------
class MultiScaleConv(nn.Module):
    """Parallel convolutions at kernel sizes 3, 7, 15, 31 → concatenate."""
    def __init__(self, in_ch, out_ch):
        super().__init__()
        per = out_ch // 4
        self.branches = nn.ModuleList([
            nn.Sequential(
                nn.Conv1d(in_ch, per, k, padding=k // 2, bias=False),
                nn.BatchNorm1d(per), nn.GELU()
            ) for k in [3, 7, 15, 31]
        ])
        self.residual = nn.Conv1d(in_ch, out_ch, 1, bias=False) if in_ch != out_ch else nn.Identity()

    def forward(self, x):
        out = torch.cat([b(x) for b in self.branches], dim=1)
        return out + self.residual(x)


# ----------------------------------------------
# Full CNN model
# ----------------------------------------------
class MultiScaleCNN(nn.Module):
    def __init__(self, n_channels=11, dropout=0.4):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv1d(n_channels, 64, kernel_size=7, padding=3, bias=False),
            nn.BatchNorm1d(64), nn.GELU(),
        )
        self.block1 = nn.Sequential(MultiScaleConv(64, 128), SEBlock(128))
        self.pool1  = nn.AvgPool1d(2)
        self.block2 = nn.Sequential(MultiScaleConv(128, 256), SEBlock(256))
        self.pool2  = nn.AvgPool1d(2)
        self.block3 = nn.Sequential(MultiScaleConv(256, 256), SEBlock(256))
        self.global_pool = nn.AdaptiveAvgPool1d(1)
        self.drop   = nn.Dropout(dropout)
        self.fc1    = nn.Linear(256, 64)
        self.fc2    = nn.Linear(64, 1)
        self.bn     = nn.BatchNorm1d(64)

    def forward(self, x):
        x = self.stem(x)
        x = self.pool1(self.block1(x))
        x = self.pool2(self.block2(x))
        x = self.block3(x)
        x = self.global_pool(x).squeeze(-1)
        x = self.drop(x)
        x = torch.relu(self.bn(self.fc1(x)))
        x = self.drop(x)
        return self.fc2(x).squeeze(1)


# ----------------------------------------------
# Training helpers (reuse predict from bilstm)
# ----------------------------------------------
def _make_loader(X, y, batch_size=32, oversample=False):
    X_t = torch.tensor(X, dtype=torch.float32)
    y_t = torch.tensor(y, dtype=torch.float32)
    if oversample:
        counts  = np.bincount(y)
        weights = 1.0 / counts[y]
        sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)
        return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, sampler=sampler)
    return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, shuffle=False)


def train_fold(X_tr, y_tr, X_val, y_val, epochs=80, lr=1e-3):
    spasm_idx = np.where(y_tr == 1)[0]
    X_aug = augment_spasm_windows(X_tr[spasm_idx], factor=4)
    y_aug = np.ones(len(X_aug), dtype=int)
    X_tr  = np.concatenate([X_tr, X_aug], axis=0)
    y_tr  = np.concatenate([y_tr, y_aug], axis=0)

    model     = MultiScaleCNN(n_channels=X_tr.shape[1]).to(DEVICE)
    criterion = FocalLoss(alpha=0.85, gamma=2.0)
    opt       = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loader    = _make_loader(X_tr, y_tr, batch_size=32, oversample=True)

    best_f1, best_state, no_imp = 0.0, None, 0
    for ep in range(1, epochs + 1):
        loss = _train_epoch(model, loader, opt, criterion)
        scheduler.step()
        val_prob = _bilstm_predict(model, X_val)
        val_pred = (val_prob >= 0.5).astype(int)
        vf1      = f1_score(y_val, val_pred, zero_division=0)
        if vf1 > best_f1:
            best_f1    = vf1
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            no_imp     = 0
        else:
            no_imp += 1
        if no_imp >= 15:
            break
        if ep % 20 == 0:
            print(f"    Epoch {ep:3d}  loss={loss:.4f}  val_F1={vf1:.4f}")

    if best_state:
        model.load_state_dict(best_state)
    return model


def run_cv(X, y, groups, n_splits=5):
    """StratifiedGroupKFold CV with fold-safe per-channel raw scaling (see
    model_09_bilstm.run_cv for rationale)."""
    cv  = make_cv(n_splits)
    fold_rows = []
    for fold, (tr, val) in enumerate(cv.split(X, y, groups), start=1):
        print(f"\n  -- Fold {fold}/{n_splits} --")
        mu, std = fit_raw_scaler(X, tr)
        X_tr, X_val = apply_raw_scaler(X[tr], mu, std), apply_raw_scaler(X[val], mu, std)
        model    = train_fold(X_tr, y[tr], X_val, y[val])
        val_prob = _bilstm_predict(model, X_val)
        val_pred = (val_prob >= 0.5).astype(int)
        n_pos = int(y[val].sum())
        fold_rows.append(dict(
            fold=fold, n_test=int(len(val)), n_pos_test=n_pos,
            acc=float(accuracy_score(y[val], val_pred)),
            prec=float(precision_score(y[val], val_pred, zero_division=0)),
            rec=float(recall_score(y[val], val_pred, zero_division=0)),
            f1=float(f1_score(y[val], val_pred, zero_division=0)),
            roc=float(roc_auc_score(y[val], val_prob)) if n_pos > 0 else float('nan'),
        ))

    return summarize_folds(fold_rows, n_splits, label="1D CNN CV Results")


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 10 — Multi-Scale 1D CNN  (PyTorch GPU)")
    print("=" * 60)

    torch.manual_seed(RANDOM_STATE)
    np.random.seed(RANDOM_STATE)

    X, y, groups = load_dataset_raw()
    scores = run_cv(X, y, groups)

    # Final model (deployment artefact — global scaler, no fold left to leak into)
    print("\n  Training final model on full dataset ...")
    raw_mu, raw_std = fit_raw_scaler(X)
    X_scaled = apply_raw_scaler(X, raw_mu, raw_std)
    spasm_idx = np.where(y == 1)[0]
    X_aug  = augment_spasm_windows(X_scaled[spasm_idx], factor=4)
    y_aug  = np.ones(len(X_aug), dtype=int)
    X_full = np.concatenate([X_scaled, X_aug], axis=0)
    y_full = np.concatenate([y, y_aug], axis=0)

    final_model = MultiScaleCNN(n_channels=X.shape[1]).to(DEVICE)
    criterion   = FocalLoss(alpha=0.85, gamma=2.0)
    opt         = optim.AdamW(final_model.parameters(), lr=1e-3, weight_decay=1e-4)
    loader      = _make_loader(X_full, y_full, batch_size=32, oversample=True)
    for _ in range(100):
        _train_epoch(final_model, loader, opt, criterion)

    y_prob = _bilstm_predict(final_model, X_scaled)
    y_pred = (y_prob >= 0.5).astype(int)
    print_report(y, y_pred, y_prob, label="1D CNN (in-sample)")
    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
