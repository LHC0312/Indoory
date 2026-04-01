"""
elevator_sim_node.py — 시뮬 엘레베이터 상태 머신 + ROS2 인터페이스

Unity 엘레베이터 오브젝트와 연동하여:
  - 층 이동 요청 수신 (/elevator/call_floor  — std_msgs/Int32)
  - 문 열림/닫힘 애니메이션 트리거 발행 (/sim/elevator/door_cmd)
  - 현재 층 / 상태 발행 (/elevator/status  — ElevatorStatus)
  - 이동 완료 후 알림 발행 (/elevator/arrived — std_msgs/Int32)

상태 머신:
  IDLE → DOOR_OPENING → WAITING → DOOR_CLOSING → MOVING → ARRIVED → DOOR_OPENING → ...
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from enum import Enum, auto

from std_msgs.msg import Int32, String, Bool
from builtin_interfaces.msg import Duration


# ElevatorStatus 커스텀 메시지가 빌드되기 전에는 String으로 대체
# Phase 3 이후 from delivery_robot_msgs.msg import ElevatorStatus 로 교체 예정
_USE_CUSTOM_MSG = False


class ElevatorState(Enum):
    IDLE          = auto()
    DOOR_OPENING  = auto()
    WAITING       = auto()
    DOOR_CLOSING  = auto()
    MOVING        = auto()
    ARRIVED       = auto()


# 각 상태의 지속 시간 (초)
STATE_DURATION = {
    ElevatorState.DOOR_OPENING:  2.0,
    ElevatorState.WAITING:       3.0,
    ElevatorState.DOOR_CLOSING:  2.0,
    ElevatorState.MOVING:        None,   # 층수 차이에 따라 동적 계산
    ElevatorState.ARRIVED:       0.5,
}
FLOOR_TRAVEL_TIME_PER_FLOOR = 3.0   # 초/층


class ElevatorSimNode(Node):
    """
    시뮬 엘레베이터 상태 머신.
    실제 Unity 씬의 엘레베이터 Animator와 /sim/elevator/door_cmd 토픽으로 연동합니다.
    """

    def __init__(self):
        super().__init__('elevator_sim')

        reliable_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        # Parameters
        self.declare_parameter('num_floors', 3)
        self.declare_parameter('initial_floor', 1)
        self.declare_parameter('elevator_id', 'elevator_A')
        self.declare_parameter('publish_rate_hz', 2.0)

        self._num_floors    = self.get_parameter('num_floors').value
        self._current_floor = self.get_parameter('initial_floor').value
        self._target_floor  = self._current_floor
        self._elevator_id   = self.get_parameter('elevator_id').value
        self._state         = ElevatorState.IDLE
        self._state_start_t: float = 0.0
        self._door_open     = False

        # Publishers
        self._pub_status  = self.create_publisher(String, '/elevator/status',    reliable_qos)
        self._pub_arrived = self.create_publisher(Int32,  '/elevator/arrived',   reliable_qos)
        self._pub_door    = self.create_publisher(Bool,   '/sim/elevator/door_cmd', reliable_qos)

        # Subscribers
        self.create_subscription(Int32, '/elevator/call_floor',
                                 self._on_call_floor, reliable_qos)

        # State machine timer
        rate = self.get_parameter('publish_rate_hz').value
        self._timer = self.create_timer(1.0 / rate, self._tick)

        self.get_logger().info(
            f'ElevatorSimNode ready — id={self._elevator_id}, '
            f'floors=1~{self._num_floors}, start={self._current_floor}F'
        )

    # ------------------------------------------------------------------
    def _on_call_floor(self, msg: Int32):
        target = int(msg.data)
        if not (1 <= target <= self._num_floors):
            self.get_logger().warn(f'Invalid floor request: {target}')
            return
        if self._state != ElevatorState.IDLE:
            self.get_logger().info(f'Elevator busy ({self._state.name}), queueing floor {target}')
        self._target_floor = target
        if self._state == ElevatorState.IDLE:
            self._transition(ElevatorState.DOOR_OPENING)
            self.get_logger().info(f'Call floor {target} → DOOR_OPENING')

    # ------------------------------------------------------------------
    def _transition(self, new_state: ElevatorState):
        self._state = new_state
        self._state_start_t = self.get_clock().now().nanoseconds / 1e9

        if new_state == ElevatorState.DOOR_OPENING:
            self._pub_door.publish(Bool(data=True))
        elif new_state == ElevatorState.DOOR_CLOSING:
            self._pub_door.publish(Bool(data=False))
        elif new_state == ElevatorState.MOVING:
            self.get_logger().info(
                f'Moving {self._current_floor}F → {self._target_floor}F'
            )
        elif new_state == ElevatorState.ARRIVED:
            self._current_floor = self._target_floor
            arrived_msg = Int32()
            arrived_msg.data = self._current_floor
            self._pub_arrived.publish(arrived_msg)
            self.get_logger().info(f'Arrived at {self._current_floor}F')

    # ------------------------------------------------------------------
    def _elapsed(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9 - self._state_start_t

    def _moving_duration(self) -> float:
        return abs(self._target_floor - self._current_floor) * FLOOR_TRAVEL_TIME_PER_FLOOR

    # ------------------------------------------------------------------
    def _tick(self):
        elapsed = self._elapsed()

        if self._state == ElevatorState.DOOR_OPENING:
            if elapsed >= STATE_DURATION[ElevatorState.DOOR_OPENING]:
                self._transition(ElevatorState.WAITING)

        elif self._state == ElevatorState.WAITING:
            if elapsed >= STATE_DURATION[ElevatorState.WAITING]:
                self._transition(ElevatorState.DOOR_CLOSING)

        elif self._state == ElevatorState.DOOR_CLOSING:
            if elapsed >= STATE_DURATION[ElevatorState.DOOR_CLOSING]:
                if self._current_floor == self._target_floor:
                    # 같은 층 — 그냥 다시 열기
                    self._transition(ElevatorState.DOOR_OPENING)
                else:
                    self._transition(ElevatorState.MOVING)

        elif self._state == ElevatorState.MOVING:
            if elapsed >= self._moving_duration():
                self._transition(ElevatorState.ARRIVED)

        elif self._state == ElevatorState.ARRIVED:
            if elapsed >= STATE_DURATION[ElevatorState.ARRIVED]:
                self._transition(ElevatorState.DOOR_OPENING)

        elif self._state == ElevatorState.IDLE:
            pass  # 대기 중

        # DOOR_OPENING → WAITING 처리 후 다시 IDLE로 돌아오는 경우
        # (목적층 도착 후 문이 다시 열렸을 때 WAITING 끝나면 IDLE로)
        if (self._state == ElevatorState.WAITING
                and self._current_floor == self._target_floor
                and elapsed >= STATE_DURATION[ElevatorState.WAITING]):
            self._transition(ElevatorState.DOOR_CLOSING)
            # door_closing 후 arrived floor → idle
            self._state = ElevatorState.IDLE
            self.get_logger().info('Elevator back to IDLE')

        self._publish_status()

    # ------------------------------------------------------------------
    def _publish_status(self):
        status_str = (
            f'{{"id":"{self._elevator_id}",'
            f'"floor":{self._current_floor},'
            f'"target":{self._target_floor},'
            f'"state":"{self._state.name}",'
            f'"door_open":{str(self._door_open).lower()}}}'
        )
        self._pub_status.publish(String(data=status_str))


def main():
    rclpy.init()
    node = ElevatorSimNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
