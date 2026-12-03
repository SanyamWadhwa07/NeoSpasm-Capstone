import argparse
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from common.video import video_properties
from config import add_config_argument, load_config, work_path
from pose.preprocess import preprocess_video


def pose_path(cfg, *parts):
    return work_path(cfg, cfg["pose"]["outputs"]["work_subdir"], *parts)


def ensure_model(path, url):
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url} -> {path}")
    urllib.request.urlretrieve(url, path)
    return path


def model_paths(cfg):
    settings = cfg["pose"]["mediapipe"]
    work_dir = cfg["resolved"]["work_dir"]
    pose_model = ensure_model(work_dir / settings["pose_model_file"], settings["pose_model_url"])
    face_model = ensure_model(work_dir / settings["face_model_file"], settings["face_model_url"])
    return pose_model, face_model


def build_pose_tracker(model_path, settings):
    options = mp_vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp_vision.RunningMode.VIDEO,
        num_poses=settings["num_poses"],
        min_pose_detection_confidence=settings["min_detection_confidence"],
        min_tracking_confidence=settings["min_tracking_confidence"],
    )
    return mp_vision.PoseLandmarker.create_from_options(options)


def build_face_tracker(model_path, settings):
    options = mp_vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp_vision.RunningMode.VIDEO,
        num_faces=settings["num_faces"],
        min_face_detection_confidence=settings["min_detection_confidence"],
        min_tracking_confidence=settings["min_tracking_confidence"],
    )
    return mp_vision.FaceLandmarker.create_from_options(options)


def detect_frame(pose_tracker, face_tracker, frame_bgr, timestamp_ms, n_pose, face_indices, min_visibility):
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    pose = np.full((n_pose, 4), np.nan, dtype=np.float32)
    face = np.full((len(face_indices), 3), np.nan, dtype=np.float32)
    pose_result = pose_tracker.detect_for_video(image, timestamp_ms)
    if pose_result.pose_landmarks:
        pose = np.array([[lm.x, lm.y, lm.z, lm.visibility] for lm in pose_result.pose_landmarks[0]],
                        dtype=np.float32)
        pose[pose[:, 3] < min_visibility] = np.nan
    face_result = face_tracker.detect_for_video(image, timestamp_ms)
    if face_result.face_landmarks:
        landmarks = face_result.face_landmarks[0]
        face = np.array([[landmarks[i].x, landmarks[i].y, landmarks[i].z] for i in face_indices], dtype=np.float32)
    return pose, face


def smooth(previous, current, strength):
    if previous is None or strength <= 0:
        return current
    return np.where(np.isnan(previous), current, strength * previous + (1 - strength) * current).astype(np.float32)


def landmark_table(array, names, fields, fps):
    frame_index = np.arange(len(array))
    columns = {"frame_index": frame_index, "timestamp_sec": frame_index / fps}
    for landmark, name in enumerate(names):
        for field_index, field in enumerate(fields):
            columns[f"{name}_{field}"] = array[:, landmark, field_index]
    return pd.DataFrame(columns)


def draw_skeleton(frame, pose, face, overlay):
    output = frame.copy()
    height, width = output.shape[:2]
    shift = overlay["subpixel_shift"]
    scale = 2 ** shift
    layers = ((face, (), overlay["face_color_bgr"], overlay["face_radius"], overlay["face_thickness"]),
              (pose, mp_vision.PoseLandmarksConnections.POSE_LANDMARKS, overlay["pose_color_bgr"],
               overlay["pose_radius"], overlay["pose_thickness"]))
    for points, connections, color, radius, thickness in layers:
        pixels = [None if np.isnan(x) else (x * width, y * height) for x, y in points[:, :2]]
        for connection in connections:
            a, b = pixels[connection.start], pixels[connection.end]
            if a is not None and b is not None:
                cv2.line(output, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), color, thickness, cv2.LINE_AA)
        for pixel in pixels:
            if pixel is not None:
                cv2.circle(output, (int(pixel[0] * scale), int(pixel[1] * scale)), int(radius * scale), color, -1,
                           cv2.LINE_AA, shift)
    return output


