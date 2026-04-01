"""
package_sim_node.py — 시뮬 택배 오브젝트 관리 노드

Unity 씬에서 택배(package) 오브젝트를 스폰/삭제하고
현재 위치를 추적하여 발행합니다.

서비스:
  /sim/spawn_package    (SpawnPackage.srv)  — 택배 생성
  /sim/remove_package   (std_srvs/SetBool) — 택배 제거

토픽 발행:
  /sim/packages         (String, JSON)     — 전체 택배 상태 (~2Hz)

Unity 연동:
  - /sim/spawn_package 서비스 → Unity 스크립트가 구독해서 오브젝트 Instantiate
  - Unity 오브젝트가 /sim/package_poses 로 현재 pose 발행 (Unity → ROS)
"""
import json
from dataclasses import dataclass, asdict
from typing import Dict, Optional

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy

from std_msgs.msg import String
from std_srvs.srv import SetBool
from geometry_msgs.msg import PoseArray, Pose


# 시뮬용 택배 프리셋 (building.yaml의 packages 섹션과 동기화)
PACKAGE_PRESETS = {
    'small_envelope': {'size': [0.20, 0.15, 0.03], 'mass': 0.05,  'color': [1.0, 0.9, 0.7, 1.0]},
    'small_box':      {'size': [0.15, 0.10, 0.08], 'mass': 0.15,  'color': [0.6, 0.4, 0.2, 1.0]},
    'medium_box':     {'size': [0.25, 0.20, 0.15], 'mass': 0.25,  'color': [0.5, 0.5, 0.8, 1.0]},
    'large_box':      {'size': [0.40, 0.30, 0.20], 'mass': 0.50,  'color': [0.8, 0.2, 0.2, 1.0]},
}


@dataclass
class SimPackage:
    package_id: str
    preset: str
    floor: int
    position: list      # [x, y, z]
    orientation: list   # [qx, qy, qz, qw]
    grasped_by: Optional[str] = None  # 'left' | 'right' | None
    delivered: bool = False


class PackageSimNode(Node):
    """
    택배 오브젝트 시뮬레이션 관리자.
    - 택배 생성/삭제 서비스 제공
    - Unity로부터 받은 pose 추적
    - 현재 상태 JSON으로 주기 발행
    """

    def __init__(self):
        super().__init__('package_sim')

        reliable_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self._packages: Dict[str, SimPackage] = {}
        self._next_id = 0

        # Publisher: 전체 택배 상태
        self._pub_status = self.create_publisher(String, '/sim/packages', reliable_qos)

        # Publisher: Unity로 스폰 명령 (Unity 쪽이 구독)
        self._pub_spawn_cmd = self.create_publisher(String, '/sim/spawn_package_cmd', reliable_qos)
        self._pub_remove_cmd = self.create_publisher(String, '/sim/remove_package_cmd', reliable_qos)

        # Subscriber: Unity에서 택배 pose 업데이트
        self.create_subscription(
            PoseArray, '/sim/package_poses',
            self._on_package_poses, reliable_qos
        )

        # Service: 택배 스폰
        self.create_service(SetBool, '/sim/spawn_package', self._spawn_default_package)

        # 주기 발행 타이머 (2 Hz)
        self._timer = self.create_timer(0.5, self._publish_status)

        # 시나리오 초기 배치: building.yaml의 pickup POI에 택배 2개 미리 배치
        self._spawn_initial_packages()
        self.get_logger().info('PackageSimNode ready')

    # ------------------------------------------------------------------
    def _spawn_initial_packages(self):
        """시뮬 시작 시 1F 택배 보관소에 택배 2개 배치."""
        self.spawn_package('small_box', floor=1, position=[3.0, 8.0, 0.5])
        self.spawn_package('small_envelope', floor=1, position=[3.5, 8.0, 0.5])

    def spawn_package(
        self, preset: str, floor: int,
        position: list, orientation: Optional[list] = None
    ) -> str:
        pkg_id = f'pkg_{self._next_id:04d}'
        self._next_id += 1
        orientation = orientation or [0.0, 0.0, 0.0, 1.0]

        pkg = SimPackage(
            package_id=pkg_id,
            preset=preset,
            floor=floor,
            position=position,
            orientation=orientation,
        )
        self._packages[pkg_id] = pkg

        # Unity 스폰 명령 발행
        cmd = {
            'command': 'spawn',
            'package_id': pkg_id,
            'preset': preset,
            'size': PACKAGE_PRESETS.get(preset, PACKAGE_PRESETS['small_box'])['size'],
            'mass': PACKAGE_PRESETS.get(preset, PACKAGE_PRESETS['small_box'])['mass'],
            'color': PACKAGE_PRESETS.get(preset, PACKAGE_PRESETS['small_box'])['color'],
            'position': position,
            'orientation': orientation,
            'floor': floor,
        }
        self._pub_spawn_cmd.publish(String(data=json.dumps(cmd)))
        self.get_logger().info(f'Spawned {preset} as {pkg_id} at floor {floor} {position}')
        return pkg_id

    def remove_package(self, pkg_id: str) -> bool:
        if pkg_id not in self._packages:
            return False
        del self._packages[pkg_id]
        cmd = {'command': 'remove', 'package_id': pkg_id}
        self._pub_remove_cmd.publish(String(data=json.dumps(cmd)))
        self.get_logger().info(f'Removed package {pkg_id}')
        return True

    # ------------------------------------------------------------------
    def _spawn_default_package(self, request: SetBool.Request, response: SetBool.Response):
        """SetBool 서비스 핸들러 — data=True: spawn, False: remove last"""
        if request.data:
            pkg_id = self.spawn_package('small_box', floor=1, position=[3.0, 8.0, 0.5])
            response.success = True
            response.message = f'Spawned {pkg_id}'
        else:
            if self._packages:
                last_id = list(self._packages.keys())[-1]
                self.remove_package(last_id)
                response.success = True
                response.message = f'Removed {last_id}'
            else:
                response.success = False
                response.message = 'No packages to remove'
        return response

    # ------------------------------------------------------------------
    def _on_package_poses(self, msg: PoseArray):
        """Unity에서 받은 택배 pose 배열로 내부 상태 업데이트."""
        pkg_ids = list(self._packages.keys())
        for i, pose in enumerate(msg.poses):
            if i >= len(pkg_ids):
                break
            pkg = self._packages[pkg_ids[i]]
            pkg.position = [pose.position.x, pose.position.y, pose.position.z]
            pkg.orientation = [
                pose.orientation.x, pose.orientation.y,
                pose.orientation.z, pose.orientation.w
            ]

    # ------------------------------------------------------------------
    def _publish_status(self):
        status = [asdict(pkg) for pkg in self._packages.values()]
        self._pub_status.publish(String(data=json.dumps(status)))


def main():
    rclpy.init()
    node = PackageSimNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
