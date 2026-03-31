"""
ObjectDetectorBase — Open-vocabulary 2D/3D 객체 탐지 인터페이스

YOLO-World (15ms 실시간), Grounded SAM 2 (정밀), Florence-2 지원.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional
import numpy as np


@dataclass
class Detection2D:
    label: str
    confidence: float
    bbox_xyxy: np.ndarray           # (4,) [x1, y1, x2, y2] pixels
    track_id: Optional[int] = None  # 비디오 추적 시 사용


@dataclass
class Detection3D:
    label: str
    confidence: float
    position_world: np.ndarray      # (3,) world 좌표 [x, y, z] meters
    bbox_3d: Optional[np.ndarray] = None  # (8, 3) 3D bbox 코너
    track_id: Optional[int] = None
    floor: Optional[int] = None


class ObjectDetectorBase(ABC):
    """
    Open-vocabulary 객체 탐지 추상 클래스.

    구현: YOLOWorldAdapter, GroundedSAM2Adapter, Florence2Adapter
    """

    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def detect(self, rgb: np.ndarray, labels: Optional[List[str]] = None) -> List[Detection2D]:
        """
        Args:
            rgb: (H, W, 3) uint8
            labels: 텍스트 프롬프트 목록. None이면 기본 레이블 사용.
        Returns:
            탐지 결과 목록 (내림차순 confidence 정렬)
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict: ...

    def detect_3d(
        self,
        rgb: np.ndarray,
        depth: np.ndarray,
        intrinsics: np.ndarray,
        camera_pose: np.ndarray,
        labels: Optional[List[str]] = None,
    ) -> List[Detection3D]:
        """
        2D 탐지 결과 + depth → 3D 위치 추정.
        기본 구현 제공 (서브클래스에서 오버라이드 가능).
        """
        detections_2d = self.detect(rgb, labels)
        results = []
        fx = intrinsics[0, 0]
        fy = intrinsics[1, 1]
        cx = intrinsics[0, 2]
        cy = intrinsics[1, 2]
        for det in detections_2d:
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
                    results.append(Detection3D(
                        label=det.label,
                        confidence=det.confidence,
                        position_world=pt_world,
                        track_id=det.track_id,
                    ))
        return results

    def cleanup(self) -> None:
        pass
