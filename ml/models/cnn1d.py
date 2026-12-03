import torch
from torch import nn

from config import model_params
from models.torch_common import cosine_annealing, cross_validate_raw, predict_saved_raw, train_final_raw

PARAMS = model_params("cnn1d")
TRAINING = PARAMS["training"]


class SEBlock(nn.Module):
    def __init__(self, channels, reduction):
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
        return x * self.fc(x).unsqueeze(-1)


class MultiScaleConv(nn.Module):
    def __init__(self, in_ch, out_ch, kernels):
        super().__init__()
        per_branch = out_ch // len(kernels)
        self.branches = nn.ModuleList([
            nn.Sequential(
                nn.Conv1d(in_ch, per_branch, k, padding=k // 2, bias=False),
                nn.BatchNorm1d(per_branch), nn.GELU()
            ) for k in kernels
        ])
        self.residual = nn.Conv1d(in_ch, out_ch, 1, bias=False) if in_ch != out_ch else nn.Identity()

    def forward(self, x):
        return torch.cat([branch(x) for branch in self.branches], dim=1) + self.residual(x)


class MultiScaleCNN(nn.Module):
    def __init__(self, n_channels, stem_channels, stem_kernel, block_channels, branch_kernels,
                 se_reduction, pool_size, head_hidden, dropout):
        super().__init__()
        block1_ch, block2_ch, block3_ch = block_channels
        self.stem = nn.Sequential(
            nn.Conv1d(n_channels, stem_channels, kernel_size=stem_kernel, padding=stem_kernel // 2, bias=False),
            nn.BatchNorm1d(stem_channels), nn.GELU(),
        )
        self.block1 = nn.Sequential(MultiScaleConv(stem_channels, block1_ch, branch_kernels),
                                    SEBlock(block1_ch, se_reduction))
        self.pool1 = nn.AvgPool1d(pool_size)
        self.block2 = nn.Sequential(MultiScaleConv(block1_ch, block2_ch, branch_kernels),
                                    SEBlock(block2_ch, se_reduction))
        self.pool2 = nn.AvgPool1d(pool_size)
        self.block3 = nn.Sequential(MultiScaleConv(block2_ch, block3_ch, branch_kernels),
                                    SEBlock(block3_ch, se_reduction))
        self.global_pool = nn.AdaptiveAvgPool1d(1)
        self.drop = nn.Dropout(dropout)
        self.fc1 = nn.Linear(block3_ch, head_hidden)
        self.fc2 = nn.Linear(head_hidden, 1)
        self.bn = nn.BatchNorm1d(head_hidden)

    def forward(self, x):
        x = self.stem(x)
        x = self.pool1(self.block1(x))
        x = self.pool2(self.block2(x))
        x = self.block3(x)
        x = self.drop(self.global_pool(x).squeeze(-1))
        x = self.drop(torch.relu(self.bn(self.fc1(x))))
        return self.fc2(x).squeeze(1)


def build_model(input_shape):
    return MultiScaleCNN(input_shape[0], **PARAMS["architecture"])


def cross_validate(X, y, groups, label):
    return cross_validate_raw(X, y, groups, build_model, cosine_annealing(TRAINING), TRAINING, label)


def train_final(X, y):
    return train_final_raw(build_model, TRAINING, X, y)


def predict_saved(checkpoint, X):
    return predict_saved_raw(build_model, checkpoint, X)
