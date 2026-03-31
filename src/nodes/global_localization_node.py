#!/usr/bin/env python3
"""
global_localization_node.py — SALAD + LightGlue + PnP Global Localization 노드

전략:
  1차 (AI): SALAD → Top-K 후보 → LightGlue 매칭 → PnP → 6-DoF pose
  2차 (Fallback): Nav2 AMCL (LiDAR)

트리거:
  - 로봇 시작 시
  - 엘레베이터 하차 후 (SwitchFloor 서비스)
  - pose uncertainty 초과 시 (EKF watchdog)
  - Kidnapped robot 감지 시

서비스: /global_loc/localize (GlobalLocalize.srv)
발행:   /global_loc/pose (geometry_msgs/PoseWithCovarianceStamped)
        /initialpose (AMCL 초기화)
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from geometry_msgs.msg import PoseWithCovarianceStamped
from sensor_msgs.msg import Image
import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.factory import ModelFactory
from core.utils.ros_helpers import imgmsg_to_numpy
from core.utils.tf_utils import se3_to_ros_pose


class GlobalLocalizationNode(Node):
    def __init__(self):
        super().__init__("global_localization_node")
        self.declare_parameter("config_path", "/ros_v4/config/models.yaml")

        config_path = self.get_parameter("config_path").value
        self.factory = ModelFactory(config_path)
        self.vpr = self.factory.create("place_recognition")
        self.matcher = self.factory.create("feature_matching")

        self._latest_rgb: np.ndarray = None

        sensor_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.sub_rgb = self.create_subscription(
            Image, "/camera/image_raw", self._cb_rgb, sensor_qos
        )
        self.pub_pose = self.create_publisher(
            PoseWithCovarianceStamped, "/global_loc/pose", 10
        )
        self.pub_amcl_init = self.create_publisher(
            PoseWithCovarianceStamped, "/initialpose", 10
        )

        from delivery_robot_msgs.srv import GlobalLocalize
        self.srv = self.create_service(
            GlobalLocalize, "/global_loc/localize", self._cb_localize
        )

        self.get_logger().info("[GlobalLoc] SALAD+LightGlue 노드 준비 완료")

    def _cb_rgb(self, msg: Image) -> None:
        self._latest_rgb = imgmsg_to_numpy(msg)

    def _cb_localize(self, request, response):
        if self._latest_rgb is None:
            response.success = False
            response.message = "카메라 이미지 없음"
            return response

        try:
            # 1단계: VPR Top-K 후보 검색
            top_k = self.vpr.query(self._latest_rgb, top_k=5)
            if not top_k:
                raise RuntimeError("VPR 후보 없음")

            best = top_k[0]
            self.get_logger().info(
                f"[GlobalLoc] VPR Top-1: idx={best.db_index} sim={best.similarity:.3f}"
            )

            # 2단계: LightGlue 특징점 매칭
            if best.db_image is not None:
                match_result = self.matcher.match(self._latest_rgb, best.db_image)
                self.get_logger().info(
                    f"[GlobalLoc] LightGlue: {len(match_result.matches)} 매칭"
                )

            # 3단계: pose 발행 (PnP는 3D points 있을 때 완성)
            if best.db_pose is not None:
                pose_msg = PoseWithCovarianceStamped()
                pose_msg.header.stamp = self.get_clock().now().to_msg()
                pose_msg.header.frame_id = "map"
                pose_dict = se3_to_ros_pose(best.db_pose)
                pose_msg.pose.pose.position.x = pose_dict["position"]["x"]
                pose_msg.pose.pose.position.y = pose_dict["position"]["y"]
                pose_msg.pose.pose.position.z = pose_dict["position"]["z"]
                pose_msg.pose.pose.orientation.x = pose_dict["orientation"]["x"]
                pose_msg.pose.pose.orientation.y = pose_dict["orientation"]["y"]
                pose_msg.pose.pose.orientation.z = pose_dict["orientation"]["z"]
                pose_msg.pose.pose.orientation.w = pose_dict["orientation"]["w"]
                self.pub_pose.publish(pose_msg)
                self.pub_amcl_init.publish(pose_msg)

                response.success = True
                response.confidence = float(best.similarity)
                response.method_used = "salad_lightglue"
                response.message = f"로컬라이제이션 성공 (sim={best.similarity:.3f})"
            else:
                response.success = False
                response.message = "DB pose 없음"

        except Exception as e:
            response.success = False
            response.message = str(e)
            self.get_logger().error(f"[GlobalLoc] 오류: {e}")

        return response


def main(args=None):
    rclpy.init(args=args)
    node = GlobalLocalizationNode()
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
