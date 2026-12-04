#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/env.sh"

if [[ "${AMR_CONTROL_PROFILE}" != "full_joystick" ]]; then
  echo "Full RobotControl skipped: AMR_CONTROL_PROFILE=${AMR_CONTROL_PROFILE}"
  exit 0
fi

exec ros2 launch bringup integrated_control.launch.py \
  joy_device_id:="${AMR_JOY_DEVICE_ID}" \
  joy_deadzone:="${AMR_JOY_DEADZONE}" \
  start_rviz:="${AMR_ROBOTCONTROL_RVIZ}"
