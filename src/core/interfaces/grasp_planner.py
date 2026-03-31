"""
GraspPlannerBase — 매니퓰레이션 정책 인터페이스

LeRobot ACT (빠른 잡기, 10~30 데모), Diffusion Policy (복잡한 조작) 지원.
RL 보조: MuJoCo MJX로 학습된 정책도 이 인터페이스로 래핑 가능.

역할 분담:
  - 접근 (Approach): MoveIt2 (충돌 회피 경로)
  - 잡기 (Grasp):    GraspPlannerBase (LeRobot ACT)
  - 누르기 (Press):  MoveIt2 (정확한 위치 + force control)
  - 배치 (Place):    GraspPlannerBase (LeRobot ACT)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum
import numpy as np


class GraspAction(Enum):
    GRASP = "grasp"         # 택배 잡기
    PLACE = "place"         # 택배 놓기
    PRESS = "press"         # 버튼 누르기
    HANDOVER = "handover"   # 물체 전달


@dataclass
class GraspPose:
    """그립 포즈 후보."""
    position: np.ndarray        # (3,) world 좌표 [x, y, z]
    orientation: np.ndarray     # (4,) quaternion [x, y, z, w]
    quality: float              # 0~1 그립 품질 점수
    gripper_width: float = 0.0  # 그리퍼 열기 폭 (meters)
    approach_vector: Optional[np.ndarray] = None  # (3,) 접근 방향


@dataclass
class GraspResult:
    """매니퓰레이션 실행 결과."""
    success: bool
    action: GraspAction
    joint_trajectory: Optional[List[np.ndarray]] = None  # [(N_joints,)] 조인트 궤적
    grasp_pose: Optional[GraspPose] = None
    error_message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class GraspPlannerBase(ABC):
    """
    매니퓰레이션 정책 추상 클래스.

    구현: LeRobotACTAdapter, LeRobotDiffusionAdapter, HeuristicGraspAdapter
    RL 보조: RLGraspAdapter (MuJoCo MJX로 학습된 SAC 정책 래핑)
    """

    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def plan_grasp(
        self,
        rgb: np.ndarray,
        depth: np.ndarray,
        target_bbox: np.ndarray,
        arm: str = "right",
    ) -> Optional[GraspPose]:
        """
        시각 정보로 그립 포즈 계획.
        Args:
            rgb: (H, W, 3) uint8
            depth: (H, W) float32 meters
            target_bbox: (4,) xyxy pixels
            arm: "left" | "right"
        """
        ...

    @abstractmethod
    def execute_policy(
        self,
        observations: Dict[str, np.ndarray],
        action: GraspAction,
    ) -> GraspResult:
        """
        학습된 정책 실행 (LeRobot ACT inference).
        Args:
            observations: {"rgb": ..., "depth": ..., "joint_pos": ..., "target_pose": ...}
            action: 수행할 액션 종류
        """
        ...

    @abstractmethod
    def get_model_info(self) -> dict: ...

    def get_rl_augmented(self) -> bool:
        """RL augmentation 데이터로 학습된 정책 여부."""
        return False

    def cleanup(self) -> None:
        pass
