import os
import random
import time

import numpy as np
import torch


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def resolve_device(name):
    if name == "auto":
        name = "cuda" if torch.cuda.is_available() else "cpu"
    if name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("device is \"cuda\" but no CUDA GPU is visible to this process")
    return torch.device(name)


def make_run_dir(root, prefix, timestamp_format, slurm_job_env=None):
    name = f"{prefix}_{time.strftime(timestamp_format)}"
    if slurm_job_env and os.environ.get(slurm_job_env):
        name += f"_slurm{os.environ[slurm_job_env]}"
    run_dir = root / name
    run_dir.mkdir(parents=True)
    return run_dir


def latest_run_dir(root):
    runs = [path for path in root.iterdir() if path.is_dir()]
    if not runs:
        raise FileNotFoundError(f"no runs found in {root}")
    return max(runs, key=lambda path: path.stat().st_mtime)
