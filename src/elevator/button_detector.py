"""
button_detector.py — 엘레베이터 버튼 인식 모듈

YOLO-World + DA3 depth로 버튼 3D 위치 추정.
MoveIt2에 타겟 포즈 전달.
"""
import numpy as np
from typing import Optional, Tuple, List
from dataclasses import dataclass
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@dataclass
class ElevatorButton:
    label: str                          # "1", "2", "3", "UP", "DOWN", "OPEN", "CLOSE"
    position_3d: np.ndarray            # (3,) world 좌표
    bbox_2d: np.ndarray                # (4,) xyxy pixels
    confidence: float
    led_on: bool = False               # 버튼 눌림 상태 (LED)


class ButtonDetector:
    """
    엘레베이터 버튼 패널 탐지.
    1. YOLO-World: "elevator button" 탐지 → bbox
    2. DA3 depth: bbox 중심 depth → 3D 좌표
    3. OCR/분류: 버튼 번호/텍스트 인식 (Florence-2 또는 PaddleOCR)
    """

    def __init__(self, detector, depth_provider):
        """
        Args:
            detector: ObjectDetectorBase 구현체 (YOLO-World)
            depth_provider: 최신 depth를 반환하는 callable
        """
        self.detector = detector
        self.depth_provider = depth_provider

    def detect_buttons(
        self,
        rgb: np.ndarray,
        depth: np.ndarray,
        intrinsics: np.ndarray,
        camera_pose: np.ndarray,
    ) -> List[ElevatorButton]:
        """버튼 패널에서 모든 버튼 탐지."""
        detections = self.detector.detect(rgb, labels=["elevator button", "floor button"])
        buttons = []

        fx = intrinsics[0, 0]
        fy = intrinsics[1, 1]
        cx = intrinsics[0, 2]
        cy = intrinsics[1, 2]

        for det in detections:
            x1, y1, x2, y2 = det.bbox_xyxy.astype(int)
            cx_px = (x1 + x2) // 2
            cy_px = (y1 + y2) // 2

            if 0 <= cy_px < depth.shape[0] and 0 <= cx_px < depth.shape[1]:
                z = float(depth[cy_px, cx_px])
                if z > 0:
                    x_cam = (cx_px - cx) * z / fx
                    y_cam = (cy_px - cy) * z / fy
                    pt_cam = np.array([x_cam, y_cam, z, 1.0])
                    pt_world = (camera_pose @ pt_cam)[:3]

                    # LED 상태 감지 (밝기로 대략 추정)
                    roi = rgb[y1:y2, x1:x2]
                    led_on = float(roi.mean()) > 200 if roi.size > 0 else False

                    buttons.append(ElevatorButton(
                        label=det.label,
                        position_3d=pt_world,
                        bbox_2d=det.bbox_xyxy,
                        confidence=det.confidence,
                        led_on=led_on,
                    ))

        return buttons

    def find_target_button(
        self,
        buttons: List[ElevatorButton],
        target_floor: int,
    ) -> Optional[ElevatorButton]:
        """목표 층 버튼 찾기."""
        target_str = str(target_floor)
        for btn in sorted(buttons, key=lambda b: -b.confidence):
            if target_str in btn.label:
                return btn
        return None

    def check_button_pressed(
        self,
        rgb: np.ndarray,
        button: ElevatorButton,
    ) -> bool:
        """버튼 눌림 확인 (LED 변화 감지)."""
        x1, y1, x2, y2 = button.bbox_2d.astype(int)
        roi = rgb[y1:y2, x1:x2]
        if roi.size == 0:
            return False
        brightness = float(roi.mean())
        return brightness > 200  # LED 켜진 상태
