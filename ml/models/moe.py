import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from sklearn.preprocessing import StandardScaler

from config import CONFIG, model_params
from models.torch_common import (
    DEEP_LEARNING, adamw, cosine_annealing, cross_validate_folds, focal_loss, make_balanced_loader, predict,
    torch_device, train_epoch, train_with_early_stopping,
)

PARAMS = model_params("moe")
TRAINING = PARAMS["training"]


class Expert(nn.Module):
    def __init__(self, in_dim, hidden, expert_hidden, dropout):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.LayerNorm(hidden),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, expert_hidden),
            nn.LayerNorm(expert_hidden),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(expert_hidden, 1),
        )

    def forward(self, x):
        return self.net(x)


class SparseGate(nn.Module):
    def __init__(self, in_dim, n_experts, k, noise_std):
        super().__init__()
        self.k = k
        self.noise_std = noise_std
        self.w_gate = nn.Linear(in_dim, n_experts, bias=False)
        self.w_noise = nn.Linear(in_dim, n_experts, bias=False)

    def forward(self, x):
        logits = self.w_gate(x)
        if self.training and self.noise_std > 0:
            logits = logits + torch.randn_like(logits) * F.softplus(self.w_noise(x)) * self.noise_std
        top_vals, top_idx = logits.topk(self.k, dim=-1)
        sparse = torch.full_like(logits, float("-inf")).scatter(1, top_idx, top_vals)
        return F.softmax(sparse, dim=-1), logits


class MixtureOfExperts(nn.Module):
    def __init__(self, in_dim, n_experts, k, hidden, expert_hidden, dropout, gate_noise_std):
        super().__init__()
        self.experts = nn.ModuleList([Expert(in_dim, hidden, expert_hidden, dropout) for _ in range(n_experts)])
        self.gate = SparseGate(in_dim, n_experts, k, gate_noise_std)
        self.n_exp = n_experts

    def forward(self, x):
        gate_weights, gate_logits = self.gate(x)
        expert_out = torch.cat([expert(x) for expert in self.experts], dim=1)
        return (gate_weights * expert_out).sum(dim=1), gate_logits

    def load_balance_loss(self, gate_logits):
        mean_probs = F.softmax(gate_logits, dim=-1).mean(dim=0)
        return F.mse_loss(mean_probs, torch.full_like(mean_probs, 1.0 / self.n_exp))


def build_model(input_shape):
    return MixtureOfExperts(input_shape[0], **PARAMS["architecture"])


def balanced_moe_loss(criterion):
    def batch_loss(model, xb, yb):
        out, gate_logits = model(xb)
        return criterion(out, yb) + TRAINING["load_balance_weight"] * model.load_balance_loss(gate_logits)
    return batch_loss


def with_noisy_spasm_copies(X, y):
    spasm_idx = np.where(y == 1)[0]
    copies = TRAINING["spasm_copies"]
    rng = np.random.default_rng(CONFIG["random_state"])
    noise = rng.normal(0, TRAINING["copy_noise_std_fraction"] * X[spasm_idx].std(),
                       (copies * len(spasm_idx), X.shape[1])).astype(np.float32)
    X_extra = X[spasm_idx].repeat(copies, axis=0) + noise
    return np.concatenate([X, X_extra], axis=0), np.concatenate([y, np.ones(len(X_extra), dtype=int)], axis=0)


def scale_feature_fold(X, train_idx, val_idx):
    scaler = StandardScaler()
    return scaler.fit_transform(X[train_idx]), scaler.transform(X[val_idx])


def train_fold(X_train, y_train, X_val, y_val):
    device = torch_device()
    X_train, y_train = with_noisy_spasm_copies(X_train, y_train)
    model = build_model(X_train.shape[1:]).to(device)
    criterion = focal_loss()
    optimizer = adamw(model)
    scheduler = cosine_annealing(TRAINING)(optimizer)
    loader = make_balanced_loader(X_train, y_train, TRAINING["batch_size"])
    return train_with_early_stopping(model, loader, optimizer, scheduler, balanced_moe_loss(criterion),
                                     X_val, y_val, TRAINING, device)


def cross_validate(X, y, groups, label):
    return cross_validate_folds(X, y, groups, scale_feature_fold, train_fold, TRAINING["predict_batch_size"], label)


def train_final(X, y):
    device = torch_device()
    scaler = StandardScaler()
    X_full, y_full = with_noisy_spasm_copies(scaler.fit_transform(X), y)
    model = build_model(X.shape[1:]).to(device)
    optimizer = adamw(model)
    loader = make_balanced_loader(X_full, y_full, TRAINING["batch_size"])
    batch_loss = balanced_moe_loss(focal_loss())
    for _ in range(TRAINING["final_epochs"]):
        train_epoch(model, loader, optimizer, batch_loss, device)
    return {"state_dict": model.state_dict(), "input_shape": tuple(X.shape[1:]), "scaler": scaler}


def predict_saved(checkpoint, X):
    device = torch_device()
    model = build_model(checkpoint["input_shape"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    X_scaled = checkpoint["scaler"].transform(X).astype(np.float32)
    return predict(model, X_scaled, DEEP_LEARNING["saved_model_batch_size"], device)
