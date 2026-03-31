"""
core/interfaces — 모든 AI 모듈의 추상 인터페이스 (Strategy 패턴)
모델 교체 시 이 인터페이스만 구현하면 됨.
"""
from .unified_slam import UnifiedSLAMBase, UnifiedResult
from .object_detector import ObjectDetectorBase, Detection2D, Detection3D
from .segmentor import SegmentorBase, SegmentResult
from .place_recognizer import PlaceRecognizerBase, PlaceMatch
from .feature_matcher import FeatureMatcherBase, MatchResult
from .grasp_planner import GraspPlannerBase, GraspPose, GraspResult

__all__ = [
    "UnifiedSLAMBase", "UnifiedResult",
    "ObjectDetectorBase", "Detection2D", "Detection3D",
    "SegmentorBase", "SegmentResult",
    "PlaceRecognizerBase", "PlaceMatch",
    "FeatureMatcherBase", "MatchResult",
    "GraspPlannerBase", "GraspPose", "GraspResult",
]
