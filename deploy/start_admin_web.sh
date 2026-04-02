#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

require_command docker

log "starting admin web stack"
exec docker compose -f "$ROOT_DIR/docker/docker-compose.yml" up \
  postgres \
  redis \
  admin_api \
  admin_frontend
