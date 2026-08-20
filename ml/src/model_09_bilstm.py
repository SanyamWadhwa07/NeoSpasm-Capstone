"""
model_09_bilstm.py  —  Bidirectional LSTM  (PyTorch, GPU)
Input: raw EEG windows  (N × C × T) → permuted to (N × T × C) for LSTM
Architecture: 2-layer BiLSTM → Attention pooling → FC → sigmoid
Training: StratifiedGroupKFold, focal loss, data augmentation on spasm class
"""
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset, WeightedRandomSampler
from sklearn.metrics import (
    f1_score, roc_auc_score, accuracy_score, precision_score, recall_score,
    classification_report
)

from preprocessing import (
    load_dataset_raw, augment_spasm_windows, RANDOM_STATE,
    print_report, FS, make_cv, summarize_folds, fit_raw_scaler, apply_raw_scaler
)

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"[BiLSTM] Using device: {DEVICE}")

# ----------------------------------------------
# Focal Loss
# ----------------------------------------------
class FocalLoss(nn.Module):
    def __init__(self, alpha=0.75, gamma=2.0):
        super().__init__()
        self.alpha = alpha
        self.gamma = gamma

    def forward(self, logits, targets):
        bce = nn.functional.binary_cross_entropy_with_logits(logits, targets, reduction='none')
        p   = torch.sigmoid(logits)
        pt  = torch.where(targets == 1, p, 1 - p)
        at  = torch.where(targets == 1,
                          torch.tensor(self.alpha,     device=logits.device),
                          torch.tensor(1 - self.alpha, device=logits.device))
        loss = at * (1 - pt) ** self.gamma * bce
        return loss.mean()


# ----------------------------------------------
# Model
# ----------------------------------------------
class BiLSTMAttention(nn.Module):
    def __init__(self, n_channels=11, hidden=128, n_layers=2, dropout=0.4):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=n_channels,
            hidden_size=hidden,
            num_layers=n_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if n_layers > 1 else 0.0,
        )
        self.attn_w = nn.Linear(hidden * 2, 1)
        self.drop   = nn.Dropout(dropout)
        self.fc1    = nn.Linear(hidden * 2, 64)
        self.fc2    = nn.Linear(64, 1)
        self.bn     = nn.BatchNorm1d(64)

    def forward(self, x):
        # x: (B, C, T) → (B, T, C)
        x = x.permute(0, 2, 1)
        out, _ = self.lstm(x)                       # (B, T, 2H)
        attn   = torch.softmax(self.attn_w(out), dim=1)  # (B, T, 1)
        ctx    = (out * attn).sum(dim=1)            # (B, 2H)
        ctx    = self.drop(ctx)
        h      = torch.relu(self.bn(self.fc1(ctx)))
        h      = self.drop(h)
        return self.fc2(h).squeeze(1)               # (B,)


# ----------------------------------------------
# Training helpers
# ----------------------------------------------
def _make_loader(X, y, batch_size=32, oversample=False):
    X_t = torch.tensor(X, dtype=torch.float32)
    y_t = torch.tensor(y, dtype=torch.float32)
    if oversample:
        counts = np.bincount(y)
        weights = 1.0 / counts[y]
        sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)
        return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, sampler=sampler)
    return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, shuffle=False)


def _train_epoch(model, loader, opt, criterion):
    model.train()
    total = 0.0
    for xb, yb in loader:
        xb, yb = xb.to(DEVICE), yb.to(DEVICE)
        opt.zero_grad()
        loss = criterion(model(xb), yb)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        total += loss.item()
    return total / len(loader)


@torch.no_grad()
def _predict(model, X):
    model.eval()
    loader = DataLoader(TensorDataset(torch.tensor(X, dtype=torch.float32)),
                        batch_size=64, shuffle=False)
    probs = []
    for (xb,) in loader:
        xb = xb.to(DEVICE)
        probs.append(torch.sigmoid(model(xb)).cpu().numpy())
    return np.concatenate(probs)


