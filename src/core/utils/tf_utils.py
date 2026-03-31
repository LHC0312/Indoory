"""TF / SE3 변환 유틸리티."""
import numpy as np
from typing import Tuple


def se3_to_xyzrpy(T: np.ndarray) -> Tuple[float, float, float, float, float, float]:
    """(4,4) SE3 → (x, y, z, roll, pitch, yaw)."""
    x, y, z = T[:3, 3]
    R = T[:3, :3]
    pitch = np.arcsin(-R[2, 0])
    roll = np.arctan2(R[2, 1], R[2, 2])
    yaw = np.arctan2(R[1, 0], R[0, 0])
    return float(x), float(y), float(z), float(roll), float(pitch), float(yaw)


def pose_to_xyyaw(T: np.ndarray) -> Tuple[float, float, float]:
    """(4,4) SE3 → (x, y, yaw) 2D nav 포즈."""
    x, y, z = T[:3, 3]
    yaw = np.arctan2(T[1, 0], T[0, 0])
    return float(x), float(y), float(yaw)


def xyzrpy_to_se3(x, y, z, roll, pitch, yaw) -> np.ndarray:
    """(x,y,z,r,p,y) → (4,4) SE3."""
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)
    R = np.array([
        [cy*cp, cy*sp*sr - sy*cr, cy*sp*cr + sy*sr],
        [sy*cp, sy*sp*sr + cy*cr, sy*sp*cr - cy*sr],
        [-sp,   cp*sr,             cp*cr],
    ])
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = [x, y, z]
    return T


def se3_to_ros_pose(T: np.ndarray) -> dict:
    """(4,4) SE3 → ROS geometry_msgs/Pose 딕셔너리."""
    from scipy.spatial.transform import Rotation
    R = Rotation.from_matrix(T[:3, :3])
    q = R.as_quat()  # [x, y, z, w]
    return {
        "position": {"x": T[0, 3], "y": T[1, 3], "z": T[2, 3]},
        "orientation": {"x": q[0], "y": q[1], "z": q[2], "w": q[3]},
    }


def ros_pose_to_se3(pose: dict) -> np.ndarray:
    """ROS geometry_msgs/Pose 딕셔너리 → (4,4) SE3."""
    from scipy.spatial.transform import Rotation
    p = pose["position"]
    o = pose["orientation"]
    q = [o["x"], o["y"], o["z"], o["w"]]
    R = Rotation.from_quat(q).as_matrix()
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = [p["x"], p["y"], p["z"]]
    return T
