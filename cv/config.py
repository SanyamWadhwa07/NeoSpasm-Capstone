import os
from pathlib import Path

import yaml

CV_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = CV_ROOT / "config.yaml"


def resolve_root(env_name, default_relative):
    value = os.environ.get(env_name)
    return Path(value).resolve() if value else (CV_ROOT / default_relative).resolve()


def load_config(path=DEFAULT_CONFIG_PATH):
    with open(path, encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)
    paths = cfg["paths"]
    data_root = resolve_root(paths["data_root_env"], paths["default_data_root"])
    work_dir = resolve_root(paths["work_dir_env"], paths["default_work_dir"])
    cfg["resolved"] = {
        "data_root": data_root,
        "work_dir": work_dir,
        "videos_dir": data_root / paths["videos_subdir"],
        "labels_dir": data_root / paths["labels_subdir"],
    }
    return cfg


def add_config_argument(parser):
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    return parser


def work_path(cfg, *parts):
    return cfg["resolved"]["work_dir"].joinpath(*parts)


def video_path(cfg, video):
    return cfg["resolved"]["videos_dir"] / f"{video}{cfg['paths']['video_extension']}"
