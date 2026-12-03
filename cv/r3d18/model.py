import torch.nn as nn
from torchvision.models.video import R3D_18_Weights, r3d_18


def build_model(model_cfg):
    weights = R3D_18_Weights[model_cfg["weights"]] if model_cfg["weights"] else None
    model = r3d_18(weights=weights)
    model.fc = nn.Sequential(nn.Dropout(model_cfg["dropout"]), nn.Linear(model.fc.in_features, 1))
    trainable = model_cfg["trainable_modules"]
    if trainable != "all":
        for parameter in model.parameters():
            parameter.requires_grad = False
        for name in trainable:
            for parameter in getattr(model, name).parameters():
                parameter.requires_grad = True
    return model
