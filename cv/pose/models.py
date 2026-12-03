import torch
import torch.nn as nn


class TemporalBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel, dilation, dropout):
        super().__init__()
        padding = (kernel - 1) * dilation // 2
        self.net = nn.Sequential(
            nn.Conv1d(in_channels, out_channels, kernel, padding=padding, dilation=dilation), nn.ReLU(),
            nn.Dropout(dropout),
            nn.Conv1d(out_channels, out_channels, kernel, padding=padding, dilation=dilation), nn.ReLU(),
            nn.Dropout(dropout))
        self.residual = nn.Conv1d(in_channels, out_channels, 1) if in_channels != out_channels else nn.Identity()

    def forward(self, x):
        return torch.relu(self.net(x) + self.residual(x))


class TCNModel(nn.Module):
    def __init__(self, n_features, channels, kernel, dilations, dropout):
        super().__init__()
        self.blocks = nn.Sequential(*[TemporalBlock(n_features if index == 0 else channels, channels, kernel,
                                                    dilation, dropout)
                                      for index, dilation in enumerate(dilations)])
        self.head = nn.Linear(channels, 1)

    def forward(self, x):
        return self.head(self.blocks(x.transpose(1, 2)).max(dim=2).values).squeeze(-1)


class LSTMModel(nn.Module):
    def __init__(self, n_features, hidden, layers, bidirectional, dropout):
        super().__init__()
        self.lstm = nn.LSTM(n_features, hidden, num_layers=layers, batch_first=True, bidirectional=bidirectional,
                            dropout=dropout)
        self.head = nn.Linear(hidden * (2 if bidirectional else 1), 1)

    def forward(self, x):
        return self.head(self.lstm(x)[0].max(dim=1).values).squeeze(-1)


MODELS = {"tcn": TCNModel, "lstm": LSTMModel}


def build_model(model_cfg, n_features):
    model_type = model_cfg["type"]
    if model_type not in MODELS:
        raise ValueError(f"unknown pose model type: {model_type}")
    return MODELS[model_type](n_features, **model_cfg[model_type])
