import json
from dataclasses import replace
from typing import Any, Union

from ..devices.arm_client import (
    MockArmClient,
    MockArmConfig,
    DualArmClient,
    ModbusArmClient,
    ModbusArmConfig,
    XCORE_MOVE_MOVEJ,
    XCORE_MOVE_MOVEL,
    XCORE_MOVE_MOVEABSJ,
)
ArmClient = Union[MockArmClient, ModbusArmClient, DualArmClient]


def build_arm_from_node(node: Any) -> ArmClient:
    arm_mode = get_str_param(node, "arm_client_mode", "modbus").strip().lower()
    arm: ArmClient
    if arm_mode == "modbus":
        arm = _build_modbus_arm(node)
        left_enabled = get_bool_param(node, "left_arm_modbus_enabled", True)
        torso_enabled = get_bool_param(node, "torso_modbus_enabled", True)
        if left_enabled:
            if not arm.config.enabled:
                raise ValueError(
                    "left_arm_modbus_enabled requires arm_modbus_enabled=true"
                )
            left_arm = ModbusArmClient(
                replace(
                    arm.config,
                    label=get_str_param(node, "left_arm_label", "左臂"),
                    enabled=True,
                    host=get_str_param(
                        node,
                        "left_arm_modbus_host",
                        "192.168.71.161",
                    ),
                    port=get_int_param(node, "left_arm_modbus_port", 502),
                    unit_id=get_int_param(node, "left_arm_modbus_unit_id", 1),
                    action_task_map={},
                )
            )
            torso = None
            if torso_enabled:
                torso = ModbusArmClient(
                    replace(
                        arm.config,
                        label=get_str_param(node, "torso_label", "躯干"),
                        enabled=True,
                        host=get_str_param(
                            node,
                            "torso_modbus_host",
                            "192.168.71.254",
                        ),
                        port=get_int_param(node, "torso_modbus_port", 502),
                        unit_id=get_int_param(node, "torso_modbus_unit_id", 1),
                        action_task_map={},
                    )
                )
            arm = DualArmClient(arm, left_arm, torso)
        elif torso_enabled:
            raise ValueError(
                "torso_modbus_enabled requires left_arm_modbus_enabled=true"
            )
    elif arm_mode == "mock":
        arm = _build_mock_arm(node)
    else:
        raise ValueError(
            "arm_client_mode must be exactly 'modbus' or 'mock'; got %r" % arm_mode
        )

    return arm


def _build_mock_arm(node: Any) -> MockArmClient:
    return MockArmClient(
        MockArmConfig(
            enabled=get_bool_param(node, "mock_arm_enabled", False),
            action_delay_sec=get_float_param(node, "mock_arm_action_delay_sec", 2.0),
            should_fail=get_bool_param(node, "mock_arm_should_fail", False),
        )
    )


def _build_modbus_arm(node: Any) -> ModbusArmClient:
    action_map_str = get_str_param(node, "arm_modbus_action_point_map", "")
    action_point_map = _parse_action_point_map(action_map_str)

    return ModbusArmClient(
        ModbusArmConfig(
            label="右臂",
            enabled=get_bool_param(node, "arm_modbus_enabled", True),
            host=get_str_param(node, "arm_modbus_host", "192.168.71.160"),
            port=get_int_param(node, "arm_modbus_port", 502),
            unit_id=get_int_param(node, "arm_modbus_unit_id", 1),
            timeout_sec=get_float_param(node, "arm_modbus_timeout_sec", 3.0),
            retries=get_int_param(node, "arm_modbus_retries", 1),
            poll_interval_sec=get_float_param(node, "arm_modbus_poll_interval_sec", 0.2),
            settle_delay_sec=get_float_param(node, "arm_modbus_settle_delay_sec", 0.1),
            command_mode=get_str_param(
                node,
                "arm_modbus_command_mode",
                "task_number",
            ),
            reg_task_command=get_int_param(node, "arm_reg_task_command", 40100),
            reg_task_complete=get_int_param(node, "arm_reg_task_complete", 40101),
            task_completion_mode=get_str_param(
                node,
                "arm_task_completion_mode",
                "nonzero",
            ),
            action_task_map={},

            reg_ext_reset=get_int_param(node, "arm_reg_ext_reset", 40000),
            reg_ext_cmd_set=get_int_param(node, "arm_reg_ext_cmd_set", 40001),
            reg_ext_resp_get=get_int_param(node, "arm_reg_ext_resp_get", 40002),
            reg_ext_request_data=get_int_param(node, "arm_reg_ext_request_data", 40003),
            request_data_length=get_int_param(node, "arm_reg_request_data_length", 8),

            reg_ext_error_code=get_int_param(node, "arm_reg_ext_error_code", 40011),
            reg_ext_resp_set=get_int_param(node, "arm_reg_ext_resp_set", 40012),
            reg_ext_response_data=get_int_param(node, "arm_reg_ext_response_data", 40013),
            response_data_length=get_int_param(node, "arm_reg_response_data_length", 8),

            reg_sta_robot_moving=_get_optional_int_param(node, "arm_reg_sta_robot_moving", 40021),
            reg_sta_program=_get_optional_int_param(node, "arm_reg_sta_program"),
            reg_sta_error_code=_get_optional_int_param(node, "arm_reg_sta_error_code", 40024),
            reg_sta_motor=_get_optional_int_param(node, "arm_reg_sta_motor", 40022),
            reg_sta_operation_mode=_get_optional_int_param(node, "arm_reg_sta_operation_mode", 40023),
            reg_sta_robot_is_busy=_get_optional_int_param(node, "arm_reg_sta_robot_is_busy", 40025),
            reg_sta_home=_get_optional_int_param(node, "arm_reg_sta_home", 40050),
            reg_ctrl_pptomain=_get_optional_int_param(node, "arm_reg_ctrl_pptomain", 40026),
            reg_ctrl_program_start=_get_optional_int_param(
                node, "arm_reg_ctrl_program_start", 40027
            ),
            reg_ctrl_program_stop=_get_optional_int_param(
                node, "arm_reg_ctrl_program_stop", 40028
            ),
            reg_sta_program_reset=_get_optional_int_param(
                node, "arm_reg_sta_program_reset", 40029
            ),
            reg_sta_program_full=_get_optional_int_param(
                node, "arm_reg_sta_program_full", 40031
            ),
            reg_ctrl_switch_auto_motoron=_get_optional_int_param(
                node, "arm_reg_ctrl_switch_auto_motoron", 40032
            ),
            reg_ctrl_motor_on=_get_optional_int_param(
                node, "arm_reg_ctrl_motor_on", 40035
            ),
            reg_ctrl_estop_reset_clear_alarm=_get_optional_int_param(
                node, "arm_reg_ctrl_estop_reset_clear_alarm", 40036
            ),
            reg_ctrl_switch_operation_auto=_get_optional_int_param(
                node, "arm_reg_ctrl_switch_operation_auto", 40037
            ),

            auto_power_on_startup=get_bool_param(
                node, "arm_auto_power_on_startup", True
            ),
            auto_power_on_timeout_sec=get_float_param(
                node, "arm_auto_power_on_timeout_sec", 120.0
            ),

            wait_for_motion_complete=get_bool_param(
                node, "arm_modbus_wait_motion_complete", True
            ),
            motion_poll_timeout_sec=get_float_param(
                node, "arm_modbus_motion_timeout_sec", 60.0
            ),
            action_point_map=action_point_map,
        )
    )


