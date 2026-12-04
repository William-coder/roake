#!/usr/bin/env bash
set -eo pipefail

WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${WORKSPACE_DIR}/scripts/env.sh"

# TCP mode controls the chassis through amr-control's StandardRobots SDK action
# server, and controls xCore devices through the Modbus gateway.  Keep it fully
# absent in full_joystick mode so joystick and TCP are distinct control modes.
if [[ "${AMR_CONTROL_PROFILE}" != "tcp" ]]; then
  echo "TCP/Modbus bridge skipped: AMR_CONTROL_PROFILE=${AMR_CONTROL_PROFILE}"
  exit 0
fi

# Fast DDS shared-memory endpoints can remain matched but stop delivering
# samples after a systemd-managed in-place deployment.  The SDK also exposes
# UDPv4, so force this bridge process onto UDP to make restarts deterministic.
export FASTRTPS_DEFAULT_PROFILES_FILE="${AMR_FASTRTPS_PROFILES_FILE:-${WORKSPACE_DIR}/config/fastdds_udp_only.xml}"

wait_for_action_server() {
  local action_name="$1"
  local timeout_sec="$2"
  local poll_sec="$3"
  local start_time
  local elapsed

  if [[ "${timeout_sec}" == "0" || "${timeout_sec}" == "0.0" ]]; then
    echo "Skipping wait for ROS action server ${action_name}"
    return 0
  fi

  start_time="$(date +%s)"
  echo "Waiting for ROS action server ${action_name}, timeout=${timeout_sec}s"
  while true; do
    if ros2 action info "${action_name}" 2>/dev/null | grep -q "Action servers: [1-9]"; then
      echo "ROS action server is ready: ${action_name}"
      return 0
    fi

    elapsed="$(( $(date +%s) - start_time ))"
    if (( elapsed >= ${timeout_sec%.*} )); then
      echo "Timed out waiting for ROS action server ${action_name}" >&2
      return 1
    fi
    sleep "${poll_sec}"
  done
}

wait_for_action_server \
  "${AMR_TCP_ACTION_NAME}" \
  "${AMR_TCP_WAIT_ACTION_TIMEOUT_SEC}" \
  "${AMR_TCP_WAIT_ACTION_POLL_SEC}"

echo "Starting headless amr_modbus_bridge on ${AMR_TCP_HOST}:${AMR_TCP_PORT}"
echo "Starting simple TCP protocol on ${AMR_TCP_SIMPLE_HOST}:${AMR_TCP_SIMPLE_PORT}, enabled=${AMR_TCP_SIMPLE_ENABLED}"
if [[ -n "${AMR_TCP_TOKEN}" ]]; then
  echo "Auth token is enabled. Change AMR_TCP_TOKEN before customer delivery."
else
  echo "Auth token is disabled. Use only on a trusted network."
fi

