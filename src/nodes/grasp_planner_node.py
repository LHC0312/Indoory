#!/usr/bin/env python3
"""
grasp_planner_node.py — LeRobot ACT 기반 매니퓰레이션 Action Server (Robot Server)

Action Server:
  /grasp_object  (GraspObject.action)  — 택배 잡기
  /press_button  (PressButton.action)  — 버튼 누르기 (엘레베이터)

RL augmentation:
  config/models.yaml의 lerobot_act.params.rl_augmented: true 이면
  MuJoCo MJX RL 데이터로 증강된 정책 사용.
  'rl_sac' 모델로 교체하면 순수 RL 정책 사용 가능.
"""
import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer
from sensor_msgs.msg import Image
import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.factory import ModelFactory
from core.interfaces import GraspAction, GraspResult
from core.utils.ros_helpers import imgmsg_to_numpy, depth_imgmsg_to_numpy


class GraspPlannerNode(Node):
    def __init__(self):
        super().__init__("grasp_planner_node")
        self.declare_parameter("config_path", "/ros_v4/config/models.yaml")

        config_path = self.get_parameter("config_path").value
        self.factory = ModelFactory(config_path)
        self.planner = self.factory.create("grasp_planning")

        info = self.planner.get_model_info()
        rl_aug = self.planner.get_rl_augmented()
        self.get_logger().info(
            f"[GraspPlanner] 모델={info.get('name','?')} RL증강={rl_aug}"
        )

        self._latest_rgb: np.ndarray = None
        self._latest_depth: np.ndarray = None

        from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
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

        from delivery_robot_msgs.action import GraspObject
        self._grasp_server = ActionServer(
            self, GraspObject, "/grasp_object", self._handle_grasp
        )

        self.get_logger().info("[GraspPlanner] Action Server 준비 완료")

    def _cb_rgb(self, msg: Image) -> None:
        self._latest_rgb = imgmsg_to_numpy(msg)

    def _cb_depth(self, msg: Image) -> None:
        self._latest_depth = depth_imgmsg_to_numpy(msg)

    async def _handle_grasp(self, goal_handle):
        from delivery_robot_msgs.action import GraspObject
        goal = goal_handle.request
        feedback = GraspObject.Feedback()
        result = GraspObject.Result()

        self.get_logger().info(f"[GraspPlanner] 잡기 시작: {goal.object_label}")

        # Phase 1: 탐지
        feedback.phase = "detecting"
        feedback.progress = 0.1
        goal_handle.publish_feedback(feedback)

        if self._latest_rgb is None or self._latest_depth is None:
            result.success = False
            result.message = "이미지 없음"
            goal_handle.abort()
            return result

        # Phase 2: 그립 포즈 계획
        feedback.phase = "planning"
        feedback.progress = 0.3
        goal_handle.publish_feedback(feedback)

        # TODO: YOLO-World로 bbox 탐지 후 plan_grasp 호출
        # 현재는 target_bbox를 hint에서 추정
        target_bbox = np.array([0, 0, 100, 100])  # 플레이스홀더

        grasp_pose = self.planner.plan_grasp(
            self._latest_rgb,
            self._latest_depth,
            target_bbox,
            arm=goal.arm if goal.arm else "right",
        )

        if grasp_pose is None:
            result.success = False
            result.message = "그립 포즈 계획 실패"
            goal_handle.abort()
            return result

        # Phase 3: 접근
        feedback.phase = "approaching"
        feedback.progress = 0.5
        goal_handle.publish_feedback(feedback)

        # Phase 4: LeRobot ACT 실행
        feedback.phase = "grasping"
        feedback.progress = 0.7
        goal_handle.publish_feedback(feedback)

        obs = {
            "rgb": self._latest_rgb,
            "depth": self._latest_depth,
            "joint_pos": np.zeros(6),   # TODO: 실제 조인트 상태
            "target_pose": grasp_pose.position,
        }
        grasp_result: GraspResult = self.planner.execute_policy(obs, GraspAction.GRASP)

        # Phase 5: 검증
        feedback.phase = "verifying"
        feedback.progress = 0.9
        goal_handle.publish_feedback(feedback)

        result.success = grasp_result.success
        result.message = grasp_result.error_message if not grasp_result.success else "잡기 성공"
        result.grasp_quality = float(grasp_pose.quality)

        if grasp_result.success:
            goal_handle.succeed()
        else:
            goal_handle.abort()

        self.get_logger().info(f"[GraspPlanner] 완료: {result.success} — {result.message}")
        return result


def main(args=None):
    rclpy.init(args=args)
    node = GraspPlannerNode()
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
