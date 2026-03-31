"""ROS2 메시지 ↔ numpy 변환 헬퍼."""
import numpy as np


def imgmsg_to_numpy(msg) -> np.ndarray:
    """sensor_msgs/Image → numpy (H, W, C) uint8."""
    import cv_bridge
    bridge = cv_bridge.CvBridge()
    return bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")


def numpy_to_imgmsg(image: np.ndarray, encoding: str = "bgr8", stamp=None):
    """numpy → sensor_msgs/Image."""
    import cv_bridge
    from rclpy.time import Time
    bridge = cv_bridge.CvBridge()
    msg = bridge.cv2_to_imgmsg(image, encoding=encoding)
    if stamp is not None:
        msg.header.stamp = stamp
    return msg


def depth_imgmsg_to_numpy(msg) -> np.ndarray:
    """sensor_msgs/Image (32FC1) → (H, W) float32 meters."""
    import cv_bridge
    bridge = cv_bridge.CvBridge()
    return bridge.imgmsg_to_cv2(msg, desired_encoding="32FC1")


def scan_to_numpy(scan_msg) -> np.ndarray:
    """sensor_msgs/LaserScan → (N, 2) [angle, range] numpy."""
    import numpy as np
    angles = np.arange(
        scan_msg.angle_min,
        scan_msg.angle_max + scan_msg.angle_increment,
        scan_msg.angle_increment,
    )
    ranges = np.array(scan_msg.ranges)
    min_len = min(len(angles), len(ranges))
    return np.stack([angles[:min_len], ranges[:min_len]], axis=1)


def pointcloud2_to_numpy(msg) -> np.ndarray:
    """sensor_msgs/PointCloud2 → (N, 3) float32 xyz."""
    import sensor_msgs_py.point_cloud2 as pc2
    points = list(pc2.read_points(msg, field_names=("x", "y", "z"), skip_nans=True))
    return np.array(points, dtype=np.float32)
