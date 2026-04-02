#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

require_command python3
require_command ros2

require_file "$BUILDING_CONFIG"
require_file "$ROOT_DIR/src/robot/delivery_robot_nav/maps/floor_1/occupancy.yaml"
require_file "$ROOT_DIR/src/robot/delivery_robot_nav/maps/floor_2/occupancy.yaml"
require_file "$ROOT_DIR/src/robot/delivery_robot_nav/maps/floor_3/occupancy.yaml"

log "root_dir=$ROOT_DIR"
log "ros_distro=$ROS_DISTRO"
log "ros_domain_id=$ROS_DOMAIN_ID"
log "rmw_implementation=$RMW_IMPLEMENTATION"
log "building_config=$BUILDING_CONFIG"
log "initial_floor=$INITIAL_FLOOR"

source_workspace

python3 - <<'PY'
import os
import yaml

config_path = os.environ["BUILDING_CONFIG"]
with open(config_path, "r", encoding="utf-8") as file:
    cfg = yaml.safe_load(file)

floors = cfg.get("building", {}).get("floors", [])
print(f"[deploy] floors_in_config={len(floors)}")
for floor in floors:
    print(
        f"[deploy] floor={floor['id']} "
        f"map_file={floor['map_file']} "
        f"semantic_file={floor.get('semantic_file', '')}"
    )
PY

log "preflight passed"