def train_fold(X_tr, y_tr, X_val, y_val, epochs=80, lr=1e-3):
    # Augment spasm windows in training set
    spasm_idx = np.where(y_tr == 1)[0]
    X_aug = augment_spasm_windows(X_tr[spasm_idx], factor=4)
    y_aug = np.ones(len(X_aug), dtype=int)
    X_tr  = np.concatenate([X_tr, X_aug], axis=0)
    y_tr  = np.concatenate([y_tr, y_aug], axis=0)

    model     = BiLSTMAttention(n_channels=X_tr.shape[1]).to(DEVICE)
    criterion = FocalLoss(alpha=0.85, gamma=2.0)
    opt       = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loader    = _make_loader(X_tr, y_tr, batch_size=32, oversample=True)

    best_val_f1, best_state, patience, no_imp = 0.0, None, 15, 0
    for ep in range(1, epochs + 1):
        loss = _train_epoch(model, loader, opt, criterion)
        scheduler.step()
        val_prob = _predict(model, X_val)
        val_pred = (val_prob >= 0.5).astype(int)
        val_f1   = f1_score(y_val, val_pred, zero_division=0)
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_state  = {k: v.clone() for k, v in model.state_dict().items()}
            no_imp      = 0
        else:
            no_imp += 1
        if no_imp >= patience:
            break
        if ep % 20 == 0:
            print(f"    Epoch {ep:3d}  loss={loss:.4f}  val_F1={val_f1:.4f}")

    if best_state:
        model.load_state_dict(best_state)
    return model


# ----------------------------------------------
# Cross-validation
# ----------------------------------------------
def run_cv(X, y, groups, n_splits=5):
    """StratifiedGroupKFold CV. Raw windows are scaled per-channel using
    ONLY the training fold's mean/std (fit_raw_scaler), never the val fold —
    this keeps amplitude information (unlike the old per-window z-score)
    without leaking test-fold statistics into training."""
    cv = make_cv(n_splits)
    fold_rows = []

    for fold, (tr_idx, val_idx) in enumerate(cv.split(X, y, groups), start=1):
        print(f"\n  -- Fold {fold}/{n_splits} --")
        mu, std = fit_raw_scaler(X, tr_idx)
        X_tr, X_val = apply_raw_scaler(X[tr_idx], mu, std), apply_raw_scaler(X[val_idx], mu, std)
        y_tr, y_val = y[tr_idx], y[val_idx]

        model    = train_fold(X_tr, y_tr, X_val, y_val)
        val_prob = _predict(model, X_val)
        val_pred = (val_prob >= 0.5).astype(int)

        n_pos = int(y_val.sum())
        fold_rows.append(dict(
            fold=fold, n_test=int(len(val_idx)), n_pos_test=n_pos,
            acc=float(accuracy_score(y_val, val_pred)),
            prec=float(precision_score(y_val, val_pred, zero_division=0)),
            rec=float(recall_score(y_val, val_pred, zero_division=0)),
            f1=float(f1_score(y_val, val_pred, zero_division=0)),
            roc=float(roc_auc_score(y_val, val_prob)) if n_pos > 0 else float('nan'),
        ))

    return summarize_folds(fold_rows, n_splits, label="BiLSTM CV Results")


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 09 — BiLSTM + Attention  (PyTorch GPU)")
    print("=" * 60)

    torch.manual_seed(RANDOM_STATE)
    np.random.seed(RANDOM_STATE)

    X, y, groups = load_dataset_raw()
    scores = run_cv(X, y, groups)

    # Final model trained on all data (deployment artefact — global scaler is
    # fine here since there's no held-out fold left to leak into)
    print("\n  Training final model on full dataset ...")
    raw_mu, raw_std = fit_raw_scaler(X)
    X_scaled = apply_raw_scaler(X, raw_mu, raw_std)
    spasm_idx = np.where(y == 1)[0]
    X_aug = augment_spasm_windows(X_scaled[spasm_idx], factor=4)
    y_aug = np.ones(len(X_aug), dtype=int)
    X_full = np.concatenate([X_scaled, X_aug], axis=0)
    y_full = np.concatenate([y, y_aug], axis=0)

    final_model = BiLSTMAttention(n_channels=X.shape[1]).to(DEVICE)
    criterion   = FocalLoss(alpha=0.85, gamma=2.0)
    opt         = optim.AdamW(final_model.parameters(), lr=1e-3, weight_decay=1e-4)
    loader      = _make_loader(X_full, y_full, batch_size=32, oversample=True)
    for _ in range(100):
        _train_epoch(final_model, loader, opt, criterion)

    y_prob = _predict(final_model, X_scaled)
    y_pred = (y_prob >= 0.5).astype(int)
    print_report(y, y_pred, y_prob, label="BiLSTM (in-sample, original data)")
    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
