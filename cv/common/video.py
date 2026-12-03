import cv2
import numpy as np


def video_properties(path):
    capture = cv2.VideoCapture(str(path))
    properties = {
        "fps": capture.get(cv2.CAP_PROP_FPS),
        "n_frames": int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        "width": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    }
    capture.release()
    return properties


def letterbox(frame, size):
    height, width = frame.shape[:2]
    scale = size / max(height, width)
    new_height, new_width = max(1, round(height * scale)), max(1, round(width * scale))
    canvas = np.zeros((size, size, 3), np.uint8)
    top, left = (size - new_height) // 2, (size - new_width) // 2
    canvas[top:top + new_height, left:left + new_width] = cv2.resize(
        frame, (new_width, new_height), interpolation=cv2.INTER_AREA)
    return canvas
