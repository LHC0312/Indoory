"""이미지 처리 유틸리티."""
import numpy as np
import cv2


def bgr_to_rgb(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def resize_with_pad(image: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    """종횡비 유지 리사이즈 후 패딩."""
    h, w = image.shape[:2]
    scale = min(target_h / h, target_w / w)
    new_h, new_w = int(h * scale), int(w * scale)
    resized = cv2.resize(image, (new_w, new_h))
    pad_h = (target_h - new_h) // 2
    pad_w = (target_w - new_w) // 2
    if len(image.shape) == 3:
        padded = np.zeros((target_h, target_w, image.shape[2]), dtype=image.dtype)
    else:
        padded = np.zeros((target_h, target_w), dtype=image.dtype)
    padded[pad_h:pad_h + new_h, pad_w:pad_w + new_w] = resized
    return padded


def depth_to_colormap(depth: np.ndarray, max_depth: float = 10.0) -> np.ndarray:
    """depth map → 시각화용 BGR 컬러맵."""
    normalized = np.clip(depth / max_depth, 0, 1)
    colored = cv2.applyColorMap((normalized * 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    return colored
