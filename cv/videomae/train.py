import argparse
import gc
import math
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, WeightedRandomSampler

from common.runtime import resolve_device, seed_everything
from config import add_config_argument, load_config
from videomae.dataset import ClipDataset, InputPreparer, describe_folds, prepare_data
from videomae.frames import section_path
from videomae.model import autocast, build_model, check_lora_grads, predict_clips


def run_dir(cfg):
    settings = cfg["videomae"]
    return section_path(cfg, settings["outputs"]["runs_subdir"], settings["run_name"])


def batch_size_for(cfg, device):
    training = cfg["videomae"]["training"]
    if training["batch_size"]:
        return training["batch_size"]
    auto = training["auto_batch"]
    gpu_gb = torch.cuda.get_device_properties(0).total_memory / 2 ** 30 if device.type == "cuda" else 0
    large = gpu_gb >= auto["min_gpu_gb"] or cfg["videomae"]["model"]["gradient_checkpointing"]
    return auto["large"] if large else auto["small"]


def warmup_cosine(total_steps, warmup_fraction):
    warmup = max(1, int(warmup_fraction * total_steps))

    def factor(step):
        if step < warmup:
            return (step + 1) / warmup
        return 0.5 * (1 + math.cos(math.pi * (step - warmup) / max(1, total_steps - warmup)))

    return factor


def train_model(cfg, train_table, frame_store, device, batch_size, tag):
    settings = cfg["videomae"]
    training = settings["training"]
    train_table = train_table[train_table.label >= 0]
    labels = train_table.label.to_numpy()
    n_positive, n_negative = max((labels == 1).sum(), 1), max((labels == 0).sum(), 1)
    weights = np.where(labels == 1, training["pos_fraction"] / n_positive, (1 - training["pos_fraction"]) / n_negative)
    sampler = WeightedRandomSampler(torch.as_tensor(weights, dtype=torch.double), training["samples_per_epoch"],
                                    replacement=True)
    dataset = ClipDataset(train_table, frame_store, settings["windows"]["num_frames"],
                          settings["augmentation"]["temporal_jitter_frames"])
    loader = DataLoader(dataset, batch_size=batch_size, sampler=sampler, drop_last=True,
                        num_workers=training["num_workers"], pin_memory=device.type == "cuda",
                        persistent_workers=training["num_workers"] > 0)
    accumulation = max(1, training["effective_batch"] // batch_size)
    prepare = InputPreparer(cfg, device)
    model = build_model(cfg, device)
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=training["lr"], weight_decay=training["weight_decay"])
    total_steps = training["epochs"] * (len(loader) // accumulation)
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, warmup_cosine(total_steps, training["warmup_fraction"]))
    mixed_precision = training["mixed_precision"]
    scaler = torch.amp.GradScaler(device.type, enabled=mixed_precision and device.type == "cuda")
    step = 0
    for epoch in range(training["epochs"]):
        model.train()
        losses, started = [], time.time()
        optimizer.zero_grad(set_to_none=True)
        for index, (clips, targets) in enumerate(loader):
            x, targets = prepare(clips, train=True), targets.to(device)
            with autocast(device, mixed_precision):
                logits = model(pixel_values=x).logits.squeeze(-1)
            loss = F.binary_cross_entropy_with_logits(logits.float(), targets)
            scaler.scale(loss / accumulation).backward()
            losses.append(loss.item())
            if (index + 1) % accumulation:
                continue
            if step == 0:
                check_lora_grads(model)
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(params, training["grad_clip"])
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
        print(f"{tag} epoch {epoch + 1}/{training['epochs']}  loss {np.mean(losses):.4f}  "
              f"({time.time() - started:.0f}s)")
    return model