def _parse_action_point_map(raw: str) -> dict:
    if not raw or not raw.strip():
        from ..devices.arm_client import DEFAULT_ACTION_POINT_MAP
        return dict(DEFAULT_ACTION_POINT_MAP)

    raw = raw.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"arm_modbus_action_point_map is invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("arm_modbus_action_point_map must be a JSON object")

    result = {}
    move_type_map = {
        "moveabsj": XCORE_MOVE_MOVEABSJ,
        "movej": XCORE_MOVE_MOVEJ,
        "movel": XCORE_MOVE_MOVEL,
    }
    valid_move_types = {
        XCORE_MOVE_MOVEABSJ,
        XCORE_MOVE_MOVEJ,
        XCORE_MOVE_MOVEL,
    }
    for action_name, entry in parsed.items():
        name = str(action_name).strip()
        if not name:
            raise ValueError("arm action names must not be empty")
        try:
            if isinstance(entry, dict):
                point_id = int(entry["point_id"])
                raw_move_type = entry.get("move_type", XCORE_MOVE_MOVEJ)
                if isinstance(raw_move_type, str):
                    move_type = move_type_map.get(raw_move_type.strip().lower())
                    if move_type is None:
                        raise ValueError(
                            "move_type must be MoveAbsJ, MoveJ, MoveL, 1, 2, or 3"
                        )
                else:
                    move_type = int(raw_move_type)
            elif isinstance(entry, (int, str)) and not isinstance(entry, bool):
                point_id = int(entry)
                move_type = XCORE_MOVE_MOVEJ
            else:
                raise ValueError("entry must be a point id or an object")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                "invalid arm action mapping for %r: %s" % (name, exc)
            ) from exc
        if point_id <= 0:
            raise ValueError("arm point_id for %r must be > 0" % name)
        if move_type not in valid_move_types:
            raise ValueError("arm move_type for %r must be 1, 2, or 3" % name)
        result[name] = {"point_id": point_id, "move_type": move_type}
    return result


def _get_optional_int_param(node: Any, name: str, default: Any = None) -> Any:
    value = get_param_value(node, name, default)
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in ("", "none", "null", "-1", "disabled"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"ROS parameter {name} must be an integer or disabled") from exc


def get_param_value(node: Any, name: str, default: Any) -> Any:
    try:
        return node.get_parameter(name).value
    except Exception:  # noqa: BLE001
        return default


def get_str_param(node: Any, name: str, default: str) -> str:
    return str(get_param_value(node, name, default))


def get_int_param(node: Any, name: str, default: int) -> int:
    try:
        return int(get_param_value(node, name, default))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"ROS parameter {name} must be an integer") from exc


def get_float_param(node: Any, name: str, default: float) -> float:
    try:
        return float(get_param_value(node, name, default))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"ROS parameter {name} must be a number") from exc


def get_bool_param(node: Any, name: str, default: bool) -> bool:
    value = get_param_value(node, name, default)
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"ROS parameter {name} must be true or false")
