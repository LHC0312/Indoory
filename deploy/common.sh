#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROS_DISTRO="${ROS_DISTRO:-jazzy}"
ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}"
RMW_IMPLEMENTATION="${RMW_IMPLEMENTATION:-rmw_fastrtps_cpp}"
BUILDING_CONFIG="${BUILDING_CONFIG:-$ROOT_DIR/config/building.yaml}"
INITIAL_FLOOR="${INITIAL_FLOOR:-1}"

export ROOT_DIR
export ROS_DISTRO
export ROS_DOMAIN_ID
export RMW_IMPLEMENTATION
export BUILDING_CONFIG
export INITIAL_FLOOR

log() {
  printf '[deploy] %s\n' "$*"
}

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf '[deploy] missing command: %s\n' "$1" >&2
    exit 1
  fi
}

require_file() {
  if [ ! -f "$1" ]; then
    printf '[deploy] missing file: %s\n' "$1" >&2
    exit 1
  fi
}

source_workspace() {
  require_file "/opt/ros/$ROS_DISTRO/setup.bash"
  set +u
  # shellcheck disable=SC1091
  source "/opt/ros/$ROS_DISTRO/setup.bash"

  if [ -f "$ROOT_DIR/install/setup.bash" ]; then
    # shellcheck disable=SC1091
    source "$ROOT_DIR/install/setup.bash"
  fi
  set -u

  export ROS_DOMAIN_ID
  export RMW_IMPLEMENTATION
}
