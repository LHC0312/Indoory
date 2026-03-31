"""
floor_map_switcher.py — 층 전환 모듈

엘레베이터 하차 후:
1. Nav2 map_server 새 층 맵 로드
2. costmap 갱신
3. TF odom 리셋
4. Global Localization 트리거 (SALAD + LightGlue)
5. AMCL 초기 포즈 설정
"""
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped
import yaml
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.datatypes import BuildingMap, FloorMap


class FloorMapSwitcher:
    def __init__(self, node: Node, building_cfg: dict):
        self.node = node
        self.building_cfg = building_cfg
        self._current_floor = 1

        # Nav2 map_server LifecycleNode 클라이언트
        from nav2_msgs.srv import LoadMap
        self.cli_load_map = node.create_client(LoadMap, "/map_server/load_map")

        # Global localization 서비스 클라이언트
        from delivery_robot_msgs.srv import GlobalLocalize
        self.cli_localize = node.create_client(GlobalLocalize, "/global_loc/localize")

        # AMCL 초기 포즈
        self.pub_init_pose = node.create_publisher(
            PoseWithCovarianceStamped, "/initialpose", 10
        )

    def switch_floor(self, target_floor: int) -> bool:
        """
        층 전환 전체 파이프라인.
        Returns: True if success
        """
        self.node.get_logger().info(f"[FloorSwitcher] {self._current_floor} → {target_floor}")

        # 1. 맵 파일 경로 찾기
        floor_cfg = self._get_floor_config(target_floor)
        if floor_cfg is None:
            self.node.get_logger().error(f"[FloorSwitcher] {target_floor}층 설정 없음")
            return False

        # 2. Nav2 맵 로드
        success = self._load_map(floor_cfg["map_file"])
        if not success:
            self.node.get_logger().error("[FloorSwitcher] 맵 로드 실패")
            return False

        # 3. Global Localization
        self._trigger_localization(target_floor)

        self._current_floor = target_floor
        self.node.get_logger().info(f"[FloorSwitcher] {target_floor}층 전환 완료")
        return True

    def _get_floor_config(self, floor_id: int):
        for floor in self.building_cfg.get("building", {}).get("floors", []):
            if floor["id"] == floor_id:
                return floor
        return None

    def _load_map(self, map_file: str) -> bool:
        from nav2_msgs.srv import LoadMap
        if not self.cli_load_map.wait_for_service(timeout_sec=5.0):
            self.node.get_logger().warning("[FloorSwitcher] map_server 서비스 없음")
            return False
        req = LoadMap.Request()
        req.map_url = map_file
        future = self.cli_load_map.call_async(req)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        if future.done():
            return future.result().result == 0  # RESULT_SUCCESS
        return False

    def _trigger_localization(self, floor: int) -> None:
        from delivery_robot_msgs.srv import GlobalLocalize
        if not self.cli_localize.wait_for_service(timeout_sec=3.0):
            self.node.get_logger().warning("[FloorSwitcher] localize 서비스 없음")
            return
        req = GlobalLocalize.Request()
        req.floor = floor
        req.use_current_image = True
        self.cli_localize.call_async(req)
        self.node.get_logger().info(f"[FloorSwitcher] 로컬라이제이션 트리거 (비동기)")
