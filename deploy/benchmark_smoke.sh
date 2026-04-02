#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

source_workspace
require_command ros2

log "checking key services"
ros2 service type /floor_map_switcher/switch || true
ros2 service type /map_server/load_map || true
ros2 service type /global_loc/localize || true

log "checking key topics"
ros2 topic list | grep -E '^/(cmd_vel|scan|imu/data|perception/pose|global_loc/pose|elevator/status)$' || true

log "smoke check complete"
