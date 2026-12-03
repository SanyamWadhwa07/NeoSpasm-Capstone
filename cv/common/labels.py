import numpy as np
import pandas as pd


def merge_intervals(intervals, max_gap=0.0):
    merged = []
    for start, end in sorted(intervals):
        if merged and start - merged[-1][1] <= max_gap:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def read_events(csv_path, columns):
    table = pd.read_csv(csv_path)
    table.columns = [str(column).strip().lower() for column in table.columns]
    start_column, end_column = columns
    pairs = {(float(start), float(end)) for start, end in zip(table[start_column], table[end_column])}
    return merge_intervals(pairs)


def write_events(events, csv_path, columns, decimals):
    rows = [[round(start, decimals), round(end, decimals)] for start, end in events]
    pd.DataFrame(rows, columns=columns).to_csv(csv_path, index=False)


def frame_labels(times, events, duration):
    labels = np.zeros(len(times), np.float32)
    for start, end in events:
        labels[(times >= start) & (times < min(end, duration))] = 1.0
    return labels


def load_events_for(cfg, videos):
    labels_dir = cfg["resolved"]["labels_dir"]
    events = {}
    for video in videos:
        label_path = labels_dir / f"{video}{cfg['paths']['label_extension']}"
        if not label_path.exists():
            print(f"warning: no label file for {video}, skipping")
            continue
        events[video] = read_events(label_path, cfg["data"]["label_columns"])
    return events


def load_labelled_videos(cfg):
    videos_dir = cfg["resolved"]["videos_dir"]
    videos = sorted(path.stem for path in videos_dir.glob(f"*{cfg['paths']['video_extension']}"))
    return load_events_for(cfg, videos)