LAUNCH_ARGS=(
  "host:=${AMR_TCP_HOST}"
  "port:=${AMR_TCP_PORT}"
  "action_name:=${AMR_TCP_ACTION_NAME}"
  "move_goal_response_timeout_sec:=${AMR_MOVE_GOAL_RESPONSE_TIMEOUT_SEC}"
  "allow_unauthenticated_remote:=${AMR_TCP_ALLOW_UNAUTHENTICATED_REMOTE}"
  "max_clients:=${AMR_TCP_MAX_CLIENTS}"
  "max_requests_per_sec:=${AMR_TCP_MAX_RPS}"
  "log_feedback:=${AMR_TCP_LOG_FEEDBACK}"
  "max_state_age_sec:=${AMR_TCP_MAX_STATE_AGE_SEC}"
  "tcp_keepalive:=${AMR_TCP_KEEPALIVE}"
  "client_idle_timeout_sec:=${AMR_TCP_CLIENT_IDLE_TIMEOUT_SEC}"
  "disconnect_active_move_policy:=${AMR_TCP_DISCONNECT_ACTIVE_MOVE_POLICY}"
  "simple_protocol_enabled:=${AMR_TCP_SIMPLE_ENABLED}"
  "simple_host:=${AMR_TCP_SIMPLE_HOST}"
  "simple_port:=${AMR_TCP_SIMPLE_PORT}"
  "simple_allow_unauthenticated_remote:=${AMR_TCP_SIMPLE_ALLOW_UNAUTHENTICATED_REMOTE}"
  "mock_arm_enabled:=${AMR_MOCK_ARM_ENABLED}"
  "mock_arm_action_delay_sec:=${AMR_MOCK_ARM_ACTION_DELAY_SEC}"
  "mock_arm_should_fail:=${AMR_MOCK_ARM_SHOULD_FAIL}"
  "arm_client_mode:=${AMR_ARM_CLIENT_MODE:-modbus}"
  "arm_modbus_enabled:=${AMR_ARM_MODBUS_ENABLED:-true}"
  "arm_modbus_host:=${AMR_ARM_MODBUS_HOST:-192.168.71.160}"
  "arm_modbus_port:=${AMR_ARM_MODBUS_PORT:-502}"
  "arm_modbus_unit_id:=${AMR_ARM_MODBUS_UNIT_ID:-1}"
  "arm_modbus_timeout_sec:=${AMR_ARM_MODBUS_TIMEOUT_SEC:-3.0}"
  "arm_modbus_retries:=${AMR_ARM_MODBUS_RETRIES:-1}"
  "arm_modbus_poll_interval_sec:=${AMR_ARM_MODBUS_POLL_INTERVAL_SEC:-0.2}"
  "arm_modbus_settle_delay_sec:=${AMR_ARM_MODBUS_SETTLE_DELAY_SEC:-0.1}"
  "arm_modbus_command_mode:=${AMR_ARM_MODBUS_COMMAND_MODE:-task_number}"
  "arm_reg_task_command:=${AMR_ARM_REG_TASK_COMMAND:-40100}"
  "arm_reg_task_complete:=${AMR_ARM_REG_TASK_COMPLETE:-40101}"
  "arm_task_completion_mode:=${AMR_ARM_TASK_COMPLETION_MODE:-nonzero}"
  "arm_reg_ext_reset:=${AMR_ARM_REG_EXT_RESET:-40000}"
  "arm_reg_ext_cmd_set:=${AMR_ARM_REG_EXT_CMD_SET:-40001}"
  "arm_reg_ext_resp_get:=${AMR_ARM_REG_EXT_RESP_GET:-40002}"
  "arm_reg_ext_request_data:=${AMR_ARM_REG_EXT_REQUEST_DATA:-40003}"
  "arm_reg_request_data_length:=${AMR_ARM_REG_REQUEST_DATA_LENGTH:-8}"
  "arm_reg_ext_error_code:=${AMR_ARM_REG_EXT_ERROR_CODE:-40011}"
  "arm_reg_ext_resp_set:=${AMR_ARM_REG_EXT_RESP_SET:-40012}"
  "arm_reg_ext_response_data:=${AMR_ARM_REG_EXT_RESPONSE_DATA:-40013}"
  "arm_reg_response_data_length:=${AMR_ARM_REG_RESPONSE_DATA_LENGTH:-8}"
  "arm_reg_sta_robot_moving:=${AMR_ARM_REG_STA_ROBOT_MOVING:-40021}"
  "arm_reg_sta_error_code:=${AMR_ARM_REG_STA_ERROR_CODE:-40024}"
  "arm_reg_sta_motor:=${AMR_ARM_REG_STA_MOTOR:-40022}"
  "arm_reg_sta_operation_mode:=${AMR_ARM_REG_STA_OPERATION_MODE:-40023}"
  "arm_reg_sta_robot_is_busy:=${AMR_ARM_REG_STA_ROBOT_IS_BUSY:-40025}"
  "arm_reg_sta_home:=${AMR_ARM_REG_STA_HOME:-40050}"
  "arm_reg_ctrl_pptomain:=${AMR_ARM_REG_CTRL_PPTOMAIN:-40026}"
  "arm_reg_ctrl_program_start:=${AMR_ARM_REG_CTRL_PROGRAM_START:-40027}"
  "arm_reg_ctrl_program_stop:=${AMR_ARM_REG_CTRL_PROGRAM_STOP:-40028}"
  "arm_reg_sta_program_reset:=${AMR_ARM_REG_STA_PROGRAM_RESET:-40029}"
  "arm_reg_sta_program_full:=${AMR_ARM_REG_STA_PROGRAM_FULL:-40031}"
  "arm_reg_ctrl_switch_auto_motoron:=${AMR_ARM_REG_CTRL_SWITCH_AUTO_MOTORON:-40032}"
  "arm_reg_ctrl_motor_on:=${AMR_ARM_REG_CTRL_MOTOR_ON:-40035}"
  "arm_reg_ctrl_estop_reset_clear_alarm:=${AMR_ARM_REG_CTRL_ESTOP_RESET_CLEAR_ALARM:-40036}"
  "arm_reg_ctrl_switch_operation_auto:=${AMR_ARM_REG_CTRL_SWITCH_OPERATION_AUTO:-40037}"
  "arm_auto_power_on_startup:=${AMR_ARM_AUTO_POWER_ON_STARTUP:-true}"
  "arm_auto_power_on_timeout_sec:=${AMR_ARM_AUTO_POWER_ON_TIMEOUT_SEC:-120.0}"
  "arm_modbus_wait_motion_complete:=${AMR_ARM_MODBUS_WAIT_MOTION_COMPLETE:-true}"
  "arm_modbus_motion_timeout_sec:=${AMR_ARM_MODBUS_MOTION_TIMEOUT_SEC:-60.0}"
  "left_arm_modbus_enabled:=${AMR_LEFT_ARM_MODBUS_ENABLED:-true}"
  "left_arm_label:=${AMR_LEFT_ARM_LABEL:-左臂}"
  "left_arm_modbus_host:=${AMR_LEFT_ARM_MODBUS_HOST:-192.168.71.161}"
  "left_arm_modbus_port:=${AMR_LEFT_ARM_MODBUS_PORT:-502}"
  "left_arm_modbus_unit_id:=${AMR_LEFT_ARM_MODBUS_UNIT_ID:-1}"
  "torso_modbus_enabled:=${AMR_TORSO_MODBUS_ENABLED:-true}"
  "torso_label:=${AMR_TORSO_LABEL:-躯干}"
  "torso_modbus_host:=${AMR_TORSO_MODBUS_HOST:-192.168.71.254}"
  "torso_modbus_port:=${AMR_TORSO_MODBUS_PORT:-502}"
  "torso_modbus_unit_id:=${AMR_TORSO_MODBUS_UNIT_ID:-1}"
)

LAUNCH_ARGS+=("arm_reg_sta_program:=${AMR_ARM_REG_STA_PROGRAM:-40030}")

if [[ -n "${AMR_ARM_MODBUS_ACTION_POINT_MAP}" && "${AMR_ARM_MODBUS_ACTION_POINT_MAP}" != "{}" ]]; then
  # Force JSON to remain a ROS string parameter instead of being parsed as a
  # YAML mapping by the direct ros2 run command.
  LAUNCH_ARGS+=("arm_modbus_action_point_map:='${AMR_ARM_MODBUS_ACTION_POINT_MAP}'")
fi

ROS_ARGS=()
for launch_arg in "${LAUNCH_ARGS[@]}"; do
  ROS_ARGS+=("-p" "${launch_arg}")
done

# Running this Python node through an extra ros2 launch process can leave its
# subscriptions matched but not consuming after an in-place deployment on
# some Humble/RMW combinations.  Start the node directly so the ROS executor
# owns the service process and telemetry resumes reliably after restarts.
exec ros2 run amr_modbus_bridge amr_modbus_server \
  --ros-args \
  -r __node:=amr_modbus_server \
  "${ROS_ARGS[@]}"
