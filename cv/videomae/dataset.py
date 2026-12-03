import random

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset

from common.labels import load_labelled_videos
from common.splits import patient_folds, patient_of
from common.windows import label_window, time_overlap_fraction, window_starts
from videomae.frames import FrameStore, cache_dir, cache_videos


def build_window_table(cfg, events, n_frames):
    settings = cfg["videomae"]
    windows = settings["windows"]
    fps = settings["frames"]["target_fps"]
    window_seconds = windows["num_frames"] / fps
    same_patient = cfg["data"]["same_patient"]
    rows = []
    for video in n_frames:
        for start in window_starts(n_frames[video], windows["num_frames"], windows["stride_frames"]):
            t0 = start / fps
            t1 = t0 + window_seconds
            fraction = time_overlap_fraction(t0, t1, events[video])
            rows.append({"video": video, "patient": patient_of(video, same_patient), "start": start,
                         "t0": t0, "t1": t1, "overlap": fraction, "label": label_window(fraction, windows)})
    table = pd.DataFrame(rows)
    event_counts = {}
    for video, video_events in events.items():
        patient = patient_of(video, same_patient)
        event_counts[patient] = max(event_counts.get(patient, 0), len(video_events))
    fold_of = patient_folds(event_counts, settings["folds"]["n_folds"], settings["seed"])
    table["fold"] = table.patient.map(fold_of)
    return table


def prepare_data(cfg):
    events = load_labelled_videos(cfg)
    n_frames = cache_videos(cfg, list(events))
    table = build_window_table(cfg, events, n_frames)
    return events, n_frames, table, FrameStore(cache_dir(cfg))


def describe_folds(table):
    return table.groupby("fold").agg(
        patients=("patient", lambda s: ", ".join(sorted(s.unique()))),
        spasm_windows=("label", lambda s: int((s == 1).sum())),
        normal_windows=("label", lambda s: int((s == 0).sum())),
        ambiguous=("label", lambda s: int((s < 0).sum())))


class ClipDataset(Dataset):
    def __init__(self, table, frame_store, num_frames, jitter_frames):
        self.items = list(zip(table.video, table.start.astype(int), table.label.clip(lower=0).astype(float)))
        self.frame_store = frame_store
        self.num_frames = num_frames
        self.jitter_frames = jitter_frames

    def __len__(self):
        return len(self.items)

    def __getitem__(self, index):
        video, start, label = self.items[index]
        frames = self.frame_store(video)
        if self.jitter_frames:
            start += random.randint(-self.jitter_frames, self.jitter_frames)
        indices = np.clip(np.arange(start, start + self.num_frames), 0, len(frames) - 1)
        return torch.from_numpy(np.ascontiguousarray(frames[indices])), torch.tensor(label, dtype=torch.float32)


def window_clips(frames, starts, num_frames, batch_size):
    for offset in range(0, len(starts), batch_size):
        indices = [np.clip(np.arange(s, s + num_frames), 0, len(frames) - 1) for s in starts[offset:offset + batch_size]]
        yield torch.from_numpy(np.stack([frames[i] for i in indices]))


def augment(clips, augmentation):
    _, _, _, height, width = clips.shape
    augmented = []
    for clip in clips:
        scale = random.uniform(*augmentation["crop_scale"])
        crop_height, crop_width = int(height * scale), int(width * scale)
        top, left = random.randint(0, height - crop_height), random.randint(0, width - crop_width)
        clip = F.interpolate(clip[:, :, top:top + crop_height, left:left + crop_width], size=(height, width),
                             mode="bilinear", align_corners=False)
        if random.random() < augmentation["hflip_prob"]:
            clip = clip.flip(-1)
        if random.random() < augmentation["vflip_prob"]:
            clip = clip.flip(-2)
        turns = random.randint(0, augmentation["max_rot90"])
        if turns:
            clip = torch.rot90(clip, turns, dims=(-2, -1))
        mean = clip.mean(dim=(1, 2, 3), keepdim=True)
        clip = ((clip - mean) * random.uniform(*augmentation["contrast"]) + mean) * random.uniform(
            *augmentation["brightness"])
        augmented.append(clip.clamp(0, 1))
    return torch.stack(augmented)


class InputPreparer:
    def __init__(self, cfg, device):
        normalization = cfg["videomae"]["normalization"]
        self.mean = torch.tensor(normalization["mean"], device=device).view(1, 1, 3, 1, 1)
        self.std = torch.tensor(normalization["std"], device=device).view(1, 1, 3, 1, 1)
        self.augmentation = cfg["videomae"]["augmentation"]
        self.device = device

    def __call__(self, clips, train):
        x = clips.to(self.device, non_blocking=True).permute(0, 1, 4, 2, 3).float().div_(255)
        if train:
            x = augment(x, self.augmentation)
        return (x - self.mean) / self.std
