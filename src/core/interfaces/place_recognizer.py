"""
PlaceRecognizerBase — Visual Place Recognition (VPR) 인터페이스

SALAD (실내 최고 성능), AnyLoc (zero-shot) 지원.
Global localization의 1단계 후보 검색에 사용.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class PlaceMatch:
    db_index: int                       # 데이터베이스 내 인덱스
    db_pose: Optional[np.ndarray]       # (4, 4) 해당 위치의 ground truth pose
    similarity: float                   # 유사도 점수 (높을수록 좋음)
    db_image: Optional[np.ndarray] = None  # 시각화용


class PlaceRecognizerBase(ABC):
    """
    VPR 추상 클래스.

    구현: SALADAdapter, AnyLocAdapter
    """

    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def build_database(self, images: List[np.ndarray], poses: List[np.ndarray]) -> None:
        """
        맵핑 시 레퍼런스 DB 구축.
        Args:
            images: [(H, W, 3) uint8] 레퍼런스 이미지들
            poses: [(4, 4)] 각 이미지의 world pose
        """
        ...

    @abstractmethod
    def query(self, image: np.ndarray, top_k: int = 5) -> List[PlaceMatch]:
        """
        쿼리 이미지 → 가장 유사한 장소 Top-K 반환.
        Global localization 1단계.
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict: ...

    def save_database(self, path: str) -> None:
        """맵 데이터베이스 저장 (선택적)."""
        raise NotImplementedError

    def load_database(self, path: str) -> None:
        """맵 데이터베이스 로드 (선택적)."""
        raise NotImplementedError

    def cleanup(self) -> None:
        pass
