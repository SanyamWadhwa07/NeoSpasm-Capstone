import os
from pathlib import Path

import yaml

ML_ROOT = Path(__file__).resolve().parent

with open(ML_ROOT / "config.yaml", encoding="utf-8") as config_file:
    CONFIG = yaml.safe_load(config_file)


def configured_path(name):
    entry = CONFIG["paths"][name]
    return Path(os.environ.get(entry["env"]) or ML_ROOT / entry["default"])


def output_file(name):
    path = configured_path("outputs") / CONFIG["outputs"][name]
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def output_dir(name):
    path = configured_path("outputs") / CONFIG["outputs"][name]
    path.mkdir(parents=True, exist_ok=True)
    return path


def model_entry(key):
    return next(entry for entry in CONFIG["models"] if entry["key"] == key)


def model_params(key):
    return model_entry(key)["params"]
