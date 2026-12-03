import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision


def build_scan_detector(model_path, num_poses):
    options = mp_vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp_vision.RunningMode.IMAGE,
        num_poses=num_poses,
    )
    return mp_vision.PoseLandmarker.create_from_options(options)


def orientation_turns(points, head, left_hip, right_hip):
    hip_mid = (points[left_hip] + points[right_hip]) / 2
    dx, dy = points[head] - hip_mid
    if abs(dy) >= abs(dx):
        return 0 if dy < 0 else 2
    return 1 if dx > 0 else 3


def scan_frame(detector, frame, crop_scale, landmark_index):
    height, width = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.pose_landmarks:
        return None
    points = np.array([[lm.x * width, lm.y * height] for lm in result.pose_landmarks[0]])
    x_min, y_min = points.min(axis=0)
    x_max, y_max = points.max(axis=0)
    centre = (int(round((x_min + x_max) / 2)), int(round((y_min + y_max) / 2)))
    side = 2 * int(round(max(x_max - x_min, y_max - y_min) * crop_scale / 2))
    turns = orientation_turns(points, landmark_index["head"], landmark_index["left_hip"], landmark_index["right_hip"])
    return {"centre": centre, "side": max(side, 1), "turns": turns}


def remove_depth(frame):
    if frame.ndim == 3 and frame.shape[2] > 3:
        return np.ascontiguousarray(frame[:, :, :3])
    return frame


def crop_square_padded(frame, centre, side):
    height, width = frame.shape[:2]
    x0, y0 = centre[0] - side // 2, centre[1] - side // 2
    canvas = np.zeros((side, side, 3), dtype=frame.dtype)
    sx0, sy0 = max(x0, 0), max(y0, 0)
    sx1, sy1 = min(x0 + side, width), min(y0 + side, height)
    if sx1 > sx0 and sy1 > sy0:
        canvas[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = frame[sy0:sy1, sx0:sx1]
    return canvas


def upscale_min_side(image, min_input):
    side = image.shape[0]
    if side > min_input:
        return image
    return cv2.resize(image, (min_input + 1, min_input + 1), interpolation=cv2.INTER_CUBIC)


def apply_clahe(image, clahe):
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    lab[:, :, 0] = clahe.apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def preprocess_video(video_path, pose_cfg, pose_model_path):
    settings = pose_cfg["preprocess"]
    names = pose_cfg["landmarks"]["pose_names"]
    landmark_index = {role: names.index(name) for role, name in settings["orientation_landmarks"].items()}
    capture = cv2.VideoCapture(str(video_path))
    source_fps = capture.get(cv2.CAP_PROP_FPS)
    detector = build_scan_detector(pose_model_path, pose_cfg["mediapipe"]["num_poses"])
    clahe = cv2.createCLAHE(clipLimit=settings["clahe_clip_limit"], tileGridSize=tuple(settings["clahe_tile_grid"]))
    scan_every = max(1, int(round(settings["scan_interval_sec"] * source_fps)))
    params, output_index, index = None, 0, 0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frame = remove_depth(frame)
            if index % scan_every == 0:
                found = scan_frame(detector, frame, settings["crop_scale"], landmark_index)
                if found is not None:
                    params = found
            if index >= int(round(output_index * source_fps / settings["target_fps"])):
                height, width = frame.shape[:2]
                if params is None:
                    centre, side, turns = (width // 2, height // 2), 2 * (max(height, width) // 2), 0
                else:
                    centre, side, turns = params["centre"], params["side"], params["turns"]
                image = crop_square_padded(frame, centre, side)
                image = np.ascontiguousarray(np.rot90(image, turns))
                image = upscale_min_side(image, settings["mediapipe_min_input"])
                yield output_index, apply_clahe(image, clahe)
                output_index += 1
            index += 1
    finally:
        capture.release()
        detector.close()
