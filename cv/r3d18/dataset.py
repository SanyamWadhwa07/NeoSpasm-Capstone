import cv2
import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset

from common.labels import frame_labels
from common.video import letterbox, video_properties
from common.windows import label_window, window_starts


def video_windows(video, path, events, window_cfg):
    properties = video_properties(path)
    fps, n_frames = properties["fps"], properties["n_frames"]
    if fps <= 0 or n_frames <= 0:
        print(f"warning: could not read metadata for {path}; skipping this video")
        return []
    window_frames = max(1, round(window_cfg["window_sec"] * fps))
    stride_frames = max(1, round(window_frames * window_cfg["stride_frac"]))
    labels = frame_labels(np.arange(n_frames) / fps, events, n_frames / fps)
    rows = []
    for start in window_starts(n_frames, window_frames, stride_frames):
        fraction = float(labels[start:start + window_frames].mean())
        rows.append({"video": video, "start_frame": start, "window_frames": window_frames, "n_frames": n_frames,
                     "start_sec": start / fps, "end_sec": (start + window_frames) / fps,
                     "label": label_window(fraction, window_cfg)})
    return rows


def build_windows(events, path_of, window_cfg):
    rows = []
    for video, video_events in events.items():
        rows += video_windows(video, path_of[video], video_events, window_cfg)
    return pd.DataFrame(rows)


def read_frames(path, frame_indices, n_frames, fallback_size):
    needed = sorted({int(i) for i in frame_indices if i < n_frames})
    frames = {}
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        print(f"warning: could not open video {path}; using black frames")
    else:
        capture.set(cv2.CAP_PROP_POS_FRAMES, needed[0])
        current, next_index = needed[0], 0
        while next_index < len(needed):
            ok, frame = capture.read()
            if not ok:
                break
            if current == needed[next_index]:
                frames[current] = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                next_index += 1
            current += 1
        capture.release()
        if len(frames) < len(needed):
            print(f"warning: only read {len(frames)}/{len(needed)} expected frames from {path}; "
                  f"padding the rest with black frames")
    shape = next(iter(frames.values())).shape if frames else (fallback_size, fallback_size, 3)
    black = np.zeros(shape, dtype=np.uint8)
    return [frames.get(i, black) for i in frame_indices]


def augment_clip(frames, augmentation):
    if np.random.rand() < augmentation["hflip_prob"]:
        frames = [cv2.flip(frame, 1) for frame in frames]
    if np.random.rand() < augmentation["color_prob"]:
        contrast = np.random.uniform(*augmentation["contrast"])
        brightness = np.random.uniform(*augmentation["brightness"])
        frames = [np.clip(contrast * frame.astype(np.float32) + brightness, 0, 255).astype(np.uint8)
                  for frame in frames]
    return frames


class ClipDataset(Dataset):
    def __init__(self, table, path_of, settings, train):
        self.table = table.reset_index(drop=True)
        self.path_of = path_of
        self.clip_len = settings["clip"]["clip_len"]
        self.crop_size = settings["clip"]["crop_size"]
        self.mean = np.array(settings["normalization"]["mean"], dtype=np.float32)
        self.std = np.array(settings["normalization"]["std"], dtype=np.float32)
        self.augmentation = settings["augmentation"] if train else None

    def __len__(self):
        return len(self.table)

    def __getitem__(self, index):
        row = self.table.iloc[index]
        start, length = int(row.start_frame), int(row.window_frames)
        frame_indices = np.round(np.linspace(start, start + length - 1, self.clip_len)).astype(np.int64)
        frames = read_frames(self.path_of[row.video], frame_indices, int(row.n_frames), self.crop_size)
        frames = [letterbox(frame, self.crop_size) for frame in frames]
        if self.augmentation:
            frames = augment_clip(frames, self.augmentation)
        clip = np.stack(frames).astype(np.float32) / 255.0
        clip = (clip - self.mean) / self.std
        clip = torch.from_numpy(clip.transpose(3, 0, 1, 2).copy())
        return clip, torch.tensor(float(row.label), dtype=torch.float32)


def make_loader(table, path_of, settings, train, device):
    training = settings["training"]
    dataset = ClipDataset(table, path_of, settings, train)
    return DataLoader(dataset, batch_size=training["batch_size"], shuffle=train,
                      num_workers=training["num_workers"], pin_memory=device.type == "cuda")


@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    scores, labels = [], []
    for clips, targets in loader:
        scores.append(torch.sigmoid(model(clips.to(device, non_blocking=True)).squeeze(-1)).cpu().numpy())
        labels.append(targets.numpy())
    return np.concatenate(scores), np.concatenate(labels)
