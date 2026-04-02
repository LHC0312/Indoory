#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

source_workspace
require_file "$BUILDING_CONFIG"

USE_SIM_TIME="${USE_SIM_TIME:-false}"
MAP_FILE="${MAP_FILE:-}"

log "starting robot_server use_sim_time=$USE_SIM_TIME initial_floor=$INITIAL_FLOOR"
exec ros2 launch delivery_robot_nav robot_server.launch.py \
  use_sim_time:="$USE_SIM_TIME" \
  map_file:="$MAP_FILE" \
  building_config:="$BUILDING_CONFIG" \
  initial_floor:="$INITIAL_FLOOR"
