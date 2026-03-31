"""
FeatureMatcherBase — 특징점 매칭 인터페이스

LightGlue + SuperPoint 조합 (업계 표준). Global localization 2단계.
VPR 후보 → 정밀 2D-3D 매칭 → PnP로 6-DoF pose 추정.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np


@dataclass
class MatchResult:
    keypoints0: np.ndarray          # (N, 2) 쿼리 이미지 키포인트
    keypoints1: np.ndarray          # (M, 2) 참조 이미지 키포인트
    matches: np.ndarray             # (K, 2) 매칭 인덱스 쌍 [idx0, idx1]
    match_scores: np.ndarray        # (K,) 매칭 신뢰도
    num_inliers: int = 0            # RANSAC 인라이어 수


class FeatureMatcherBase(ABC):
    """
    특징점 매칭 추상 클래스.

    구현: LightGlueAdapter (SuperPoint + LightGlue)
    """

    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def match(
        self,
        image0: np.ndarray,
        image1: np.ndarray,
    ) -> MatchResult:
        """
        두 이미지 간 특징점 매칭.
        Args:
            image0: (H, W, 3) uint8 쿼리 이미지
            image1: (H, W, 3) uint8 참조 이미지
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict: ...

    def estimate_pose_pnp(
        self,
        match_result: MatchResult,
        points_3d: np.ndarray,
        intrinsics: np.ndarray,
    ) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """
        PnP RANSAC으로 6-DoF pose 추정.
        Returns: (rvec, tvec) or None if failed
        """
        import cv2
        if len(match_result.matches) < 8:
            return None
        pts_3d = points_3d[match_result.matches[:, 1]]
        pts_2d = match_result.keypoints0[match_result.matches[:, 0]]
        success, rvec, tvec, inliers = cv2.solvePnPRansac(
            pts_3d.astype(np.float64),
            pts_2d.astype(np.float64),
            intrinsics.astype(np.float64),
            None,
            flags=cv2.SOLVEPNP_EPNP,
        )
        if not success:
            return None
        match_result.num_inliers = len(inliers) if inliers is not None else 0
        return rvec, tvec

    def cleanup(self) -> None:
        pass
