"""
sensor_bridge_node.py — Sim Server ↔ Robot Server 센서 토픽 브릿지

Unity/ROS-TCP-Connector로부터 오는 /sim/* 토픽을 실제 로봇 토픽 (/camera/image_raw 등)으로
리맵핑하여 발행합니다. 시뮬 모드일 때만 활성화됩니다.

토픽 매핑:
  /sim/camera/rgb       → /camera/image_raw      (30 Hz)
  /sim/camera/depth     → /sim/depth_gt          (30 Hz, 검증용만)
  /sim/scan             → /scan                  (10 Hz)
  /sim/imu              → /imu/data              (100 Hz)
  /sim/ground_truth/pose→ /sim/gt_pose           (30 Hz, 검증용)
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy

from sensor_msgs.msg import Image, LaserScan, Imu, CameraInfo
from geometry_msgs.msg import PoseStamped


def _make_qos(depth: int = 10, reliable: bool = False) -> QoSProfile:
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=depth,
        reliability=(
            ReliabilityPolicy.RELIABLE if reliable
            else ReliabilityPolicy.BEST_EFFORT
        )
    )


class SensorBridgeNode(Node):
    """
    시뮬 토픽 → 실제 토픽 리맵핑 노드.
    subscribe / re-publish만 수행 (변환 없음).
    필요 시 여기서 타임스탬프 오프셋, 노이즈 주입 등을 추가합니다.
    """

    def __init__(self):
        super().__init__('sensor_bridge')

        sensor_qos = _make_qos(depth=5, reliable=False)
        reliable_qos = _make_qos(depth=10, reliable=True)

        # --- RGB Camera ---
        self._pub_rgb = self.create_publisher(Image, '/camera/image_raw', sensor_qos)
        self.create_subscription(
            Image, '/sim/camera/rgb',
            lambda msg: self._forward(msg, self._pub_rgb, 'rgb'),
            sensor_qos
        )

        # --- Depth (검증/costmap용, GT이므로 /sim/ 네임스페이스 유지) ---
        self._pub_depth_gt = self.create_publisher(Image, '/sim/depth_gt', sensor_qos)
        self.create_subscription(
            Image, '/sim/camera/depth',
            lambda msg: self._forward(msg, self._pub_depth_gt, 'depth_gt'),
            sensor_qos
        )

        # --- LiDAR ---
        self._pub_scan = self.create_publisher(LaserScan, '/scan', sensor_qos)
        self.create_subscription(
            LaserScan, '/sim/scan',
            lambda msg: self._forward(msg, self._pub_scan, 'scan'),
            sensor_qos
        )

        # --- IMU ---
        self._pub_imu = self.create_publisher(Imu, '/imu/data', sensor_qos)
        self.create_subscription(
            Imu, '/sim/imu',
            lambda msg: self._forward(msg, self._pub_imu, 'imu'),
            sensor_qos
        )

        # --- Ground Truth Pose (검증용) ---
        self._pub_gt = self.create_publisher(PoseStamped, '/sim/gt_pose', reliable_qos)
        self.create_subscription(
            PoseStamped, '/sim/ground_truth/pose',
            lambda msg: self._forward(msg, self._pub_gt, 'gt_pose'),
            reliable_qos
        )

        # --- CameraInfo (시뮬에서도 내보냄) ---
        self._pub_cam_info = self.create_publisher(CameraInfo, '/camera/camera_info', reliable_qos)
        self.create_subscription(
            CameraInfo, '/sim/camera/camera_info',
            lambda msg: self._forward(msg, self._pub_cam_info, 'cam_info'),
            reliable_qos
        )

        # 메시지 카운터 (로그 throttling용)
        self._counts: dict[str, int] = {}
        self.get_logger().info('SensorBridgeNode ready — remapping /sim/* → robot topics')

    def _forward(self, msg, publisher, label: str):
        """stamp를 현재 시간으로 갱신한 뒤 re-publish."""
        msg.header.stamp = self.get_clock().now().to_msg()
        publisher.publish(msg)

        self._counts[label] = self._counts.get(label, 0) + 1
        if self._counts[label] % 300 == 0:
            self.get_logger().debug(
                f'[bridge] {label}: {self._counts[label]} msgs forwarded'
            )


def main():
    rclpy.init()
    node = SensorBridgeNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
