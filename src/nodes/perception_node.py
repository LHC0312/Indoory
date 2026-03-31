#!/usr/bin/env python3
"""
perception_node.py — DA3 통합 Perception 노드 (GPU Server 실행)

구독:  /camera/image_raw  (sensor_msgs/Image)
발행:  /perception/depth  (sensor_msgs/Image, 32FC1)
       /perception/pose   (nav_msgs/Odometry)
       /perception/cloud  (sensor_msgs/PointCloud2)
       /perception/intrinsics (sensor_msgs/CameraInfo)

ModelFactory를 통해 DA3 ↔ MASt3R-SLAM 런타임 교체 가능.
EKF 노드가 /perception/pose를 오도메트리 소스로 사용.
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image, CameraInfo, PointCloud2
from nav_msgs.msg import Odometry
from geometry_msgs.msg import PoseWithCovariance
import numpy as np
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.factory import ModelFactory
from core.interfaces import UnifiedResult
from core.utils.ros_helpers import imgmsg_to_numpy, numpy_to_imgmsg
from core.utils.tf_utils import se3_to_ros_pose


class PerceptionNode(Node):
    def __init__(self):
        super().__init__("perception_node")
        self.declare_parameter("config_path", "/ros_v4/config/models.yaml")

        config_path = self.get_parameter("config_path").value
        self.factory = ModelFactory(config_path)
        self.slam = self.factory.create("unified_slam")

        model_info = self.slam.get_model_info()
        self.get_logger().info(f"[Perception] 모델 로드 완료: {model_info}")

        # QoS
        sensor_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        best_effort_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
        )

        # 구독
        self.sub_rgb = self.create_subscription(
            Image, "/camera/image_raw", self._cb_rgb, sensor_qos
        )

        # 발행
        self.pub_depth = self.create_publisher(Image, "/perception/depth", best_effort_qos)
        self.pub_pose = self.create_publisher(Odometry, "/perception/pose", best_effort_qos)
        self.pub_cloud = self.create_publisher(PointCloud2, "/perception/cloud", best_effort_qos)
        self.pub_info = self.create_publisher(CameraInfo, "/perception/intrinsics", best_effort_qos)

        # AI 모델 교체 서비스 (Admin Web → 런타임 교체)
        from delivery_robot_msgs.srv import SwitchAIModel
        self.srv_switch = self.create_service(
            SwitchAIModel, "/perception/switch_model", self._cb_switch_model
        )

        self._frame_count = 0
        self._last_log_time = time.time()
        self.get_logger().info("[Perception] 노드 준비 완료")

    def _cb_rgb(self, msg: Image) -> None:
        try:
            rgb = imgmsg_to_numpy(msg)
            result: UnifiedResult = self.slam.process_frame(rgb)

            stamp = msg.header.stamp

            # depth 발행
            depth_msg = numpy_to_imgmsg(result.depth_map.astype(np.float32), "32FC1", stamp)
            depth_msg.header.frame_id = "camera_optical_frame"
            self.pub_depth.publish(depth_msg)

            # pose → Odometry 발행
            odom_msg = self._result_to_odometry(result, stamp)
            self.pub_pose.publish(odom_msg)

            # CameraInfo (intrinsics) 발행
            info_msg = self._result_to_camera_info(result, stamp, msg.header.frame_id)
            self.pub_info.publish(info_msg)

            # PointCloud (5Hz throttle)
            self._frame_count += 1
            if self._frame_count % 6 == 0:
                cloud = result.to_point_cloud()
                if cloud is not None and len(cloud) > 0:
                    cloud_msg = self._numpy_to_pointcloud2(cloud, stamp)
                    self.pub_cloud.publish(cloud_msg)

            # 로그 (1Hz)
            if time.time() - self._last_log_time > 1.0:
                self.get_logger().debug(
                    f"[Perception] frame={self._frame_count} "
                    f"depth_range=[{result.depth_map.min():.2f},{result.depth_map.max():.2f}]m"
                )
                self._last_log_time = time.time()

        except Exception as e:
            self.get_logger().error(f"[Perception] 처리 오류: {e}")

    def _result_to_odometry(self, result: UnifiedResult, stamp) -> Odometry:
        msg = Odometry()
        msg.header.stamp = stamp
        msg.header.frame_id = "odom"
        msg.child_frame_id = "camera_optical_frame"
        pose_dict = se3_to_ros_pose(result.camera_pose)
        msg.pose.pose.position.x = pose_dict["position"]["x"]
        msg.pose.pose.position.y = pose_dict["position"]["y"]
        msg.pose.pose.position.z = pose_dict["position"]["z"]
        msg.pose.pose.orientation.x = pose_dict["orientation"]["x"]
        msg.pose.pose.orientation.y = pose_dict["orientation"]["y"]
        msg.pose.pose.orientation.z = pose_dict["orientation"]["z"]
        msg.pose.pose.orientation.w = pose_dict["orientation"]["w"]
        cov = self.slam.get_pose_covariance()
        if cov is not None:
            msg.pose.covariance = cov.flatten().tolist()
        return msg

    def _result_to_camera_info(self, result: UnifiedResult, stamp, frame_id: str) -> CameraInfo:
        msg = CameraInfo()
        msg.header.stamp = stamp
        msg.header.frame_id = "camera_optical_frame"
        msg.height = result.height
        msg.width = result.width
        K = result.intrinsics
        msg.k = K.flatten().tolist()
        return msg

    def _numpy_to_pointcloud2(self, points: np.ndarray, stamp) -> PointCloud2:
        import sensor_msgs_py.point_cloud2 as pc2
        from std_msgs.msg import Header
        header = Header()
        header.stamp = stamp
        header.frame_id = "map"
        cloud_msg = pc2.create_cloud_xyz32(header, points.tolist())
        return cloud_msg

    def _cb_switch_model(self, request, response):
        try:
            prev = self.factory.get_active_model("unified_slam")
            self.slam = self.factory.switch_model("unified_slam", request.model_name)
            response.success = True
            response.previous_model = prev
            response.current_model = request.model_name
            response.message = f"전환 완료: {prev} → {request.model_name}"
            self.get_logger().info(response.message)
        except Exception as e:
            response.success = False
            response.message = str(e)
            self.get_logger().error(f"[Perception] 모델 전환 실패: {e}")
        return response


def main(args=None):
    rclpy.init(args=args)
    node = PerceptionNode()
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
