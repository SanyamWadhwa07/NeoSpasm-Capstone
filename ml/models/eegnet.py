import torch
from torch import nn

from config import model_params
from models.torch_common import cross_validate_raw, predict_saved_raw, train_final_raw

PARAMS = model_params("eegnet")
TRAINING = PARAMS["training"]


class EEGNet(nn.Module):
    def __init__(self, n_channels, n_timesteps, F1, D, F2, temporal_kernel, temporal_pool,
                 separable_kernel, separable_pool, dropout):
        super().__init__()
        self.temporal = nn.Sequential(
            nn.Conv2d(1, F1, (1, temporal_kernel), padding=(0, temporal_kernel // 2), bias=False),
            nn.BatchNorm2d(F1),
        )
        self.depthwise = nn.Sequential(
            nn.Conv2d(F1, F1 * D, (n_channels, 1), groups=F1, bias=False),
            nn.BatchNorm2d(F1 * D),
            nn.ELU(),
            nn.AvgPool2d((1, temporal_pool)),
            nn.Dropout(dropout),
        )
        self.separable = nn.Sequential(
            nn.Conv2d(F1 * D, F2, (1, separable_kernel), padding=(0, separable_kernel // 2), bias=False),
            nn.Conv2d(F2, F2, 1, bias=False),
            nn.BatchNorm2d(F2),
            nn.ELU(),
            nn.AvgPool2d((1, separable_pool)),
            nn.Dropout(dropout),
        )
        self.flatten = nn.Flatten()
        with torch.no_grad():
            features = self.separable(self.depthwise(self.temporal(torch.zeros(1, 1, n_channels, n_timesteps))))
            flat_dim = features.view(1, -1).shape[1]
        self.fc = nn.Linear(flat_dim, 1)

    def forward(self, x):
        x = self.separable(self.depthwise(self.temporal(x.unsqueeze(1))))
        return self.fc(self.flatten(x)).squeeze(1)


def build_model(input_shape):
    n_channels, n_timesteps = input_shape
    return EEGNet(n_channels, n_timesteps, **PARAMS["architecture"])


def warm_restarts(optimizer):
    return torch.optim.lr_scheduler.CosineAnnealingWarmRestarts(optimizer, **TRAINING["warm_restarts"])


def cross_validate(X, y, groups, label):
    return cross_validate_raw(X, y, groups, build_model, warm_restarts, TRAINING, label)


def train_final(X, y):
    return train_final_raw(build_model, TRAINING, X, y)


def predict_saved(checkpoint, X):
    return predict_saved_raw(build_model, checkpoint, X)
