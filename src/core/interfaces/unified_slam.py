"""
UnifiedSLAMBase — Depth + Pose 통합 모델 인터페이스

DA3, MASt3R-SLAM, VGGT 등을 동일하게 교체 가능.
v4 핵심: 단일 모델이 depth + camera_pose + intrinsics 동시 추정.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import numpy as np


@dataclass
class UnifiedResult:
    """DA3 등 통합 SLAM 모델의 단일 프레임 결과."""
    depth_map: np.ndarray           # (H, W) float32, 단위: meters
    camera_pose: np.ndarray         # (4, 4) SE3 변환 행렬 (world ← camera)
    intrinsics: np.ndarray          # (3, 3) K matrix (fx,fy,cx,cy)
    confidence: np.ndarray          # (H, W) float32, 0~1 (depth 신뢰도)
    point_cloud: Optional[np.ndarray] = None   # (N, 3) world 좌표
    ray_map: Optional[np.ndarray] = None       # (H, W, 3) DA3 특유 ray map
    timestamp: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def height(self) -> int:
        return self.depth_map.shape[0]

    @property
    def width(self) -> int:
        return self.depth_map.shape[1]

    def to_point_cloud(self) -> np.ndarray:
        """depth_map + intrinsics → back-projection으로 point cloud 생성."""
        if self.point_cloud is not None:
            return self.point_cloud
        H, W = self.depth_map.shape
        fx = self.intrinsics[0, 0]
        fy = self.intrinsics[1, 1]
        cx = self.intrinsics[0, 2]
        cy = self.intrinsics[1, 2]
        u, v = np.meshgrid(np.arange(W), np.arange(H))
        valid = self.depth_map > 0
        z = self.depth_map[valid]
        x = (u[valid] - cx) * z / fx
        y = (v[valid] - cy) * z / fy
        pts_cam = np.stack([x, y, z, np.ones_like(z)], axis=1)  # (N,4)
        pts_world = (self.camera_pose @ pts_cam.T).T[:, :3]
        return pts_world


class UnifiedSLAMBase(ABC):
    """
    Depth + Pose 통합 모델 추상 클래스.

    구현 클래스: DA3Adapter, MASt3RSLAMAdapter, VGGTAdapter, DPVSLAMAdapter
    """

    @abstractmethod
    def initialize(self, config: dict) -> None:
        """모델 로드 및 초기화. config는 models.yaml의 params 섹션."""
        ...

    @abstractmethod
    def process_frame(self, rgb: np.ndarray) -> UnifiedResult:
        """
        단일 RGB 프레임 처리 (온라인 모드).

        Args:
            rgb: (H, W, 3) uint8 BGR or RGB
        Returns:
            UnifiedResult
        """
        ...

    @abstractmethod
    def process_sequence(self, frames: List[np.ndarray]) -> List[UnifiedResult]:
        """
        프레임 시퀀스 처리 (오프라인 매핑 모드).
        배치 처리로 정확도 향상.
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict:
        """모델 이름, 버전, 지원 기능 등 메타데이터."""
        ...

    def reset(self) -> None:
        """SLAM 상태 초기화 (예: 층 전환 후 재로컬라이제이션)."""
        pass

    def cleanup(self) -> None:
        """GPU 메모리 해제 등 정리."""
        pass

    def get_pose_covariance(self) -> Optional[np.ndarray]:
        """(6, 6) 포즈 공분산 (EKF 입력용). 미지원 시 None."""
        return None