def predict_windows(cfg, model, table, frame_store, device, batch_size):
    training = cfg["videomae"]["training"]
    dataset = ClipDataset(table, frame_store, cfg["videomae"]["windows"]["num_frames"], 0)
    loader = DataLoader(dataset, batch_size=batch_size * training["eval_batch_multiplier"], shuffle=False,
                        num_workers=training["num_workers"])
    return predict_clips(model, (clips for clips, _ in loader), InputPreparer(cfg, device), device,
                         training["mixed_precision"], training["tta_hflip"])


def release(model, device):
    del model
    gc.collect()
    if device.type == "cuda":
        torch.cuda.empty_cache()


def run_cross_validation(cfg, table, frame_store, device, batch_size, folds, output_dir):
    settings = cfg["videomae"]
    eval_table = table[~table.video.isin(settings["eval_skip"])]
    for fold in folds:
        predictions_path = output_dir / settings["outputs"]["fold_predictions"].format(fold=fold)
        if predictions_path.exists():
            print(f"fold {fold}: already done, loading {predictions_path.name}")
            continue
        train_table = table[table.fold != fold]
        test_table = eval_table[eval_table.fold == fold].copy()
        print(f"\n=== fold {fold}: test patients {sorted(test_table.patient.unique())} | "
              f"train {(train_table.label == 1).sum()} spasm / {(train_table.label == 0).sum()} normal windows ===")
        seed_everything(settings["seed"] + int(fold))
        started = time.time()
        model = train_model(cfg, train_table, frame_store, device, batch_size, f"[fold {fold}]")
        test_table["prob"] = predict_windows(cfg, model, test_table, frame_store, device, batch_size)
        test_table.to_csv(predictions_path, index=False)
        model.save_pretrained(output_dir / settings["outputs"]["fold_adapter"].format(fold=fold))
        print(f"fold {fold} done in {(time.time() - started) / 60:.1f} min")
        release(model, device)


def run_final(cfg, table, frame_store, device, batch_size, output_dir):
    final_dir = output_dir / cfg["videomae"]["outputs"]["final_adapter"]
    if final_dir.exists():
        print(f"final adapter already exists: {final_dir}")
        return
    seed_everything(cfg["videomae"]["seed"])
    model = train_model(cfg, table, frame_store, device, batch_size, "[final]")
    model.save_pretrained(final_dir)
    print(f"final adapter saved to {final_dir}")
    release(model, device)


def load_out_of_fold(cfg, table, output_dir):
    template = cfg["videomae"]["outputs"]["fold_predictions"]
    paths = [output_dir / template.format(fold=fold) for fold in sorted(table.fold.unique())]
    available = [path for path in paths if path.exists()]
    if not available:
        raise FileNotFoundError(f"no fold predictions in {output_dir}; run videomae.train first")
    oof = pd.concat([pd.read_csv(path) for path in available], ignore_index=True)
    print(f"out-of-fold predictions: {len(oof)} windows from {oof.video.nunique()} videos "
          f"({len(available)}/{len(paths)} folds)")
    return oof


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--folds", default=None)
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    cfg = load_config(args.config)
    settings = cfg["videomae"]
    seed_everything(settings["seed"])
    device = resolve_device(settings["device"])
    batch_size = batch_size_for(cfg, device)
    accumulation = max(1, settings["training"]["effective_batch"] // batch_size)
    _, _, table, frame_store = prepare_data(cfg)
    output_dir = run_dir(cfg)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"device {device} | batch {batch_size} x {accumulation} accumulation steps | results -> {output_dir}")
    print(f"{len(table)} windows: {(table.label == 1).sum()} spasm, {(table.label == 0).sum()} normal, "
          f"{(table.label < 0).sum()} ambiguous")
    print(describe_folds(table).to_string())
    if args.final:
        run_final(cfg, table, frame_store, device, batch_size, output_dir)
        return
    folds = sorted(table.fold.unique())
    if args.folds:
        folds = [int(fold) for fold in args.folds.split(",")]
    run_cross_validation(cfg, table, frame_store, device, batch_size, folds, output_dir)


if __name__ == "__main__":
    main()
