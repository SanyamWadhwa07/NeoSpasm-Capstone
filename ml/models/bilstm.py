import torch
from torch import nn

from config import model_params
from models.torch_common import cosine_annealing, cross_validate_raw, predict_saved_raw, train_final_raw

PARAMS = model_params("bilstm")
TRAINING = PARAMS["training"]


class BiLSTMAttention(nn.Module):
    def __init__(self, n_channels, hidden, n_layers, dropout, head_hidden):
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
        self.drop = nn.Dropout(dropout)
        self.fc1 = nn.Linear(hidden * 2, head_hidden)
        self.fc2 = nn.Linear(head_hidden, 1)
        self.bn = nn.BatchNorm1d(head_hidden)

    def forward(self, x):
        out, _ = self.lstm(x.permute(0, 2, 1))
        attention = torch.softmax(self.attn_w(out), dim=1)
        context = self.drop((out * attention).sum(dim=1))
        hidden = self.drop(torch.relu(self.bn(self.fc1(context))))
        return self.fc2(hidden).squeeze(1)


def build_model(input_shape):
    return BiLSTMAttention(input_shape[0], **PARAMS["architecture"])


def cross_validate(X, y, groups, label):
    return cross_validate_raw(X, y, groups, build_model, cosine_annealing(TRAINING), TRAINING, label)


def train_final(X, y):
    return train_final_raw(build_model, TRAINING, X, y)


def predict_saved(checkpoint, X):
    return predict_saved_raw(build_model, checkpoint, X)
