"""
SegmentorBase — 인스턴스 세그멘테이션 인터페이스

Grounded SAM 2 (텍스트 프롬프트 + 비디오 추적), SAM 2 (마스크 전용) 지원.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Union
import numpy as np


@dataclass
class SegmentResult:
    label: str
    confidence: float
    mask: np.ndarray                    # (H, W) bool
    bbox_xyxy: np.ndarray               # (4,) pixels
    track_id: Optional[int] = None
    clip_feature: Optional[np.ndarray] = None  # (512,) CLIP embedding


class SegmentorBase(ABC):
    """
    세그멘테이션 추상 클래스.

    구현: GroundedSAM2Adapter, SAM2Adapter
    """

    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def segment(
        self,
        rgb: np.ndarray,
        prompts: Optional[List[str]] = None,
    ) -> List[SegmentResult]:
        """
        Args:
            rgb: (H, W, 3) uint8
            prompts: 텍스트 프롬프트 (Grounded SAM 2용). None이면 전체 세그멘테이션.
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict: ...

    def segment_from_boxes(
        self,
        rgb: np.ndarray,
        boxes_xyxy: np.ndarray,
    ) -> List[SegmentResult]:
        """bbox → 마스크 정제 (SAM 2 스타일). 미지원 시 NotImplementedError."""
        raise NotImplementedError

    def update_tracking(self, rgb: np.ndarray) -> List[SegmentResult]:
        """비디오 추적 업데이트 (SAM 2 video predictor). 미지원 시 NotImplementedError."""
        raise NotImplementedError

    def cleanup(self) -> None:
        pass
