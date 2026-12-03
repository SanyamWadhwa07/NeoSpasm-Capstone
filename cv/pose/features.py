import argparse

import numpy as np
import pandas as pd

from config import add_config_argument, load_config
from pose.landmarks import pose_path


def landmark_points(table, name, n_frames):
    if table is None:
        return np.full((n_frames, 2), np.nan)
    return table[[f"{name}_x", f"{name}_y"]].to_numpy()


def segment_norm(length, min_gap):
    valid = ~np.isnan(length)
    norm = np.full(len(length), np.nan)
    reference, gap = np.nan, min_gap
    for index in range(len(length)):
        if valid[index]:
            if gap >= min_gap:
                reference = length[index]
            norm[index] = reference
            gap = 0
        else:
            gap += 1
    return norm


def distance(a, b):
    return np.linalg.norm(a - b, axis=1)


def angle(a, vertex, c):
    u, w = a - vertex, c - vertex
    cosine = (u * w).sum(1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(w, axis=1))
    return np.arccos(np.clip(cosine, -1, 1))


def derivative(values, times):
    result = np.full_like(values, np.nan)
    result[1:] = (values[1:] - values[:-1]) / (times[1:] - times[:-1])
    return result


def midpoint(points, names):
    return sum(points[name] for name in names) / len(names)


def body_points(table, lengths, angles, reference, n_frames):
    names = {name for group in lengths + angles for name in group} | set(reference["top"]) | set(reference["bottom"])
    return {name: landmark_points(table, name, n_frames) for name in names}


def reference_length(points, reference, min_gap):
    return segment_norm(distance(midpoint(points, reference["top"]), midpoint(points, reference["bottom"])), min_gap)


def compute_features(pose, face, frames, feature_cfg):
    n_frames = len(frames)
    times = frames["timestamp_sec"].to_numpy()
    min_gap = feature_cfg["min_gap"]
    output = {"frame_index": frames["frame_index"], "timestamp_sec": frames["timestamp_sec"]}

    lengths, angles = feature_cfg["pose_lengths"], feature_cfg["pose_angles"]
    points = body_points(pose, lengths, angles, feature_cfg["pose_reference"], n_frames)
    torso = reference_length(points, feature_cfg["pose_reference"], min_gap)
    pose_features = {}
    for a, b in lengths:
        pose_features[f"length_{a}_{b}"] = distance(points[a], points[b]) / torso
    for a, vertex, c in angles:
        pose_features[f"angle_{a}_{vertex}_{c}"] = angle(points[a], points[vertex], points[c]) / np.pi
    output.update(pose_features)
    for joint in sorted({name for group in lengths + angles for name in group}):
        output[f"{joint}_visibility"] = np.nan if pose is None else pose[f"{joint}_visibility"]
    for key, values in pose_features.items():
        kind = "lin" if key.startswith("length") else "ang"
        velocity = derivative(values, times)
        output[f"{kind}_vel_{key}"] = velocity
        output[f"{kind}_acc_{key}"] = derivative(velocity, times)

    lengths, angles = feature_cfg["face_lengths"], feature_cfg["face_angles"]
    points = body_points(face, lengths, angles, feature_cfg["face_reference"], n_frames)
    face_scale = reference_length(points, feature_cfg["face_reference"], min_gap)
    for a, b in lengths:
        output[f"face_length_{a}_{b}"] = distance(points[a], points[b]) / face_scale
    for a, vertex, c in angles:
        output[f"face_angle_{a}_{vertex}_{c}"] = angle(points[a], points[vertex], points[c]) / np.pi
    return pd.DataFrame(output)


def load_aligned_tables(landmarks_dir, video, suffixes):
    tables = {}
    for kind, suffix in suffixes.items():
        path = landmarks_dir / f"{video}{suffix}"
        tables[kind] = pd.read_csv(path) if path.exists() else None
    present = [table for table in tables.values() if table is not None]
    frames = (pd.concat([table[["frame_index", "timestamp_sec"]] for table in present])
              .drop_duplicates("frame_index").sort_values("frame_index").reset_index(drop=True))
    aligned = {kind: None if table is None else
               frames[["frame_index"]].merge(table.drop(columns="timestamp_sec"), on="frame_index", how="left")
               for kind, table in tables.items()}
    return aligned, frames


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    outputs = cfg["pose"]["outputs"]
    landmarks_dir = pose_path(cfg, outputs["landmarks_subdir"])
    features_dir = pose_path(cfg, outputs["features_subdir"])
    features_dir.mkdir(parents=True, exist_ok=True)
    suffixes = {"pose": outputs["pose_table_suffix"], "face": outputs["face_table_suffix"]}
    videos = set()
    for suffix in suffixes.values():
        videos |= {path.name[:-len(suffix)] for path in landmarks_dir.glob(f"*{suffix}")}
    for video in sorted(videos):
        aligned, frames = load_aligned_tables(landmarks_dir, video, suffixes)
        result = compute_features(aligned["pose"], aligned["face"], frames, cfg["pose"]["features"])
        result.to_csv(features_dir / f"{video}{outputs['features_suffix']}", index=False)
        print(f"{video}: {result.shape}")


if __name__ == "__main__":
    main()
