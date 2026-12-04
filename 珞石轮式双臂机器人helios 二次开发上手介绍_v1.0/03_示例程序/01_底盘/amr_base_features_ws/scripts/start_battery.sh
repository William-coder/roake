#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/env.sh"
launch_args=(
  "low_threshold_percent:=${AMR_BATTERY_THRESHOLD}"
  "check_interval_sec:=${AMR_BATTERY_CHECK_INTERVAL_SEC}"
)
if [[ -n "${AMR_BATTERY_APLAY_DEVICE}" ]]; then
  launch_args+=("aplay_device:=${AMR_BATTERY_APLAY_DEVICE}")
fi
exec ros2 launch sr_amr_battery_alert battery_alert.launch.py "${launch_args[@]}"