def fit_to_canvas(image, side):
    height, width = image.shape[:2]
    canvas = np.zeros((side, side, 3), dtype=image.dtype)
    sy, dy = max((height - side) // 2, 0), max((side - height) // 2, 0)
    sx, dx = max((width - side) // 2, 0), max((side - width) // 2, 0)
    crop_height, crop_width = min(height, side), min(width, side)
    canvas[dy:dy + crop_height, dx:dx + crop_width] = image[sy:sy + crop_height, sx:sx + crop_width]
    return canvas


def extract_landmarks(cfg, video_file, pose_model, face_model):
    settings = cfg["pose"]
    mediapipe_cfg, overlay, outputs = settings["mediapipe"], settings["overlay"], settings["outputs"]
    fps = settings["preprocess"]["target_fps"]
    face_names = list(settings["landmarks"]["face_indices"])
    face_indices = list(settings["landmarks"]["face_indices"].values())
    n_pose = len(settings["landmarks"]["pose_names"])
    pose_tracker = build_pose_tracker(pose_model, mediapipe_cfg)
    face_tracker = build_face_tracker(face_model, mediapipe_cfg)
    poses, faces, writer, side = [], [], None, None
    if overlay["enabled"]:
        properties = video_properties(video_file)
        side = max(properties["width"], properties["height"])
        overlay_path = pose_path(cfg, outputs["landmarks_subdir"], f"{video_file.stem}{outputs['overlay_suffix']}")
        overlay_path.parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(str(overlay_path), cv2.VideoWriter_fourcc(*overlay["fourcc"]), fps, (side, side))
    try:
        for index, frame in preprocess_video(video_file, settings, pose_model):
            timestamp_ms = int(round(index * 1000 / fps))
            pose, face = detect_frame(pose_tracker, face_tracker, frame, timestamp_ms, n_pose, face_indices,
                                      mediapipe_cfg["min_keypoint_visibility"])
            if poses:
                pose = smooth(poses[-1], pose, mediapipe_cfg["smoothing_strength"])
                face = smooth(faces[-1], face, mediapipe_cfg["smoothing_strength"])
            poses.append(pose)
            faces.append(face)
            if writer is not None:
                writer.write(fit_to_canvas(draw_skeleton(frame, pose, face, overlay), side))
    finally:
        pose_tracker.close()
        face_tracker.close()
        if writer is not None:
            writer.release()
    pose_table = landmark_table(np.stack(poses), settings["landmarks"]["pose_names"],
                                ("x", "y", "z", "visibility"), fps)
    face_table = landmark_table(np.stack(faces), face_names, ("x", "y", "z"), fps)
    return pose_table, face_table


def write_landmark_tables(cfg, video, pose_table, face_table):
    outputs = cfg["pose"]["outputs"]
    directory = pose_path(cfg, outputs["landmarks_subdir"])
    directory.mkdir(parents=True, exist_ok=True)
    pose_table.to_csv(directory / f"{video}{outputs['pose_table_suffix']}", index=False)
    face_table.to_csv(directory / f"{video}{outputs['face_table_suffix']}", index=False)


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    parser.add_argument("--video", default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    pose_model, face_model = model_paths(cfg)
    if args.video:
        videos = [Path(args.video)]
    else:
        videos = sorted(cfg["resolved"]["videos_dir"].glob(f"*{cfg['paths']['video_extension']}"))
    for video_file in videos:
        pose_table, face_table = extract_landmarks(cfg, video_file, pose_model, face_model)
        write_landmark_tables(cfg, video_file.stem, pose_table, face_table)
        print(f"{video_file.stem}: {len(pose_table)} frames")


if __name__ == "__main__":
    main()
