#!/usr/bin/env python3
"""
elevator_manager_node.py — 엘레베이터 전용 상태 머신 노드

상태:
  IDLE → APPROACHING → CALL_BUTTON → WAITING → ENTERING
  → PRESSING_FLOOR → RIDING → ARRIVED → EXITING → RELOCATING → DONE

Action Server: /ride_elevator (RideElevator.action)
구독: /elevator/status (ElevatorStatus.msg)
발행: /elevator/status_request (floor 호출)
"""
import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer
from enum import Enum, auto
import sys, os
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class ElevatorState(Enum):
    IDLE = auto()
    APPROACHING = auto()        # 엘레베이터 앞으로 이동
    CALL_BUTTON = auto()        # 호출 버튼 누르기
    WAITING = auto()            # 엘레베이터 오기 기다리기
    ENTERING = auto()           # 탑승
    PRESSING_FLOOR = auto()     # 목표 층 버튼 누르기
    RIDING = auto()             # 이동 중
    EXITING = auto()            # 하차
    RELOCATING = auto()         # 새 층 로컬라이제이션
    DONE = auto()
    FAILED = auto()


class ElevatorManagerNode(Node):
    def __init__(self):
        super().__init__("elevator_manager_node")
        self.declare_parameter("config_path", "/ros_v4/config/building.yaml")

        config_path = self.get_parameter("config_path").value
        with open(config_path) as f:
            self.building_cfg = yaml.safe_load(f)

        self._state = ElevatorState.IDLE
        self._current_floor = 1

        from delivery_robot_msgs.action import RideElevator
        self._action_server = ActionServer(
            self, RideElevator, "/ride_elevator", self._handle_ride
        )

        # ElevatorStatus 구독
        from delivery_robot_msgs.msg import ElevatorStatus
        self.sub_status = self.create_subscription(
            ElevatorStatus, "/elevator/status",
            self._cb_elevator_status, 10
        )

        self._elevator_door_open = False
        self._elevator_current_floor = 1

        self.get_logger().info("[ElevatorManager] 노드 준비 완료")

    def _cb_elevator_status(self, msg) -> None:
        self._elevator_door_open = msg.door_open
        self._elevator_current_floor = msg.current_floor

    async def _handle_ride(self, goal_handle):
        from delivery_robot_msgs.action import RideElevator
        goal = goal_handle.request
        feedback = RideElevator.Feedback()
        result = RideElevator.Result()

        self.get_logger().info(
            f"[Elevator] {goal.from_floor}층 → {goal.to_floor}층 시작"
        )

        steps = [
            ("approaching", "엘레베이터 앞으로 이동"),
            ("call_button", "호출 버튼 누르기"),
            ("waiting", "엘레베이터 대기"),
            ("entering", "탑승"),
            ("pressing_floor", f"{goal.to_floor}층 버튼 누르기"),
            ("riding", "이동 중"),
            ("exiting", "하차"),
        ]

        for i, (phase, message) in enumerate(steps):
            feedback.phase = phase
            feedback.message = message
            feedback.elapsed_seconds = float(i * 5)
            goal_handle.publish_feedback(feedback)
            self.get_logger().info(f"[Elevator] {phase}: {message}")

            # TODO: 실제 각 단계 실행
            # - approaching: Nav2 NavigateToPose
            # - call_button: button_presser.py (MoveIt2)
            # - waiting: door_open 감지
            # - pressing_floor: button_presser.py
            # - exiting: Nav2 이동
            import asyncio
            await asyncio.sleep(0.1)  # 실제 구현 시 각 단계 완료 대기

        # 층 전환 + 재로컬라이제이션
        self._current_floor = goal.to_floor
        self.get_logger().info(
            f"[Elevator] 층 전환 완료: {goal.from_floor} → {goal.to_floor}"
        )

        result.success = True
        result.arrived_floor = goal.to_floor
        result.message = f"{goal.to_floor}층 도착"
        goal_handle.succeed()
        return result


def main(args=None):
    rclpy.init(args=args)
    node = ElevatorManagerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
