import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset, WeightedRandomSampler
from sklearn.metrics import f1_score

from config import CONFIG
from eeg.windows import apply_raw_scaler, fit_raw_scaler, with_augmented_spasms
from evaluation.cv import fold_metrics, make_cv, predict_labels, summarize_folds

DEEP_LEARNING = CONFIG["deep_learning"]


def accelerator(library):
    return CONFIG["compute"][library] if torch.cuda.is_available() else CONFIG["compute"]["cpu"]


def torch_device():
    return torch.device(accelerator("torch"))


def seed_everything():
    torch.manual_seed(CONFIG["random_state"])
    np.random.seed(CONFIG["random_state"])


class FocalLoss(nn.Module):
    def __init__(self, alpha, gamma):
        super().__init__()
        self.alpha = alpha
        self.gamma = gamma

    def forward(self, logits, targets):
        bce = nn.functional.binary_cross_entropy_with_logits(logits, targets, reduction="none")
        p = torch.sigmoid(logits)
        pt = torch.where(targets == 1, p, 1 - p)
        at = torch.where(targets == 1,
                         torch.tensor(self.alpha, device=logits.device),
                         torch.tensor(1 - self.alpha, device=logits.device))
        return (at * (1 - pt) ** self.gamma * bce).mean()


def focal_loss():
    return FocalLoss(**DEEP_LEARNING["focal_loss"])


def logits_loss(criterion):
    return lambda model, xb, yb: criterion(model(xb), yb)


def adamw(model):
    return torch.optim.AdamW(model.parameters(), **DEEP_LEARNING["optimizer"])


def cosine_annealing(training):
    return lambda optimizer: torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=training["cv_epochs"])


def make_balanced_loader(X, y, batch_size):
    weights = 1.0 / np.bincount(y)[y]
    sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)
    dataset = TensorDataset(torch.tensor(X, dtype=torch.float32), torch.tensor(y, dtype=torch.float32))
    return DataLoader(dataset, batch_size=batch_size, sampler=sampler)


def train_epoch(model, loader, optimizer, batch_loss, device):
    model.train()
    total = 0.0
    for xb, yb in loader:
        xb, yb = xb.to(device), yb.to(device)
        optimizer.zero_grad()
        loss = batch_loss(model, xb, yb)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), DEEP_LEARNING["grad_clip_norm"])
        optimizer.step()
        total += loss.item()
    return total / len(loader)


@torch.no_grad()
def predict(model, X, batch_size, device):
    model.eval()
    loader = DataLoader(TensorDataset(torch.tensor(X, dtype=torch.float32)), batch_size=batch_size, shuffle=False)
    probs = []
    for (xb,) in loader:
        output = model(xb.to(device))
        logits = output[0] if isinstance(output, tuple) else output
        probs.append(torch.sigmoid(logits).cpu().numpy())
    return np.concatenate(probs)


def train_with_early_stopping(model, loader, optimizer, scheduler, batch_loss, X_val, y_val, training, device):
    best_f1, best_state, epochs_without_improvement = 0.0, None, 0
    for epoch in range(1, training["cv_epochs"] + 1):
        loss = train_epoch(model, loader, optimizer, batch_loss, device)
        scheduler.step()
        val_pred = predict_labels(predict(model, X_val, training["predict_batch_size"], device))
        val_f1 = f1_score(y_val, val_pred, zero_division=0)
        if val_f1 > best_f1:
            best_f1 = val_f1
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
        if epochs_without_improvement >= training["patience"]:
            break
        if epoch % training["log_every"] == 0:
            print(f"    Epoch {epoch:3d}  loss={loss:.4f}  val_F1={val_f1:.4f}")
    if best_state is not None:
        model.load_state_dict(best_state)
    return model


def cross_validate_folds(X, y, groups, scale_fold, train_fold, predict_batch_size, label):
    device = torch_device()
    fold_rows = []
    for fold, (train_idx, val_idx) in enumerate(make_cv().split(X, y, groups), start=1):
        print(f"\n  -- Fold {fold}/{CONFIG['cv']['n_splits']} --")
        X_train, X_val = scale_fold(X, train_idx, val_idx)
        model = train_fold(X_train, y[train_idx], X_val, y[val_idx])
        fold_rows.append(fold_metrics(fold, y[val_idx], predict(model, X_val, predict_batch_size, device)))
    return summarize_folds(fold_rows, label)


def scale_raw_fold(X, train_idx, val_idx):
    mu, std = fit_raw_scaler(X, train_idx)
    return apply_raw_scaler(X[train_idx], mu, std), apply_raw_scaler(X[val_idx], mu, std)


def train_raw_fold(build_model, make_scheduler, training, X_train, y_train, X_val, y_val):
    device = torch_device()
    X_train, y_train = with_augmented_spasms(X_train, y_train, training["augmentation_factor"])
    model = build_model(X_train.shape[1:]).to(device)
    criterion = focal_loss()
    optimizer = adamw(model)
    scheduler = make_scheduler(optimizer)
    loader = make_balanced_loader(X_train, y_train, training["batch_size"])
    return train_with_early_stopping(model, loader, optimizer, scheduler, logits_loss(criterion),
                                     X_val, y_val, training, device)


def cross_validate_raw(X, y, groups, build_model, make_scheduler, training, label):
    def train_fold(X_train, y_train, X_val, y_val):
        return train_raw_fold(build_model, make_scheduler, training, X_train, y_train, X_val, y_val)

    return cross_validate_folds(X, y, groups, scale_raw_fold, train_fold, training["predict_batch_size"], label)


def train_final_raw(build_model, training, X, y):
    device = torch_device()
    raw_mu, raw_std = fit_raw_scaler(X)
    X_full, y_full = with_augmented_spasms(apply_raw_scaler(X, raw_mu, raw_std), y, training["augmentation_factor"])
    model = build_model(X.shape[1:]).to(device)
    optimizer = adamw(model)
    loader = make_balanced_loader(X_full, y_full, training["batch_size"])
    batch_loss = logits_loss(focal_loss())
    for _ in range(training["final_epochs"]):
        train_epoch(model, loader, optimizer, batch_loss, device)
    return {"state_dict": model.state_dict(), "input_shape": tuple(X.shape[1:]), "raw_mu": raw_mu, "raw_std": raw_std}


def predict_saved_raw(build_model, checkpoint, X):
    device = torch_device()
    model = build_model(checkpoint["input_shape"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    X_scaled = apply_raw_scaler(X, checkpoint["raw_mu"], checkpoint["raw_std"])
    return predict(model, X_scaled, DEEP_LEARNING["saved_model_batch_size"], device)
