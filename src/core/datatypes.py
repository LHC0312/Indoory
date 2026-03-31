"""
공통 데이터 타입 정의.
ROS2 메시지 변환 없이 순수 Python/numpy로 처리.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
import numpy as np


class RobotState(Enum):
    IDLE = "idle"
    NAVIGATING = "navigating"
    GRASPING = "grasping"
    ELEVATOR = "elevator"
    DELIVERING = "delivering"
    ERROR = "error"
    CHARGING = "charging"


class FloorTransitionState(Enum):
    ON_FLOOR = "on_floor"
    APPROACHING_ELEVATOR = "approaching_elevator"
    WAITING_ELEVATOR = "waiting_elevator"
    INSIDE_ELEVATOR = "inside_elevator"
    RELOCATING = "relocating"


@dataclass
class RobotPose:
    """로봇 포즈 (2D 네비게이션용)."""
    x: float                            # meters
    y: float                            # meters
    yaw: float                          # radians
    floor: int = 1
    covariance: Optional[np.ndarray] = None  # (6, 6) EKF 공분산


@dataclass
class DeliveryTask:
    task_id: str
    from_floor: int
    from_poi: str
    to_floor: int
    to_poi: str
    item_description: str = ""
    priority: int = 0
    status: str = "pending"             # pending | in_progress | done | failed


@dataclass
class SemanticObject:
    label: str
    position_world: np.ndarray          # (3,) [x, y, z]
    floor: int
    confidence: float
    clip_feature: Optional[np.ndarray] = None   # (512,)
    track_id: Optional[int] = None
    last_seen_ts: Optional[float] = None


@dataclass
class BuildingMap:
    """다층 건물 맵 구조."""
    floors: Dict[int, "FloorMap"] = field(default_factory=dict)
    elevators: List["ElevatorInfo"] = field(default_factory=list)


@dataclass
class FloorMap:
    floor_id: int
    name: str
    map_file: str                       # .yaml (Nav2 occupancy grid)
    semantic_file: Optional[str] = None
    pois: List["POI"] = field(default_factory=list)


@dataclass
class POI:
    name: str
    x: float
    y: float
    poi_type: str                       # "delivery" | "elevator" | "pickup" | "entrance"
    floor_id: int = 0


@dataclass
class ElevatorInfo:
    elevator_id: str
    floors: List[int] = field(default_factory=list)
    button_height: float = 1.1          # meters from ground
    approach_poses: Dict[int, RobotPose] = field(default_factory=dict)
