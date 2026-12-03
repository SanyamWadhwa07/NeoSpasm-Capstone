from importlib import import_module

import joblib
import torch

from config import CONFIG, output_dir
from models.torch_common import torch_device

MODELS = CONFIG["models"]


def load_module(entry):
    return import_module(entry["module"])


def artifact_path(entry):
    return output_dir("models_dir") / entry["artifact"]


def is_sklearn(entry):
    return entry["type"] == "sklearn"


def saved_probabilities(entry, X):
    if is_sklearn(entry):
        return joblib.load(artifact_path(entry)).predict_proba(X)[:, 1]
    checkpoint = torch.load(artifact_path(entry), map_location=torch_device(), weights_only=False)
    return load_module(entry).predict_saved(checkpoint, X)
