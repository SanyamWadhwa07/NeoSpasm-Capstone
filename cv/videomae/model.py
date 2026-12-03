import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import VideoMAEForVideoClassification
from transformers.utils import logging as hf_logging

from config import work_path


def hf_cache_dir(cfg):
    return str(work_path(cfg, cfg["paths"]["hf_cache_subdir"]))


def load_base_model(cfg):
    hf_logging.set_verbosity_error()
    model_cfg = cfg["videomae"]["model"]
    label = model_cfg["positive_label"]
    model = VideoMAEForVideoClassification.from_pretrained(
        model_cfg["name"], num_labels=1, id2label={0: label}, label2id={label: 0}, ignore_mismatched_sizes=True,
        cache_dir=hf_cache_dir(cfg))
    num_frames = cfg["videomae"]["windows"]["num_frames"]
    if model.config.num_frames != num_frames:
        raise ValueError(f"checkpoint expects {model.config.num_frames} frames, windows use {num_frames}")
    return model


def attach_lora(model, cfg, device):
    model_cfg = cfg["videomae"]["model"]
    lora = model_cfg["lora"]
    if model_cfg["gradient_checkpointing"] and device.type == "cuda":
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    heads = ["classifier"] + (["fc_norm"] if getattr(model, "fc_norm", None) is not None else [])
    lora_config = LoraConfig(r=lora["r"], lora_alpha=lora["alpha"], lora_dropout=lora["dropout"],
                             target_modules=lora["target_modules"], modules_to_save=heads, bias=lora["bias"])
    return get_peft_model(model, lora_config).to(device)


def build_model(cfg, device):
    return attach_lora(load_base_model(cfg), cfg, device)


def load_trained(cfg, adapter_dir, device):
    return PeftModel.from_pretrained(load_base_model(cfg), str(adapter_dir)).to(device).eval()


def load_frozen_backbone(cfg, device):
    return VideoMAEForVideoClassification.from_pretrained(
        cfg["videomae"]["model"]["name"], cache_dir=hf_cache_dir(cfg)).to(device).eval()


def check_lora_grads(model):
    lora = {name: p for name, p in model.named_parameters() if "lora_B" in name}
    inactive = {name for name, p in lora.items() if p.grad is None or p.grad.abs().sum() == 0}
    layers = sorted({name.split(".lora_B")[0].split(".")[-1] for name in inactive})
    print(f"  LoRA check: {len(lora) - len(inactive)}/{len(lora)} LoRA layers receive gradients"
          + (f" (inactive: {layers})" if layers else ""))


def autocast(device, enabled):
    return torch.autocast(device_type=device.type, dtype=torch.float16, enabled=enabled and device.type == "cuda")


@torch.no_grad()
def predict_clips(model, clip_batches, prepare, device, mixed_precision, tta_hflip):
    model.eval()
    probabilities = []
    for clips in clip_batches:
        x = prepare(clips, train=False)
        with autocast(device, mixed_precision):
            logits = model(pixel_values=x).logits.squeeze(-1).float()
            if tta_hflip:
                logits = (logits + model(pixel_values=x.flip(-1)).logits.squeeze(-1).float()) / 2
        probabilities.append(torch.sigmoid(logits).cpu())
    return torch.cat(probabilities).numpy()


@torch.no_grad()
def embed_clips(backbone, clip_batches, prepare, device, mixed_precision):
    embeddings = []
    for clips in clip_batches:
        x = prepare(clips, train=False)
        with autocast(device, mixed_precision):
            hidden = backbone.videomae(pixel_values=x).last_hidden_state.mean(1)
            hidden = backbone.fc_norm(hidden) if backbone.fc_norm is not None else hidden
        embeddings.append(hidden.float().cpu())
    return torch.cat(embeddings).numpy()
