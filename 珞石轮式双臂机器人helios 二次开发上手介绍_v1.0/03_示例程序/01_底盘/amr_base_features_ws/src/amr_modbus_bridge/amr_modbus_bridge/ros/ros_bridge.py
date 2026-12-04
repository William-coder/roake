import hmac
import os
import threading
from typing import Any, Callable, Dict, Optional

from rclpy.action import ActionClient
from rclpy.node import Node

from sr_amr_interfaces.action import MoveToStation
from sr_amr_interfaces.msg import BatteryState, SystemState

from ..core import protocol
from ..core.network import validate_control_listener
from ..core.safety import MotionSafetyError, validate_motion_state
from ..core.state_cache import StateCache

JsonSender = Callable[[Dict[str, Any]], None]


def bool_param(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class AmrRosBridge(Node):
    def __init__(self) -> None:
        super().__init__("amr_modbus_bridge")

        self.declare_parameter("host", "127.0.0.1")
        self.declare_parameter("port", 9000)
        self.declare_parameter("action_name", "/sr_amr_control/move_to_station")
        self.declare_parameter("battery_topic", "/sr_amr_control/battery_state")
        self.declare_parameter("system_topic", "/sr_amr_control/system_state")
        self.declare_parameter("action_server_timeout_sec", 5.0)
        self.declare_parameter("move_goal_response_timeout_sec", 10.0)
        self.declare_parameter("state_publish_period_sec", 1.0)
        self.declare_parameter("max_line_bytes", 65536)
        self.declare_parameter("auth_token", "")
        self.declare_parameter("allow_unauthenticated_remote", False)
        self.declare_parameter("max_clients", 4)
        self.declare_parameter("max_requests_per_sec", 10.0)
        self.declare_parameter("log_feedback", True)
        self.declare_parameter("max_state_age_sec", 5.0)
        self.declare_parameter("tcp_keepalive", True)
        self.declare_parameter("client_idle_timeout_sec", 0.0)
        self.declare_parameter("disconnect_active_move_policy", "continue")
        self.declare_parameter("simple_protocol_enabled", True)
        self.declare_parameter("simple_host", "127.0.0.1")
        self.declare_parameter("simple_allow_unauthenticated_remote", False)
        self.declare_parameter("simple_port", 9001)
        self.declare_parameter("mock_arm_enabled", False)
        self.declare_parameter("mock_arm_action_delay_sec", 2.0)
        self.declare_parameter("mock_arm_should_fail", False)

        # The launch file has carried these parameters for some time, but an
        # undeclared ROS parameter is ignored by this node.  Declare every
        # xCore parameter here so a configured Modbus arm is never silently
        # replaced by MockArmClient at runtime.
        self.declare_parameter("arm_client_mode", "modbus")
        self.declare_parameter("arm_modbus_enabled", True)
        self.declare_parameter("arm_modbus_host", "192.168.71.160")
        self.declare_parameter("arm_modbus_port", 502)
        self.declare_parameter("arm_modbus_unit_id", 1)
        self.declare_parameter("arm_modbus_timeout_sec", 3.0)
        self.declare_parameter("arm_modbus_retries", 1)
        self.declare_parameter("arm_modbus_poll_interval_sec", 0.2)
        self.declare_parameter("arm_modbus_settle_delay_sec", 0.1)
        self.declare_parameter("arm_modbus_command_mode", "task_number")
        self.declare_parameter("arm_reg_task_command", 40100)
        self.declare_parameter("arm_reg_task_complete", 40101)
        self.declare_parameter("arm_task_completion_mode", "nonzero")
        self.declare_parameter("arm_reg_ext_reset", 40000)
        self.declare_parameter("arm_reg_ext_cmd_set", 40001)
        self.declare_parameter("arm_reg_ext_resp_get", 40002)
        self.declare_parameter("arm_reg_ext_request_data", 40003)
        self.declare_parameter("arm_reg_request_data_length", 8)
        self.declare_parameter("arm_reg_ext_error_code", 40011)
        self.declare_parameter("arm_reg_ext_resp_set", 40012)
        self.declare_parameter("arm_reg_ext_response_data", 40013)
        self.declare_parameter("arm_reg_response_data_length", 8)
        self.declare_parameter("arm_reg_sta_robot_moving", 40021)
        self.declare_parameter("arm_reg_sta_program", 40030)
        self.declare_parameter("arm_reg_sta_error_code", 40024)
        self.declare_parameter("arm_reg_sta_motor", 40022)
        self.declare_parameter("arm_reg_sta_operation_mode", 40023)
        self.declare_parameter("arm_reg_sta_robot_is_busy", 40025)
        self.declare_parameter("arm_reg_sta_home", 40050)
        self.declare_parameter("arm_reg_ctrl_pptomain", 40026)
        self.declare_parameter("arm_reg_ctrl_program_start", 40027)
        self.declare_parameter("arm_reg_ctrl_program_stop", 40028)
        self.declare_parameter("arm_reg_sta_program_reset", 40029)
        self.declare_parameter("arm_reg_sta_program_full", 40031)
        self.declare_parameter("arm_reg_ctrl_switch_auto_motoron", 40032)
        self.declare_parameter("arm_reg_ctrl_motor_on", 40035)
        self.declare_parameter("arm_reg_ctrl_estop_reset_clear_alarm", 40036)
        self.declare_parameter("arm_reg_ctrl_switch_operation_auto", 40037)
        self.declare_parameter("arm_auto_power_on_startup", True)
        self.declare_parameter("arm_auto_power_on_timeout_sec", 120.0)
        self.declare_parameter("arm_modbus_wait_motion_complete", True)
        self.declare_parameter("arm_modbus_motion_timeout_sec", 60.0)
        self.declare_parameter("arm_modbus_action_point_map", "")
        # The left arm inherits the verified right-arm register layout and RL
        # program mode.  These parameters identify the second controller only;
        # it stays disabled until explicitly enabled in the Orin environment.
        self.declare_parameter("left_arm_modbus_enabled", True)
        self.declare_parameter("left_arm_label", "左臂")
        self.declare_parameter("left_arm_modbus_host", "192.168.71.161")
        self.declare_parameter("left_arm_modbus_port", 502)
        self.declare_parameter("left_arm_modbus_unit_id", 1)
        self.declare_parameter("torso_modbus_enabled", True)
        self.declare_parameter("torso_label", "躯干")
        self.declare_parameter("torso_modbus_host", "192.168.71.254")
        self.declare_parameter("torso_modbus_port", 502)
        self.declare_parameter("torso_modbus_unit_id", 1)

        self.host = str(self.get_parameter("host").value)
        self.port = int(self.get_parameter("port").value)
        self.action_name = str(self.get_parameter("action_name").value)
        self.battery_topic = str(self.get_parameter("battery_topic").value)
        self.system_topic = str(self.get_parameter("system_topic").value)
        self.action_server_timeout_sec = float(
            self.get_parameter("action_server_timeout_sec").value
        )
        self.move_goal_response_timeout_sec = float(
            self.get_parameter("move_goal_response_timeout_sec").value
        )
        self.state_publish_period_sec = float(
            self.get_parameter("state_publish_period_sec").value
        )
        self.max_line_bytes = int(self.get_parameter("max_line_bytes").value)
        self.auth_token = str(self.get_parameter("auth_token").value).strip()
        if not self.auth_token:
            self.auth_token = os.environ.get("AMR_TCP_TOKEN", "").strip()
        self.allow_unauthenticated_remote = bool_param(
            self.get_parameter("allow_unauthenticated_remote").value
        )
        self.max_clients = int(self.get_parameter("max_clients").value)
        self.max_requests_per_sec = float(
            self.get_parameter("max_requests_per_sec").value
        )
        self.log_feedback = bool_param(self.get_parameter("log_feedback").value)
        self.max_state_age_sec = float(
            self.get_parameter("max_state_age_sec").value
        )
        self.tcp_keepalive = bool_param(self.get_parameter("tcp_keepalive").value)
        self.client_idle_timeout_sec = float(
            self.get_parameter("client_idle_timeout_sec").value
        )
        self.disconnect_active_move_policy = str(
            self.get_parameter("disconnect_active_move_policy").value
        ).strip().lower()
        self.simple_protocol_enabled = bool_param(
            self.get_parameter("simple_protocol_enabled").value
        )
        self.simple_host = str(self.get_parameter("simple_host").value)
        self.simple_port = int(self.get_parameter("simple_port").value)
        self.simple_allow_unauthenticated_remote = bool_param(
            self.get_parameter("simple_allow_unauthenticated_remote").value
        )
        self._validate_runtime_parameters()
        validate_control_listener(
            self.host,
            self.auth_token,
            allow_unauthenticated_remote=self.allow_unauthenticated_remote,
        )

        self._state_cache = StateCache()
        self._move_client = ActionClient(self, MoveToStation, self.action_name)

        self._active_lock = threading.Lock()
        self._active_request_id: Optional[str] = None
        self._active_goal_handle: Any = None
        self._active_goal_future: Any = None
        self._active_goal_response_timer: Optional[threading.Timer] = None
        self._active_goal_timeout_reported = False
        self._active_cancel_requested = False
        self._active_station_id: Optional[int] = None
        self._active_started_at: Optional[float] = None
        self._active_client_id: Optional[int] = None
        self._active_client_peer: Optional[str] = None

        self._battery_sub = self.create_subscription(
            BatteryState,
            self.battery_topic,
            self._on_battery_state,
            10,
        )
        self._system_sub = self.create_subscription(
            SystemState,
            self.system_topic,
            self._on_system_state,
            10,
        )

        self.get_logger().info(
            "AMR TCP bridge prepared: action=%s battery_topic=%s system_topic=%s"
            % (self.action_name, self.battery_topic, self.system_topic)
        )
        if self.auth_token:
            self.get_logger().info("TCP auth token is enabled")
        else:
            self.get_logger().warning(
                "TCP auth token is disabled; use only on a trusted network"
            )

    def _validate_runtime_parameters(self) -> None:
        """Reject ambiguous or safety-disabling ROS parameter values."""

        if not self.host.strip():
            raise ValueError("host must not be empty")
        if not 1 <= self.port <= 65535:
            raise ValueError("port must be in the range 1..65535")
        if not 256 <= self.max_line_bytes <= 1024 * 1024:
            raise ValueError("max_line_bytes must be in the range 256..1048576")
        if self.max_clients <= 0:
            raise ValueError("max_clients must be > 0")
        if self.max_requests_per_sec < 0:
            raise ValueError("max_requests_per_sec must be >= 0")
        if self.max_state_age_sec <= 0:
            raise ValueError("max_state_age_sec must be > 0")
        if self.action_server_timeout_sec <= 0:
            raise ValueError("action_server_timeout_sec must be > 0")
        if self.move_goal_response_timeout_sec <= 0:
            raise ValueError("move_goal_response_timeout_sec must be > 0")
        if self.state_publish_period_sec <= 0:
            raise ValueError("state_publish_period_sec must be > 0")
        if self.client_idle_timeout_sec < 0:
            raise ValueError("client_idle_timeout_sec must be >= 0")
        if self.disconnect_active_move_policy not in {"continue", "cancel"}:
            raise ValueError(
                "disconnect_active_move_policy must be 'continue' or 'cancel'"
            )
        if self.simple_protocol_enabled:
            if not self.simple_host.strip():
                raise ValueError("simple_host must not be empty")
            if not 1 <= self.simple_port <= 65535:
                raise ValueError("simple_port must be in the range 1..65535")

    def _on_battery_state(self, msg: BatteryState) -> None:
        try:
            self._state_cache.update_battery(msg)
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error("Failed to cache battery state: %s" % exc)

    def _on_system_state(self, msg: SystemState) -> None:
        try:
            self._state_cache.update_system(msg)
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error("Failed to cache system state: %s" % exc)

    def get_state_snapshot(self, kind: str = "all") -> Dict[str, Any]:
        return self._state_cache.snapshot(kind, self.max_state_age_sec)

    def is_authorized(self, token: Any) -> bool:
        if not self.auth_token:
            return True
        return hmac.compare_digest(str(token or ""), self.auth_token)

    def get_runtime_status(self, active_clients: int) -> Dict[str, Any]:
        with self._active_lock:
            active_move = {
                "active": self._active_request_id is not None,
                "request_id": self._active_request_id,
                "station_id": self._active_station_id,
                "started_at": self._active_started_at,
                "client_id": self._active_client_id,
                "client_peer": self._active_client_peer,
                "phase": (
                    "waiting_robot_idle_after_goal_timeout"
                    if self._active_request_id is not None
                    and self._active_goal_handle is None
                    and self._active_goal_timeout_reported
                    else "waiting_goal_response"
                    if self._active_request_id is not None
                    and self._active_goal_handle is None
                    else "executing"
                    if self._active_goal_handle is not None
                    else "idle"
                ),
                "cancel_available": self._active_request_id is not None,
                "cancel_requested": self._active_cancel_requested,
            }

        try:
            action_server_ready = bool(self._move_client.server_is_ready())
        except Exception:  # noqa: BLE001
            action_server_ready = False

        return {
            "server": {
                "host": self.host,
                "port": self.port,
                "auth_required": bool(self.auth_token),
                "allow_unauthenticated_remote": self.allow_unauthenticated_remote,
                "active_clients": active_clients,
                "max_clients": self.max_clients,
                "max_requests_per_sec": self.max_requests_per_sec,
                "max_line_bytes": self.max_line_bytes,
                "max_state_age_sec": self.max_state_age_sec,
                "tcp_keepalive": self.tcp_keepalive,
                "client_idle_timeout_sec": self.client_idle_timeout_sec,
                "disconnect_active_move_policy": self.disconnect_active_move_policy,
                "move_goal_response_timeout_sec": self.move_goal_response_timeout_sec,
                "simple_protocol_enabled": self.simple_protocol_enabled,
                "simple_host": self.simple_host,
                "simple_port": self.simple_port,
                "simple_allow_unauthenticated_remote": (
                    self.simple_allow_unauthenticated_remote
                ),
            },
            "ros": {
                "action_name": self.action_name,
                "action_server_ready": action_server_ready,
                "battery_topic": self.battery_topic,
                "system_topic": self.system_topic,
            },
            "active_move": active_move,
            "state_cache": self._state_cache.status(self.max_state_age_sec),
        }

    def note_client_disconnected(self, client_id: int, peer: Any) -> None:
        with self._active_lock:
            owns_active_move = (
                self._active_request_id is not None
                and self._active_client_id == client_id
            )
            active_request_id = self._active_request_id
            station_id = self._active_station_id
            goal_handle = self._active_goal_handle
        if owns_active_move:
            if self.disconnect_active_move_policy == "cancel":
                self._cancel_move_for_disconnected_owner(
                    active_request_id,
                    station_id,
                    goal_handle,
                    client_id,
                    peer,
                )
            else:
                self.get_logger().warning(
                    "TCP client disconnected while move is active: client_id=%s "
                    "peer=%s request_id=%s; action continues on ROS side"
                    % (client_id, peer, active_request_id)
                )

    def _cancel_move_for_disconnected_owner(
        self,
        active_request_id: Optional[str],
        station_id: Optional[int],
        goal_handle: Any,
        client_id: int,
        peer: Any,
    ) -> None:
        if goal_handle is None:
            with self._active_lock:
                if self._active_request_id == active_request_id:
                    self._active_cancel_requested = True
            self.get_logger().warning(
                "Queue move cancellation until goal response because owning client "
                "disconnected: "
                "client_id=%s peer=%s active_request_id=%s station_id=%s"
                % (client_id, peer, active_request_id, station_id)
            )
            return

        self.get_logger().warning(
            "Cancel active move because owning TCP client disconnected: client_id=%s "
            "peer=%s active_request_id=%s station_id=%s"
            % (client_id, peer, active_request_id, station_id)
        )
        try:
            cancel_future = goal_handle.cancel_goal_async()
            cancel_future.add_done_callback(
                lambda future: self._on_disconnect_cancel_response(
                    active_request_id,
                    station_id,
                    future,
                )
            )
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to cancel move after client disconnect: "
                "active_request_id=%s station_id=%s error=%s"
                % (active_request_id, station_id, exc)
            )

    def _on_disconnect_cancel_response(
        self,
        active_request_id: Optional[str],
        station_id: Optional[int],
        future: Any,
    ) -> None:
        try:
            response = future.result()
            goals_canceling = getattr(response, "goals_canceling", [])
            accepted = len(goals_canceling) > 0
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to get disconnect cancel response: active_request_id=%s "
                "station_id=%s error=%s"
                % (active_request_id, station_id, exc)
            )
            return

        if accepted:
            self.get_logger().info(
                "Disconnect cancel accepted: active_request_id=%s station_id=%s"
                % (active_request_id, station_id)
            )
        else:
            self.get_logger().warning(
                "Disconnect cancel rejected: active_request_id=%s station_id=%s"
                % (active_request_id, station_id)
            )

    def submit_move_to_station(
        self,
        request_id: str,
        station_id_value: Any,
        send_json: JsonSender,
        client_id: int,
        client_peer: Any,
    ) -> None:
        cmd = "move_to_station"
        try:
            station_id = int(station_id_value)
        except (TypeError, ValueError):
            self.get_logger().warning(
                "Reject move_to_station: invalid station_id=%r request_id=%s "
                "client_id=%s peer=%s"
                % (station_id_value, request_id, client_id, client_peer)
            )
            send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "invalid_station_id",
                    "station_id must be an integer",
                )
            )
            return

        if station_id <= 0:
            self.get_logger().warning(
                "Reject move_to_station: invalid station_id=%s request_id=%s "
                "client_id=%s peer=%s"
                % (station_id, request_id, client_id, client_peer)
            )
            send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "invalid_station_id",
                    "station_id must be > 0",
                )
            )
            return

        try:
            validate_motion_state(self.get_state_snapshot("all"))
        except MotionSafetyError as exc:
            self.get_logger().warning(
                "Reject move_to_station because safety precheck failed: "
                "request_id=%s station_id=%s client_id=%s peer=%s reason=%s"
                % (request_id, station_id, client_id, client_peer, exc)
            )
            send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "motion_precondition_failed",
                    str(exc),
                )
            )
            return

        with self._active_lock:
            if self._active_request_id is not None:
                self.get_logger().warning(
                    "Reject move_to_station because another goal is active: "
                    "new_request_id=%s active_request_id=%s client_id=%s peer=%s"
                    % (
                        request_id,
                        self._active_request_id,
                        client_id,
                        client_peer,
                    )
                )
                send_json(
                    protocol.make_ack(
                        cmd,
                        request_id,
                        accepted=False,
                        message="another move_to_station goal is active",
                        active_request_id=self._active_request_id,
                    )
                )
                return
            self._active_request_id = request_id
            self._active_goal_handle = None
            self._active_goal_future = None
            self._active_goal_response_timer = None
            self._active_goal_timeout_reported = False
            self._active_cancel_requested = False
            self._active_station_id = station_id
            self._active_started_at = protocol.now_timestamp()
            self._active_client_id = client_id
            self._active_client_peer = str(client_peer)

        if not self._move_client.wait_for_server(
            timeout_sec=self.action_server_timeout_sec
        ):
            self._clear_active(request_id)
            self.get_logger().error(
                "Action server unavailable: action=%s request_id=%s station_id=%s "
                "client_id=%s peer=%s"
                % (
                    self.action_name,
                    request_id,
                    station_id,
                    client_id,
                    client_peer,
                )
            )
            send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "action_server_unavailable",
                    "action server is not available: %s" % self.action_name,
                )
            )
            return

        goal_msg = MoveToStation.Goal()
        goal_msg.station_id = station_id
        self.get_logger().info(
            "Send move_to_station goal: request_id=%s station_id=%s client_id=%s "
            "peer=%s"
            % (request_id, station_id, client_id, client_peer)
        )

        try:
            goal_future = self._move_client.send_goal_async(
                goal_msg,
                feedback_callback=lambda feedback: self._on_move_feedback(
                    request_id,
                    feedback,
                    send_json,
                ),
            )
            goal_response_timer: Optional[threading.Timer] = None
            if self.move_goal_response_timeout_sec > 0:
                goal_response_timer = threading.Timer(
                    self.move_goal_response_timeout_sec,
                    self._on_move_goal_response_timeout,
                    args=(request_id, station_id, send_json),
                )
                goal_response_timer.daemon = True
            with self._active_lock:
                if self._active_request_id == request_id:
                    self._active_goal_future = goal_future
                    self._active_goal_response_timer = goal_response_timer
            goal_future.add_done_callback(
                lambda future: self._on_move_goal_response(
                    request_id,
                    station_id,
                    future,
                    send_json,
                )
            )
            if goal_response_timer is not None:
                goal_response_timer.start()
        except Exception as exc:  # noqa: BLE001
            self._clear_active(request_id)
            self.get_logger().error(
                "Failed to send move_to_station goal: request_id=%s station_id=%s "
                "error=%s"
                % (request_id, station_id, exc)
            )
            send_json(protocol.make_error(cmd, request_id, "action_send_failed", str(exc)))

    def cancel_active_move(
        self,
        request_id: str,
        send_json: JsonSender,
        client_id: int,
        client_peer: Any,
    ) -> None:
        cmd = "cancel_move"
        with self._active_lock:
            active_request_id = self._active_request_id
            station_id = self._active_station_id
            goal_handle = self._active_goal_handle
            if active_request_id is not None:
                self._active_cancel_requested = True

        if active_request_id is None:
            self.get_logger().info(
                "Reject cancel_move because no move is active: request_id=%s "
                "client_id=%s peer=%s"
                % (request_id, client_id, client_peer)
            )
            send_json(
                protocol.make_ack(
                    cmd,
                    request_id,
                    accepted=False,
                    message="no active move_to_station goal",
                )
            )
            return

        if goal_handle is None:
            self.get_logger().warning(
                "Queue cancel_move because active goal is waiting for acceptance: "
                "request_id=%s active_request_id=%s client_id=%s peer=%s"
                % (request_id, active_request_id, client_id, client_peer)
            )
            send_json(
                protocol.make_ack(
                    cmd,
                    request_id,
                    accepted=True,
                    message="cancel queued until the action server responds",
                    active_request_id=active_request_id,
                    station_id=station_id,
                )
            )
            return

        self.get_logger().warning(
            "Cancel active move requested: request_id=%s active_request_id=%s "
            "station_id=%s client_id=%s peer=%s"
            % (request_id, active_request_id, station_id, client_id, client_peer)
        )

        try:
            cancel_future = goal_handle.cancel_goal_async()
            cancel_future.add_done_callback(
                lambda future: self._on_cancel_move_response(
                    request_id,
                    active_request_id,
                    station_id,
                    future,
                    send_json,
                )
            )
            send_json(
                protocol.make_ack(
                    cmd,
                    request_id,
                    accepted=True,
                    message="cancel request sent",
                    active_request_id=active_request_id,
                    station_id=station_id,
                )
            )
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to request move cancellation: request_id=%s "
                "active_request_id=%s error=%s"
                % (request_id, active_request_id, exc)
            )
            send_json(protocol.make_error(cmd, request_id, "cancel_send_failed", str(exc)))

    def _on_cancel_move_response(
        self,
        request_id: str,
        active_request_id: str,
        station_id: Optional[int],
        future: Any,
        send_json: JsonSender,
    ) -> None:
        cmd = "cancel_move"
        try:
            response = future.result()
            goals_canceling = getattr(response, "goals_canceling", [])
            accepted = len(goals_canceling) > 0
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to get cancel response: request_id=%s "
                "active_request_id=%s error=%s"
                % (request_id, active_request_id, exc)
            )
            send_json(protocol.make_error(cmd, request_id, "cancel_response_failed", str(exc)))
            return

        if not accepted:
            with self._active_lock:
                if self._active_request_id == active_request_id:
                    self._active_cancel_requested = False
            self.get_logger().warning(
                "Cancel request rejected: request_id=%s active_request_id=%s "
                "station_id=%s"
                % (request_id, active_request_id, station_id)
            )
            send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "cancel_rejected",
                    "action server did not accept the cancel request",
                )
            )
            return

        self.get_logger().info(
            "Cancel request accepted: request_id=%s active_request_id=%s station_id=%s"
            % (request_id, active_request_id, station_id)
        )

    def _on_move_goal_response(
        self,
        request_id: str,
        station_id: int,
        future: Any,
        send_json: JsonSender,
    ) -> None:
        cmd = "move_to_station"
        is_current = self._detach_goal_response_timer(request_id)
        try:
            goal_handle = future.result()
        except Exception as exc:  # noqa: BLE001
            if is_current:
                self._clear_active(request_id)
            self.get_logger().error(
                "Failed to get goal response: request_id=%s station_id=%s error=%s"
                % (request_id, station_id, exc)
            )
            if is_current:
                send_json(
                    protocol.make_error(cmd, request_id, "goal_response_failed", str(exc))
                )
            return

        if not goal_handle.accepted:
            if is_current:
                self._clear_active(request_id)
            self.get_logger().warning(
                "Move goal rejected by action server: request_id=%s station_id=%s"
                % (request_id, station_id)
            )
            if is_current:
                send_json(
                    protocol.make_ack(
                        cmd,
                        request_id,
                        accepted=False,
                        message="goal rejected by action server",
                        station_id=station_id,
                    )
                )
            return

        with self._active_lock:
            if self._active_request_id == request_id:
                self._active_goal_handle = goal_handle
                cancel_requested = self._active_cancel_requested
                is_current = True
            else:
                cancel_requested = True
                is_current = False

        if not is_current:
            self.get_logger().error(
                "Late move goal acceptance after local request cleanup; cancel the "
                "orphaned goal immediately: request_id=%s station_id=%s"
                % (request_id, station_id)
            )
            self._cancel_orphaned_goal(request_id, station_id, goal_handle)
            return

        self.get_logger().info(
            "Move goal accepted: request_id=%s station_id=%s"
            % (request_id, station_id)
        )
        send_json(
            protocol.make_ack(
                cmd,
                request_id,
                accepted=True,
                message=(
                    "goal accepted; queued cancellation is being sent"
                    if cancel_requested
                    else "goal accepted"
                ),
                station_id=station_id,
            )
        )

        result_future = goal_handle.get_result_async()
        result_future.add_done_callback(
            lambda result: self._on_move_result(
                request_id,
                station_id,
                result,
                send_json,
            )
        )
        if cancel_requested:
            self._cancel_goal_after_late_acceptance(
                request_id,
                station_id,
                goal_handle,
            )

    def _on_move_goal_response_timeout(
        self,
        request_id: str,
        station_id: int,
        send_json: JsonSender,
    ) -> None:
        report_timeout = False
        with self._active_lock:
            if (
                self._active_request_id != request_id
                or self._active_goal_handle is not None
            ):
                return
            self._active_goal_response_timer = None
            self._active_cancel_requested = True
            if not self._active_goal_timeout_reported:
                self._active_goal_timeout_reported = True
                report_timeout = True

        if report_timeout:
            self.get_logger().error(
                "Timed out waiting for move goal response; queued protective "
                "cancellation for any late acceptance: request_id=%s station_id=%s "
                "timeout_sec=%.1f"
                % (
                    request_id,
                    station_id,
                    self.move_goal_response_timeout_sec,
                )
            )
            send_json(
                protocol.make_error(
                    "move_to_station",
                    request_id,
                    "goal_response_timeout",
                    "移动请求未被 Action 服务及时接受，正在安全核对机器人状态",
                )
            )

        if self._amr_is_confirmed_stationary():
            if self._clear_active(request_id, only_if_goal_pending=True):
                self.get_logger().warning(
                    "Released timed-out move reservation after fresh telemetry "
                    "confirmed the AMR is stationary: request_id=%s station_id=%s"
                    % (request_id, station_id)
                )
            return

        retry_timer = threading.Timer(
            2.0,
            self._on_move_goal_response_timeout,
            args=(request_id, station_id, send_json),
        )
        retry_timer.daemon = True
        with self._active_lock:
            if (
                self._active_request_id != request_id
                or self._active_goal_handle is not None
            ):
                return
            self._active_goal_response_timer = retry_timer
        retry_timer.start()
        self.get_logger().warning(
            "Keep timed-out move reservation until fresh telemetry confirms the "
            "AMR is stationary: request_id=%s station_id=%s"
            % (request_id, station_id)
        )

    def _amr_is_confirmed_stationary(self) -> bool:
        try:
            wrapper = self._state_cache.snapshot(
                "system",
                self.max_state_age_sec,
            ).get("system", {})
            data = wrapper.get("data") or {}
            return bool(
                wrapper.get("available")
                and not wrapper.get("stale")
                and data.get("executing_movement_task") is False
            )
        except Exception:  # noqa: BLE001 - safety check must fail closed
            return False

    def _detach_goal_response_timer(self, request_id: str) -> bool:
        timer: Optional[threading.Timer] = None
        with self._active_lock:
            is_current = self._active_request_id == request_id
            if is_current:
                timer = self._active_goal_response_timer
                self._active_goal_response_timer = None
        if timer is not None:
            timer.cancel()
        return is_current

    def _cancel_goal_after_late_acceptance(
        self,
        request_id: str,
        station_id: int,
        goal_handle: Any,
    ) -> None:
        self.get_logger().warning(
            "Send queued cancellation after move goal acceptance: "
            "request_id=%s station_id=%s"
            % (request_id, station_id)
        )
        try:
            cancel_future = goal_handle.cancel_goal_async()
            cancel_future.add_done_callback(
                lambda future: self._on_queued_cancel_response(
                    request_id,
                    station_id,
                    future,
                )
            )
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to send queued move cancellation: request_id=%s "
                "station_id=%s error=%s"
                % (request_id, station_id, exc)
            )

    def _on_queued_cancel_response(
        self,
        request_id: str,
        station_id: int,
        future: Any,
    ) -> None:
        try:
            response = future.result()
            accepted = bool(getattr(response, "goals_canceling", []))
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to get queued cancel response: request_id=%s "
                "station_id=%s error=%s"
                % (request_id, station_id, exc)
            )
            return
        log = self.get_logger().info if accepted else self.get_logger().warning
        log(
            "Queued move cancellation %s: request_id=%s station_id=%s"
            % ("accepted" if accepted else "rejected", request_id, station_id)
        )

    def _cancel_orphaned_goal(
        self,
        request_id: str,
        station_id: int,
        goal_handle: Any,
    ) -> None:
        try:
            result_future = goal_handle.get_result_async()
            result_future.add_done_callback(
                lambda future: self._on_orphaned_goal_result(
                    request_id,
                    station_id,
                    future,
                )
            )
            self._cancel_goal_after_late_acceptance(
                request_id,
                station_id,
                goal_handle,
            )
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to protect against orphaned move goal: request_id=%s "
                "station_id=%s error=%s"
                % (request_id, station_id, exc)
            )

    def _on_orphaned_goal_result(
        self,
        request_id: str,
        station_id: int,
        future: Any,
    ) -> None:
        try:
            wrapped_result = future.result()
            action_status = int(wrapped_result.status)
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warning(
                "Failed to get orphaned move result: request_id=%s station_id=%s "
                "error=%s"
                % (request_id, station_id, exc)
            )
            return
        self.get_logger().warning(
            "Orphaned move goal finished after protective cancellation: "
            "request_id=%s station_id=%s action_status=%s"
            % (request_id, station_id, action_status)
        )

    def _on_move_feedback(
        self,
        request_id: str,
        feedback_message: Any,
        send_json: JsonSender,
    ) -> None:
        with self._active_lock:
            if self._active_request_id != request_id:
                return
        feedback = feedback_message.feedback
        if self.log_feedback:
            self.get_logger().info(
                "Move feedback: request_id=%s cur_path_no=%s obstacle_paused=%s "
                "manual_paused=%s"
                % (
                    request_id,
                    int(feedback.cur_path_no),
                    bool(feedback.obstacle_paused),
                    bool(feedback.manual_paused),
                )
            )
        send_json(
            protocol.make_move_feedback(
                request_id,
                cur_path_no=int(feedback.cur_path_no),
                obstacle_paused=bool(feedback.obstacle_paused),
                manual_paused=bool(feedback.manual_paused),
            )
        )

    def _on_move_result(
        self,
        request_id: str,
        station_id: int,
        future: Any,
        send_json: JsonSender,
    ) -> None:
        cmd = "move_to_station"
        try:
            wrapped_result = future.result()
            result = wrapped_result.result
            self.get_logger().info(
                "Move result: request_id=%s success=%s error_code=%s "
                "action_status=%s"
                % (
                    request_id,
                    bool(result.result),
                    str(result.error_code),
                    int(wrapped_result.status),
                )
            )
            send_json(
                protocol.make_move_result(
                    request_id,
                    success=bool(result.result),
                    error_code=str(result.error_code),
                    action_status=int(wrapped_result.status),
                    station_id=station_id,
                )
            )
        except Exception as exc:  # noqa: BLE001
            self.get_logger().error(
                "Failed to get move result: request_id=%s error=%s"
                % (request_id, exc)
            )
            send_json(
                protocol.make_error(cmd, request_id, "action_result_failed", str(exc))
            )
        finally:
            self._clear_active(request_id)

    def _clear_active(
        self,
        request_id: str,
        *,
        only_if_goal_pending: bool = False,
    ) -> bool:
        timer: Optional[threading.Timer] = None
        cleared = False
        with self._active_lock:
            if (
                self._active_request_id == request_id
                and (
                    not only_if_goal_pending
                    or self._active_goal_handle is None
                )
            ):
                timer = self._active_goal_response_timer
                self._active_request_id = None
                self._active_goal_handle = None
                self._active_goal_future = None
                self._active_goal_response_timer = None
                self._active_goal_timeout_reported = False
                self._active_cancel_requested = False
                self._active_station_id = None
                self._active_started_at = None
                self._active_client_id = None
                self._active_client_peer = None
                cleared = True
        if timer is not None:
            timer.cancel()
        return cleared
