import argparse
import time

import cv2
import numpy as np

from common.labels import load_labelled_videos
from common.reporting import plot_frame_grid
from common.video import letterbox
from config import add_config_argument, load_config, video_path, work_path


def section_path(cfg, *parts):
    return work_path(cfg, cfg["videomae"]["outputs"]["work_subdir"], *parts)


def cache_dir(cfg):
    frames = cfg["videomae"]["frames"]
    return section_path(cfg, frames["cache_dir_template"].format(fps=frames["target_fps"], size=frames["image_size"]))


def extract_frames(path, target_fps, size, fallback_fps):
    capture = cv2.VideoCapture(str(path))
    source_fps = capture.get(cv2.CAP_PROP_FPS) or fallback_fps
    frames, index, next_time = [], 0, 0.0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        current_time = index / source_fps
        while current_time + 0.5 / source_fps >= next_time:
            frames.append(letterbox(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), size))
            next_time += 1.0 / target_fps
        index += 1
    capture.release()
    if not frames:
        raise RuntimeError(f"could not decode any frames from {path}")
    return np.stack(frames)


def extract_video_frames(cfg, path):
    frames = cfg["videomae"]["frames"]
    return extract_frames(path, frames["target_fps"], frames["image_size"], cfg["data"]["fallback_source_fps"])


def cache_videos(cfg, videos):
    directory = cache_dir(cfg)
    directory.mkdir(parents=True, exist_ok=True)
    fps = cfg["videomae"]["frames"]["target_fps"]
    n_frames = {}
    for video in videos:
        target = directory / f"{video}.npy"
        if not target.exists():
            started = time.time()
            frames = extract_video_frames(cfg, video_path(cfg, video))
            np.save(target, frames)
            print(f"{video:>6}: {len(frames):5d} frames = {len(frames) / fps:6.1f} s   ({time.time() - started:.0f}s)")
        n_frames[video] = np.load(target, mmap_mode="r").shape[0]
    return n_frames


class FrameStore:
    def __init__(self, directory):
        self.directory = directory
        self.loaded = {}

    def __call__(self, video):
        if video not in self.loaded:
            self.loaded[video] = np.load(self.directory / f"{video}.npy", mmap_mode="r")
        return self.loaded[video]


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    events = load_labelled_videos(cfg)
    n_frames = cache_videos(cfg, list(events))
    print(f"cached {len(n_frames)} videos in {cache_dir(cfg)}")
    store = FrameStore(cache_dir(cfg))
    images = [store(video)[len(store(video)) // 2] for video in events]
    titles = [f"{video} ({len(events[video])} ev)" for video in events]
    plot_frame_grid(images, titles, section_path(cfg, cfg["videomae"]["outputs"]["frame_preview"]), cfg["plots"])


if __name__ == "__main__":
    main()
