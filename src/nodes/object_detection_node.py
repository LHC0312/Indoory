#!/usr/bin/env python3
"""
object_detection_node.py — YOLO-World 실시간 객체 탐지 노드 (GPU Server)

구독:  /camera/image_raw
       /perception/depth
       /perception/intrinsics
발행:  /semantic/detections  (vision_msgs/Detection3DArray)
       /detection/visualization (Image, 시각화)
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image, CameraInfo
from vision_msgs.msg import Detection3DArray, Detection3D, BoundingBox3D
from geometry_msgs.msg import Pose, Vector3
import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.factory import ModelFactory
from core.interfaces import Detection3D as Det3D
from core.utils.ros_helpers import imgmsg_to_numpy, depth_imgmsg_to_numpy, numpy_to_imgmsg
from core.utils.tf_utils import se3_to_ros_pose


class ObjectDetectionNode(Node):
    def __init__(self):
        super().__init__("object_detection_node")
        self.declare_parameter("config_path", "/ros_v4/config/models.yaml")

        config_path = self.get_parameter("config_path").value
        self.factory = ModelFactory(config_path)
        self.detector = self.factory.create("object_detection")

        # 최신 depth/intrinsics 캐시
        self._latest_depth: np.ndarray = None
        self._latest_intrinsics: np.ndarray = None
        self._latest_camera_pose: np.ndarray = np.eye(4)

        sensor_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.sub_rgb = self.create_subscription(
            Image, "/camera/image_raw", self._cb_rgb, sensor_qos
        )
        self.sub_depth = self.create_subscription(
            Image, "/perception/depth", self._cb_depth, sensor_qos
        )
        self.sub_info = self.create_subscription(
            CameraInfo, "/perception/intrinsics", self._cb_info, sensor_qos
        )

        self.pub_det = self.create_publisher(Detection3DArray, "/semantic/detections", 10)
        self.pub_vis = self.create_publisher(Image, "/detection/visualization", sensor_qos)

        self.get_logger().info("[Detection] YOLO-World 노드 준비 완료")

    def _cb_depth(self, msg: Image) -> None:
        self._latest_depth = depth_imgmsg_to_numpy(msg)

    def _cb_info(self, msg: CameraInfo) -> None:
        K = np.array(msg.k).reshape(3, 3)
        self._latest_intrinsics = K

    def _cb_rgb(self, msg: Image) -> None:
        if self._latest_depth is None or self._latest_intrinsics is None:
            return
        try:
            rgb = imgmsg_to_numpy(msg)
            detections = self.detector.detect_3d(
                rgb,
                self._latest_depth,
                self._latest_intrinsics,
                self._latest_camera_pose,
            )
            det_array = self._to_detection3d_array(detections, msg.header.stamp)
            self.pub_det.publish(det_array)

            # 시각화
            vis = self._draw_detections(rgb, detections)
            self.pub_vis.publish(numpy_to_imgmsg(vis, "bgr8", msg.header.stamp))

        except Exception as e:
            self.get_logger().error(f"[Detection] 오류: {e}")

    def _to_detection3d_array(self, detections, stamp) -> Detection3DArray:
        arr = Detection3DArray()
        arr.header.stamp = stamp
        arr.header.frame_id = "map"
        for det in detections:
            d = Detection3D()
            d.bbox.center.position.x = float(det.position_world[0])
            d.bbox.center.position.y = float(det.position_world[1])
            d.bbox.center.position.z = float(det.position_world[2])
            result = d.results.add()
            result.hypothesis.class_id = det.label
            result.hypothesis.score = float(det.confidence)
            arr.detections.append(d)
        return arr

    def _draw_detections(self, rgb: np.ndarray, detections) -> np.ndarray:
        import cv2
        vis = rgb.copy()
        for det in detections:
            label = f"{det.label} ({det.confidence:.2f})"
            p = det.position_world
            text = f"{label} [{p[0]:.1f},{p[1]:.1f},{p[2]:.1f}]m"
            cv2.putText(vis, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        return vis


def main(args=None):
    rclpy.init(args=args)
    node = ObjectDetectionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.factory.cleanup_all()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
