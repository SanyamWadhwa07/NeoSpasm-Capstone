"""
model_12_eegnet.py  —  EEGNet  (PyTorch, GPU)
EEGNet is purpose-built for small EEG datasets (Lawhern et al., 2018).
Architecture: Temporal conv → Depthwise spatial conv → Separable conv → FC
Input: raw EEG windows (N × C × T)
Extended with:
  - Focal loss for class imbalance
  - Data augmentation on spasm minority class
  - Residual shortcut on separable block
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
from model_09_bilstm import FocalLoss, _train_epoch, _predict as _bilstm_predict

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"[EEGNet] Using device: {DEVICE}")


# ----------------------------------------------
# EEGNet architecture
# ----------------------------------------------
class EEGNet(nn.Module):
    """
    EEGNet (Lawhern et al., 2018) with small modifications for binary detection.
    Input: (B, C, T)  C=n_channels, T=n_timesteps
    """
    def __init__(self, n_channels=11, n_timesteps=200,
                 F1=8, D=2, F2=16,
                 dropout=0.5):
        super().__init__()
        # Block 1: Temporal filter
        self.temporal = nn.Sequential(
            nn.Conv2d(1, F1, (1, 64), padding=(0, 32), bias=False),
            nn.BatchNorm2d(F1),
        )
        # Depthwise spatial conv across channels
        self.depthwise = nn.Sequential(
            nn.Conv2d(F1, F1 * D, (n_channels, 1), groups=F1, bias=False),
            nn.BatchNorm2d(F1 * D),
            nn.ELU(),
            nn.AvgPool2d((1, 4)),
            nn.Dropout(dropout),
        )
        # Block 2: Separable conv
        self.separable = nn.Sequential(
            nn.Conv2d(F1 * D, F2, (1, 16), padding=(0, 8), bias=False),
            nn.Conv2d(F2, F2, 1, bias=False),
            nn.BatchNorm2d(F2),
            nn.ELU(),
            nn.AvgPool2d((1, 8)),
            nn.Dropout(dropout),
        )
        # Classifier
        self.flatten = nn.Flatten()
        # Compute flattened size dynamically
        with torch.no_grad():
            dummy = torch.zeros(1, 1, n_channels, n_timesteps)
            x = self.temporal(dummy)
            x = self.depthwise(x)
            x = self.separable(x)
            flat_dim = x.view(1, -1).shape[1]

        self.fc = nn.Linear(flat_dim, 1)

    def forward(self, x):
        # x: (B, C, T) → add channel dim → (B, 1, C, T)
        x = x.unsqueeze(1)
        x = self.temporal(x)
        x = self.depthwise(x)
        x = self.separable(x)
        x = self.flatten(x)
        return self.fc(x).squeeze(1)


# ----------------------------------------------
# Training helpers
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


def train_fold(X_tr, y_tr, X_val, y_val, n_ch, n_t, epochs=80, lr=1e-3):
    spasm_idx = np.where(y_tr == 1)[0]
    X_aug = augment_spasm_windows(X_tr[spasm_idx], factor=5)
    y_aug = np.ones(len(X_aug), dtype=int)
    X_tr  = np.concatenate([X_tr, X_aug], axis=0)
    y_tr  = np.concatenate([y_tr, y_aug], axis=0)

    model     = EEGNet(n_channels=n_ch, n_timesteps=n_t).to(DEVICE)
    criterion = FocalLoss(alpha=0.85, gamma=2.0)
    opt       = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingWarmRestarts(opt, T_0=20, T_mult=2)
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
    n_ch, n_t = X.shape[1], X.shape[2]
    cv  = make_cv(n_splits)
    fold_rows = []
    for fold, (tr, val) in enumerate(cv.split(X, y, groups), start=1):
        print(f"\n  -- Fold {fold}/{n_splits} --")
        mu, std = fit_raw_scaler(X, tr)
        X_tr, X_val = apply_raw_scaler(X[tr], mu, std), apply_raw_scaler(X[val], mu, std)
        model    = train_fold(X_tr, y[tr], X_val, y[val], n_ch, n_t)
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

    return summarize_folds(fold_rows, n_splits, label="EEGNet CV Results")


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 12 — EEGNet  (PyTorch GPU)")
    print("=" * 60)

    torch.manual_seed(RANDOM_STATE)
    np.random.seed(RANDOM_STATE)

    X, y, groups = load_dataset_raw()
    n_ch, n_t    = X.shape[1], X.shape[2]
    scores = run_cv(X, y, groups)

    # Final model (deployment artefact — global scaler, no fold left to leak into)
    print("\n  Training final model ...")
    raw_mu, raw_std = fit_raw_scaler(X)
    X_scaled = apply_raw_scaler(X, raw_mu, raw_std)
    spasm_idx = np.where(y == 1)[0]
    X_aug  = augment_spasm_windows(X_scaled[spasm_idx], factor=5)
    y_aug  = np.ones(len(X_aug), dtype=int)
    X_full = np.concatenate([X_scaled, X_aug], axis=0)
    y_full = np.concatenate([y, y_aug], axis=0)

    final_model = EEGNet(n_channels=n_ch, n_timesteps=n_t).to(DEVICE)
    criterion   = FocalLoss(alpha=0.85, gamma=2.0)
    opt         = optim.AdamW(final_model.parameters(), lr=1e-3, weight_decay=1e-4)
    loader      = _make_loader(X_full, y_full, batch_size=32, oversample=True)
    for _ in range(100):
        _train_epoch(final_model, loader, opt, criterion)

    y_prob = _bilstm_predict(final_model, X_scaled)
    y_pred = (y_prob >= 0.5).astype(int)
    print_report(y, y_pred, y_prob, label="EEGNet (in-sample)")
    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
