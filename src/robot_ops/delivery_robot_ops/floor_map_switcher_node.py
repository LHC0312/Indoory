import os
from typing import Any, Dict, Optional

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.srv import ClearEntireCostmap, LoadMap
from rclpy.node import Node
import yaml

from delivery_robot_msgs.srv import GlobalLocalize, SwitchFloor


class FloorMapSwitcherNode(Node):
    def __init__(self) -> None:
        super().__init__("floor_map_switcher_node")

        self.declare_parameter("config_path", "/ros_v4/config/building.yaml")
        self.declare_parameter("initial_floor", 1)
        self.declare_parameter("load_initial_map", False)

        self._config_path = self.get_parameter("config_path").value
        self._current_floor = int(self.get_parameter("initial_floor").value)
        self._building_cfg = self._load_building_config(self._config_path)

        self._load_map_cli = self.create_client(LoadMap, "/map_server/load_map")
        self._clear_global_costmap_cli = self.create_client(
            ClearEntireCostmap, "/global_costmap/clear_entirely_global_costmap"
        )
        self._clear_local_costmap_cli = self.create_client(
            ClearEntireCostmap, "/local_costmap/clear_entirely_local_costmap"
        )
        self._localize_cli = self.create_client(GlobalLocalize, "/global_loc/localize")
        self._initial_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped, "/initialpose", 10
        )
        self._service = self.create_service(
            SwitchFloor, "/floor_map_switcher/switch", self._handle_switch_floor
        )

        if bool(self.get_parameter("load_initial_map").value):
            self.create_timer(0.1, self._load_initial_map_once)
            self._startup_loaded = False
        else:
            self._startup_loaded = True

        self.get_logger().info(
            f"[FloorSwitcher] ready current_floor={self._current_floor} config={self._config_path}"
        )

    def _load_building_config(self, config_path: str) -> Dict[str, Any]:
        with open(config_path, "r", encoding="utf-8") as file:
            return yaml.safe_load(file)

    def _load_initial_map_once(self) -> None:
        if self._startup_loaded:
            return

        self._startup_loaded = True
        floor_cfg = self._get_floor_config(self._current_floor)
        if floor_cfg is None:
            self.get_logger().error(
                f"[FloorSwitcher] initial floor {self._current_floor} not found in config"
            )
            return

        map_path = self._resolve_map_path(floor_cfg["map_file"])
        if self._load_map(map_path):
            self.get_logger().info(f"[FloorSwitcher] initial map loaded: {map_path}")
            self._clear_costmaps()

    def _get_floor_config(self, floor_id: int) -> Optional[Dict[str, Any]]:
        for floor in self._building_cfg.get("building", {}).get("floors", []):
            if int(floor.get("id", -1)) == floor_id:
                return floor
        return None

    def _resolve_map_path(self, map_file: str) -> str:
        if os.path.isabs(map_file):
            return map_file

        workspace_root = os.path.dirname(os.path.dirname(self._config_path))
        return os.path.normpath(os.path.join(workspace_root, map_file))

    def _load_map(self, map_path: str) -> bool:
        if not self._load_map_cli.wait_for_service(timeout_sec=5.0):
            self.get_logger().error("[FloorSwitcher] /map_server/load_map service unavailable")
            return False

        request = LoadMap.Request()
        request.map_url = map_path
        future = self._load_map_cli.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=10.0)

        if not future.done():
            self.get_logger().error("[FloorSwitcher] map load timed out")
            return False

        response = future.result()
        if response is None:
            self.get_logger().error("[FloorSwitcher] empty response from map_server")
            return False

        if response.result != LoadMap.Response.RESULT_SUCCESS:
            self.get_logger().error(
                f"[FloorSwitcher] map load failed result={response.result} path={map_path}"
            )
            return False

        self.get_logger().info(f"[FloorSwitcher] map loaded: {map_path}")
        return True

    def _clear_costmaps(self) -> None:
        for label, client in (
            ("global", self._clear_global_costmap_cli),
            ("local", self._clear_local_costmap_cli),
        ):
            if not client.wait_for_service(timeout_sec=1.0):
                self.get_logger().warning(
                    f"[FloorSwitcher] {label} costmap clear service unavailable"
                )
                continue

            future = client.call_async(ClearEntireCostmap.Request())
            rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
            if future.done() and future.result() is not None:
                self.get_logger().info(f"[FloorSwitcher] cleared {label} costmap")
            else:
                self.get_logger().warning(
                    f"[FloorSwitcher] timed out clearing {label} costmap"
                )

    def _trigger_relocalization(self, floor: int, required: bool) -> tuple[bool, float, str]:
        if not self._localize_cli.wait_for_service(timeout_sec=3.0):
            message = "[FloorSwitcher] /global_loc/localize service unavailable"
            if required:
                self.get_logger().error(message)
                return False, 0.0, "global localization unavailable"

            self.get_logger().warning(message)
            return True, 0.0, "map switched without relocalization"

        request = GlobalLocalize.Request()
        request.floor = floor
        request.use_current_image = True

        future = self._localize_cli.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=15.0)
        if not future.done() or future.result() is None:
            self.get_logger().error("[FloorSwitcher] relocalization timed out")
            return False, 0.0, "relocalization timed out"

        response = future.result()
        if not response.success:
            self.get_logger().error(
                f"[FloorSwitcher] relocalization failed: {response.message}"
            )
            return False, float(response.confidence), response.message

        msg = PoseWithCovarianceStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "map"
        msg.pose = response.estimated_pose
        self._initial_pose_pub.publish(msg)
        self.get_logger().info(
            f"[FloorSwitcher] relocalized via {response.method_used} "
            f"(confidence={response.confidence:.3f})"
        )
        return True, float(response.confidence), response.message

    def _handle_switch_floor(
        self, request: SwitchFloor.Request, response: SwitchFloor.Response
    ) -> SwitchFloor.Response:
        target_floor = int(request.target_floor)
        self.get_logger().info(
            f"[FloorSwitcher] request current={self._current_floor} target={target_floor} "
            f"force_relocalize={request.force_relocalize}"
        )

        floor_cfg = self._get_floor_config(target_floor)
        if floor_cfg is None:
            response.success = False
            response.message = f"{target_floor} floor not found in building config"
            response.relocalize_confidence = 0.0
            return response

        map_path = self._resolve_map_path(floor_cfg["map_file"])
        if not self._load_map(map_path):
            response.success = False
            response.message = f"failed to load map: {map_path}"
            response.relocalize_confidence = 0.0
            return response

        self._clear_costmaps()

        needs_relocalize = request.force_relocalize or target_floor != self._current_floor
        confidence = 0.0
        message = "map switched"
        if needs_relocalize:
            ok, confidence, message = self._trigger_relocalization(
                target_floor, required=bool(request.force_relocalize)
            )
            if not ok:
                response.success = False
                response.message = message
                response.relocalize_confidence = confidence
                return response

        self._current_floor = target_floor
        response.success = True
        response.message = message
        response.relocalize_confidence = confidence
        return response


def main(args: Optional[list[str]] = None) -> None:
    rclpy.init(args=args)
    node = FloorMapSwitcherNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
