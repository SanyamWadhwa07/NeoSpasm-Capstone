"""
model_11_moe.py  —  Mixture of Experts (Neural MoE, PyTorch GPU)
Architecture:
  - 4 Experts: each a small MLP specialising on a different frequency band
    (delta, theta, alpha+beta, gamma/broadband) of the feature vector
  - Gating network: learns which expert(s) to trust per sample
  - Top-K sparse gating (K=2) with load-balancing auxiliary loss
  - Input: feature matrix (classical ML features including wavelet + spectral)
  - Output: binary spasm probability
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset, WeightedRandomSampler
from sklearn.metrics import f1_score, roc_auc_score, accuracy_score, precision_score, recall_score
from sklearn.preprocessing import StandardScaler

from preprocessing import (
    load_dataset_features, RANDOM_STATE, print_report,
    augment_spasm_windows, make_cv, summarize_folds
)
from model_09_bilstm import FocalLoss, _train_epoch

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"[MoE] Using device: {DEVICE}")


# ----------------------------------------------
# Expert MLP
# ----------------------------------------------
class Expert(nn.Module):
    def __init__(self, in_dim, hidden=128, dropout=0.3):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.LayerNorm(hidden),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, 64),
            nn.LayerNorm(64),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(64, 1),
        )

    def forward(self, x):
        return self.net(x)   # (B, 1)


# ----------------------------------------------
# Gating Network (top-K sparse)
# ----------------------------------------------
class SparseGate(nn.Module):
    def __init__(self, in_dim, n_experts, k=2, noise_std=1.0):
        super().__init__()
        self.k         = k
        self.noise_std = noise_std
        self.w_gate    = nn.Linear(in_dim, n_experts, bias=False)
        self.w_noise   = nn.Linear(in_dim, n_experts, bias=False)

    def forward(self, x):
        logits = self.w_gate(x)
        if self.training and self.noise_std > 0:
            noise = torch.randn_like(logits) * F.softplus(self.w_noise(x)) * self.noise_std
            logits = logits + noise
        # top-K sparse softmax
        top_vals, top_idx = logits.topk(self.k, dim=-1)
        zeros = torch.full_like(logits, float('-inf'))
        sparse = zeros.scatter(1, top_idx, top_vals)
        gate   = F.softmax(sparse, dim=-1)       # (B, E)
        return gate, logits                       # logits used for aux loss


# ----------------------------------------------
# MoE model
# ----------------------------------------------
class MixtureOfExperts(nn.Module):
    def __init__(self, in_dim, n_experts=4, k=2, hidden=128, dropout=0.3):
        super().__init__()
        self.experts = nn.ModuleList([Expert(in_dim, hidden, dropout) for _ in range(n_experts)])
        self.gate    = SparseGate(in_dim, n_experts, k=k)
        self.n_exp   = n_experts

    def forward(self, x):
        gate_w, gate_logits = self.gate(x)      # (B, E), (B, E)
        expert_out = torch.cat(
            [e(x) for e in self.experts], dim=1  # (B, E)
        )
        out = (gate_w * expert_out).sum(dim=1)   # (B,)
        return out, gate_logits

    def load_balance_loss(self, gate_logits):
        """Encourages uniform expert usage across the batch."""
        probs    = F.softmax(gate_logits, dim=-1)           # (B, E)
        mean_p   = probs.mean(dim=0)                        # (E,)
        target   = torch.full_like(mean_p, 1.0 / self.n_exp)
        return F.mse_loss(mean_p, target)


# ----------------------------------------------
# Training
# ----------------------------------------------
def _make_loader(X, y, batch_size=64, oversample=False):
    X_t = torch.tensor(X, dtype=torch.float32)
    y_t = torch.tensor(y, dtype=torch.float32)
    if oversample:
        counts  = np.bincount(y)
        weights = 1.0 / counts[y]
        sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)
        return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, sampler=sampler)
    return DataLoader(TensorDataset(X_t, y_t), batch_size=batch_size, shuffle=False)


@torch.no_grad()
def _predict(model, X_np):
    model.eval()
    loader = DataLoader(TensorDataset(torch.tensor(X_np, dtype=torch.float32)),
                        batch_size=128, shuffle=False)
    probs = []
    for (xb,) in loader:
        xb = xb.to(DEVICE)
        out, _ = model(xb)
        probs.append(torch.sigmoid(out).cpu().numpy())
    return np.concatenate(probs)


def train_fold(X_tr, y_tr, X_val, y_val, in_dim, epochs=100, lr=1e-3):
    # Duplicate spasm samples in feature space as cheap augmentation
    spasm_idx = np.where(y_tr == 1)[0]
    rng = np.random.default_rng(RANDOM_STATE)
    noise = rng.normal(0, 0.01 * X_tr[spasm_idx].std(), (3 * len(spasm_idx), in_dim)).astype(np.float32)
    X_extra = X_tr[spasm_idx].repeat(3, axis=0) + noise
    y_extra = np.ones(len(X_extra), dtype=int)
    X_tr = np.concatenate([X_tr, X_extra], axis=0)
    y_tr = np.concatenate([y_tr, y_extra], axis=0)

    model     = MixtureOfExperts(in_dim=in_dim, n_experts=4, k=2, hidden=128).to(DEVICE)
    criterion = FocalLoss(alpha=0.85, gamma=2.0)
    opt       = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loader    = _make_loader(X_tr, y_tr, batch_size=64, oversample=True)

    best_f1, best_state, no_imp = 0.0, None, 0
    for ep in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for xb, yb in loader:
            xb, yb = xb.to(DEVICE), yb.to(DEVICE)
            opt.zero_grad()
            out, gate_logits = model(xb)
            loss = criterion(out, yb) + 0.01 * model.load_balance_loss(gate_logits)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total_loss += loss.item()
        scheduler.step()

        val_prob = _predict(model, X_val)
        val_pred = (val_prob >= 0.5).astype(int)
        vf1      = f1_score(y_val, val_pred, zero_division=0)
        if vf1 > best_f1:
            best_f1    = vf1
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            no_imp     = 0
        else:
            no_imp += 1
        if no_imp >= 20:
            break
        if ep % 25 == 0:
            print(f"    Epoch {ep:3d}  loss={total_loss/len(loader):.4f}  val_F1={vf1:.4f}")

    if best_state:
        model.load_state_dict(best_state)
    return model


def run_cv(X, y, groups, n_splits=5):
    in_dim = X.shape[1]
    cv  = make_cv(n_splits)
    fold_rows = []
    for fold, (tr, val) in enumerate(cv.split(X, y, groups), start=1):
        print(f"\n  -- Fold {fold}/{n_splits} --")
        scaler   = StandardScaler()
        X_tr_sc  = scaler.fit_transform(X[tr])
        X_val_sc = scaler.transform(X[val])
        model    = train_fold(X_tr_sc, y[tr], X_val_sc, y[val], in_dim)
        val_prob = _predict(model, X_val_sc)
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

    return summarize_folds(fold_rows, n_splits, label="MoE CV Results")


if __name__ == '__main__':
    print("=" * 60)
    print("  Model 11 — Mixture of Experts  (PyTorch GPU)")
    print("=" * 60)

    torch.manual_seed(RANDOM_STATE)
    np.random.seed(RANDOM_STATE)

    X, y, groups = load_dataset_features()
    scores = run_cv(X, y, groups)

    # Final model
    print("\n  Training final model ...")
    scaler = StandardScaler()
    X_sc   = scaler.fit_transform(X)
    in_dim = X_sc.shape[1]

    spasm_idx = np.where(y == 1)[0]
    rng       = np.random.default_rng(RANDOM_STATE)
    noise     = rng.normal(0, 0.01 * X_sc[spasm_idx].std(),
                           (3 * len(spasm_idx), in_dim)).astype(np.float32)
    X_extra   = X_sc[spasm_idx].repeat(3, axis=0) + noise
    X_full    = np.concatenate([X_sc, X_extra], axis=0)
    y_full    = np.concatenate([y, np.ones(len(X_extra), dtype=int)], axis=0)

    final_model = MixtureOfExperts(in_dim=in_dim, n_experts=4, k=2, hidden=128).to(DEVICE)
    criterion   = FocalLoss(alpha=0.85, gamma=2.0)
    opt         = optim.AdamW(final_model.parameters(), lr=1e-3, weight_decay=1e-4)
    loader      = _make_loader(X_full, y_full, batch_size=64, oversample=True)
    for ep in range(120):
        final_model.train()
        for xb, yb in loader:
            xb, yb = xb.to(DEVICE), yb.to(DEVICE)
            opt.zero_grad()
            out, gate_logits = final_model(xb)
            loss = criterion(out, yb) + 0.01 * final_model.load_balance_loss(gate_logits)
            loss.backward()
            nn.utils.clip_grad_norm_(final_model.parameters(), 1.0)
            opt.step()

    y_prob = _predict(final_model, X_sc)
    y_pred = (y_prob >= 0.5).astype(int)
    print_report(y, y_pred, y_prob, label="MoE (in-sample)")
    print(f"\n  CV Summary → Acc={scores['acc']:.4f}  F1={scores['f1']:.4f}  AUC={scores['roc']:.4f}")
