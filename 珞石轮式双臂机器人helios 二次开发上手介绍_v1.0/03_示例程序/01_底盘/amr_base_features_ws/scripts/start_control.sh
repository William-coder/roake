#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/env.sh"

start_time="$(date +%s)"
while ! python3 - "${AMR_IP}" "${AMR_SDK_CONNECT_PORT}" <<'PY'
import socket
import sys

with socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=2.0):
    pass
PY
do
  elapsed="$(( $(date +%s) - start_time ))"
  if (( elapsed >= ${AMR_SDK_WAIT_CONNECT_TIMEOUT_SEC%.*} )); then
    echo "Timed out waiting for AMR SDK endpoint ${AMR_IP}:${AMR_SDK_CONNECT_PORT}" >&2
    exit 1
  fi
  sleep "${AMR_SDK_WAIT_CONNECT_POLL_SEC}"
done

exec ros2 launch sr_amr_control amr_control.launch.py connect_ip:="${AMR_IP}"
