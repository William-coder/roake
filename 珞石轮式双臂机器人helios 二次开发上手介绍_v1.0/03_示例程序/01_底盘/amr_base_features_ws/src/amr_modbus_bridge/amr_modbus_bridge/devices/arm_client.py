import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .modbus_client import ModbusError, ModbusTcpClient


class ArmActionError(Exception):
    """An arm error with a stable, operator-facing failure category."""

    def __init__(self, message: str, *, error_code: str = "arm_action_failed") -> None:
        super().__init__(message)
        self.error_code = error_code


class ArmActionCancelled(ArmActionError):
    def __init__(self, message: str = "右臂动作已取消") -> None:
        super().__init__(message, error_code="arm_action_cancelled")


class ArmActionTimeout(ArmActionError):
    def __init__(self, message: str = "右臂动作等待超时") -> None:
        super().__init__(message, error_code="arm_action_timeout")


@dataclass
class MockArmConfig:
    enabled: bool = False
    action_delay_sec: float = 2.0
    should_fail: bool = False

    def __post_init__(self) -> None:
        if self.action_delay_sec < 0:
            raise ValueError("mock arm action_delay_sec must be >= 0")


class MockArmClient:
    def __init__(self, config: Optional[MockArmConfig] = None) -> None:
        self.config = config or MockArmConfig()

    async def run_action(
        self,
        action: str,
        *,
        task_id: str,
        timeout_sec: float,
        cancel_event: asyncio.Event,
    ) -> Dict[str, Any]:
        if not self.config.enabled:
            raise ArmActionError(
                "模拟机械臂未启用，拒绝把未执行的动作判为成功",
                error_code="arm_mock_disabled",
            )

        started = time.monotonic()
        delay = max(0.0, float(self.config.action_delay_sec))
        while time.monotonic() - started < delay:
            if cancel_event.is_set():
                raise ArmActionCancelled("arm action cancelled")
            if timeout_sec > 0 and time.monotonic() - started > timeout_sec:
                raise ArmActionTimeout("arm action timed out")
            await asyncio.sleep(min(0.2, delay))

        if cancel_event.is_set():
            raise ArmActionCancelled("arm action cancelled")
        if self.config.should_fail:
            raise ArmActionError("mock arm action failed")

        return {
            "task_id": task_id,
            "action": action,
            "mock": True,
            "duration_sec": time.monotonic() - started,
        }

    async def get_status(self) -> Dict[str, Any]:
        """Return an explicit non-motion status for the operator dashboard."""

        return {
            "label": "机械臂",
            "enabled": self.config.enabled,
            "connected": self.config.enabled,
            "command_mode": "mock",
            "ready": self.config.enabled,
            "simulated": True,
        }

    async def preflight_action(self, action: str) -> None:
        if not self.config.enabled:
            raise ArmActionError(
                "模拟机械臂未启用，拒绝接受动作任务",
                error_code="arm_mock_disabled",
            )
        if not str(action).strip():
            raise ArmActionError("机械臂动作名不能为空", error_code="missing_arm_action")

    async def initialize_startup(self) -> Dict[str, Any]:
        """Keep the startup contract explicit when commissioning with a mock arm."""

        return {
            "label": "机械臂",
            "automatic_power_on": False,
            "simulated": True,
        }

    async def reset_estop_and_clear_alarm(self) -> Dict[str, Any]:
        raise ArmActionError(
            "模拟机械臂没有可复位的硬件急停",
            error_code="arm_mock_estop_reset_unavailable",
        )


XCORE_CMD_MOVE_TO_POINT = 10
XCORE_MOVE_MOVEABSJ = 1
XCORE_MOVE_MOVEJ = 2
XCORE_MOVE_MOVEL = 3

XCORE_EXT_ERROR_NONE = 0
XCORE_EXT_ERROR_UNSUPPORTED_CMD = 1
XCORE_EXT_ERROR_INVALID_PARAM = 2
XCORE_EXT_ERROR_CONTROL_FLAG = 3
XCORE_EXT_ERROR_ROBOT_BUSY = 4
XCORE_EXT_ERROR_ID_NOT_FOUND = 5
XCORE_EXT_ERROR_POINT_TYPE_MISMATCH = 6
XCORE_EXT_ERROR_AXIS_MISMATCH = 7
XCORE_EXT_ERROR_MODE_ERROR = 11
XCORE_EXT_ERROR_STATE_ERROR = 12
XCORE_EXT_ERROR_POWER_ERROR = 13
XCORE_EXT_ERROR_NOT_POSITION_MODE = 14
XCORE_EXT_ERROR_JOG_START_FAIL = 15
XCORE_EXT_ERROR_SINGULARITY = 20
XCORE_EXT_ERROR_ALREADY_AT_POINT = 21

XCORE_EXT_ERROR_MESSAGES = {
    XCORE_EXT_ERROR_UNSUPPORTED_CMD: "控制器不支持该指令",
    XCORE_EXT_ERROR_INVALID_PARAM: "动作参数无效",
    XCORE_EXT_ERROR_CONTROL_FLAG: "远程控制标志不正确（检查 ext_reset=1、ext_resp_set=0）",
    XCORE_EXT_ERROR_ROBOT_BUSY: "机器人正忙，未接受新动作",
    XCORE_EXT_ERROR_ID_NOT_FOUND: "未找到配置的点位、工具或工件编号",
    XCORE_EXT_ERROR_POINT_TYPE_MISMATCH: "点位类型与运动类型不匹配（关节点用 MoveAbsJ；笛卡尔点用 MoveJ/MoveL）",
    XCORE_EXT_ERROR_AXIS_MISMATCH: "配置轴数与机器人型号不匹配",
    XCORE_EXT_ERROR_MODE_ERROR: "机器人未处于自动模式",
    XCORE_EXT_ERROR_STATE_ERROR: "机器人状态不允许执行该动作",
    XCORE_EXT_ERROR_POWER_ERROR: "机器人电机未上电",
    XCORE_EXT_ERROR_NOT_POSITION_MODE: "机器人未处于位置控制模式",
    XCORE_EXT_ERROR_JOG_START_FAIL: "点动启动失败（算法错误）",
    XCORE_EXT_ERROR_SINGULARITY: "运动经过奇异点，控制器拒绝执行",
    XCORE_EXT_ERROR_ALREADY_AT_POINT: "机器人已在目标点位",
}

# No customer point names are baked into the base package.  Deployments that
# use point control must supply an explicit action-point map.
DEFAULT_ACTION_POINT_MAP: Dict[str, Dict[str, int]] = {}


REG_BASE = 40000

@dataclass
class ModbusArmConfig:
    label: str = "右臂"
    enabled: bool = True
    host: str = "192.168.71.160"
    port: int = 502
    unit_id: int = 1
    timeout_sec: float = 3.0
    retries: int = 1
    poll_interval_sec: float = 0.2
    settle_delay_sec: float = 0.1
    command_mode: str = "move_to_point"

    # Controller-side task-number handshake.  The configured RL program owns
    # the arm and torso motion; this bridge only exchanges task numbers.
    reg_task_command: int = REG_BASE + 100
    reg_task_complete: int = REG_BASE + 101
    task_completion_mode: str = "nonzero"
    action_task_map: Dict[str, int] = field(default_factory=dict)

    reg_ext_reset: int = REG_BASE + 0
    reg_ext_cmd_set: int = REG_BASE + 1
    reg_ext_resp_get: int = REG_BASE + 2
    reg_ext_request_data: int = REG_BASE + 3
    request_data_length: int = 8

    reg_ext_error_code: int = REG_BASE + 11
    reg_ext_resp_set: int = REG_BASE + 12
    reg_ext_response_data: int = REG_BASE + 13
    response_data_length: int = 8

    reg_sta_robot_moving: Optional[int] = REG_BASE + 21
    reg_sta_program: Optional[int] = None
    reg_sta_error_code: Optional[int] = REG_BASE + 24
    reg_sta_motor: Optional[int] = REG_BASE + 22
    reg_sta_operation_mode: Optional[int] = REG_BASE + 23
    reg_sta_robot_is_busy: Optional[int] = REG_BASE + 25
    reg_sta_home: Optional[int] = REG_BASE + 50
    reg_sta_alarm: Optional[int] = REG_BASE + 33
    reg_sta_estop: Optional[int] = REG_BASE + 34

    reg_ctrl_pptomain: Optional[int] = REG_BASE + 26
    reg_ctrl_program_start: Optional[int] = REG_BASE + 27
    reg_ctrl_program_stop: Optional[int] = REG_BASE + 28
    reg_sta_program_reset: Optional[int] = REG_BASE + 29
    reg_sta_program_full: Optional[int] = REG_BASE + 31
    reg_ctrl_switch_auto_motoron: Optional[int] = REG_BASE + 32
    reg_ctrl_motor_on: Optional[int] = REG_BASE + 35
    reg_ctrl_estop_reset_clear_alarm: Optional[int] = REG_BASE + 36
    reg_ctrl_switch_operation_auto: Optional[int] = REG_BASE + 37
    reg_ctrl_clear_alarm: Optional[int] = REG_BASE + 38
    reg_ctrl_estop_reset: Optional[int] = REG_BASE + 39
    reg_sta_collision_alarm: Optional[int] = REG_BASE + 40
    reg_ctrl_set_program_speed: Optional[int] = REG_BASE + 41
    reg_sta_program_speed: Optional[int] = REG_BASE + 42
    reg_sta_safe_door: Optional[int] = REG_BASE + 43
    reg_sta_soft_estop: Optional[int] = REG_BASE + 44

    auto_power_on_startup: bool = True
    auto_power_on_timeout_sec: float = 120.0

    wait_for_motion_complete: bool = True
    motion_poll_timeout_sec: float = 60.0
    action_point_map: Dict[str, Dict[str, int]] = field(
        default_factory=lambda: dict(DEFAULT_ACTION_POINT_MAP)
    )

    def __post_init__(self) -> None:
        mode = self.command_mode.strip().lower()
        if mode not in {"move_to_point", "rl_program", "task_number"}:
            raise ValueError(
                "arm command_mode must be 'move_to_point', 'rl_program', "
                "or 'task_number'"
            )
        self.command_mode = mode
        completion_mode = self.task_completion_mode.strip().lower()
        if completion_mode not in {"nonzero", "echo_task_number"}:
            raise ValueError(
                "arm task_completion_mode must be 'nonzero' or "
                "'echo_task_number'"
            )
        self.task_completion_mode = completion_mode
        if self.poll_interval_sec <= 0:
            raise ValueError("arm poll_interval_sec must be > 0")
        if self.settle_delay_sec < 0:
            raise ValueError("arm settle_delay_sec must be >= 0")
        if self.motion_poll_timeout_sec <= 0:
            raise ValueError("arm motion_poll_timeout_sec must be > 0")
        if self.auto_power_on_timeout_sec <= 0:
            raise ValueError("arm auto_power_on_timeout_sec must be > 0")
        if not 3 <= self.request_data_length <= 123:
            raise ValueError("arm request_data_length must be in range 3..123")
        if not 3 <= self.response_data_length <= 123:
            raise ValueError("arm response_data_length must be in range 3..123")

        required_registers = {
            "reg_ext_reset": self.reg_ext_reset,
            "reg_ext_cmd_set": self.reg_ext_cmd_set,
            "reg_ext_resp_get": self.reg_ext_resp_get,
            "reg_ext_request_data": self.reg_ext_request_data,
            "reg_ext_error_code": self.reg_ext_error_code,
            "reg_ext_resp_set": self.reg_ext_resp_set,
            "reg_ext_response_data": self.reg_ext_response_data,
            "reg_task_command": self.reg_task_command,
            "reg_task_complete": self.reg_task_complete,
        }
        optional_registers = {
            "reg_sta_robot_moving": self.reg_sta_robot_moving,
            "reg_sta_program": self.reg_sta_program,
            "reg_sta_error_code": self.reg_sta_error_code,
            "reg_sta_motor": self.reg_sta_motor,
            "reg_sta_operation_mode": self.reg_sta_operation_mode,
            "reg_sta_robot_is_busy": self.reg_sta_robot_is_busy,
            "reg_sta_home": self.reg_sta_home,
            "reg_sta_alarm": self.reg_sta_alarm,
            "reg_sta_estop": self.reg_sta_estop,
            "reg_ctrl_pptomain": self.reg_ctrl_pptomain,
            "reg_ctrl_program_start": self.reg_ctrl_program_start,
            "reg_ctrl_program_stop": self.reg_ctrl_program_stop,
            "reg_sta_program_reset": self.reg_sta_program_reset,
            "reg_sta_program_full": self.reg_sta_program_full,
            "reg_ctrl_switch_auto_motoron": self.reg_ctrl_switch_auto_motoron,
            "reg_ctrl_motor_on": self.reg_ctrl_motor_on,
            "reg_ctrl_estop_reset_clear_alarm": (
                self.reg_ctrl_estop_reset_clear_alarm
            ),
            "reg_ctrl_switch_operation_auto": (
                self.reg_ctrl_switch_operation_auto
            ),
            "reg_ctrl_clear_alarm": self.reg_ctrl_clear_alarm,
            "reg_ctrl_estop_reset": self.reg_ctrl_estop_reset,
            "reg_sta_collision_alarm": self.reg_sta_collision_alarm,
            "reg_ctrl_set_program_speed": self.reg_ctrl_set_program_speed,
            "reg_sta_program_speed": self.reg_sta_program_speed,
            "reg_sta_safe_door": self.reg_sta_safe_door,
            "reg_sta_soft_estop": self.reg_sta_soft_estop,
        }
        for name, address in {**required_registers, **optional_registers}.items():
            if address is not None and not 0 <= int(address) <= 65535:
                raise ValueError(f"arm {name} must be in range 0..65535 or disabled")

        if self.wait_for_motion_complete and (
            self.reg_sta_robot_moving is None
            and self.reg_sta_robot_is_busy is None
        ):
            raise ValueError(
                "arm motion completion requires reg_sta_robot_moving or "
                "reg_sta_robot_is_busy"
            )
        if self.auto_power_on_startup:
            startup_registers = {
                "reg_sta_operation_mode": self.reg_sta_operation_mode,
                "reg_sta_motor": self.reg_sta_motor,
            }
            missing = [
                name for name, address in startup_registers.items() if address is None
            ]
            if missing:
                raise ValueError(
                    "arm automatic startup requires registers: " + ", ".join(missing)
                )
            has_separate_controls = (
                self.reg_ctrl_switch_operation_auto is not None
                and self.reg_ctrl_motor_on is not None
            )
            if not has_separate_controls and self.reg_ctrl_switch_auto_motoron is None:
                raise ValueError(
                    "arm automatic startup requires separate mode/motor controls "
                    "or reg_ctrl_switch_auto_motoron"
                )
        if mode == "rl_program":
            rl_registers = {
                "reg_sta_program": self.reg_sta_program,
                "reg_ctrl_pptomain": self.reg_ctrl_pptomain,
                "reg_ctrl_program_start": self.reg_ctrl_program_start,
                "reg_ctrl_program_stop": self.reg_ctrl_program_stop,
                "reg_sta_program_reset": self.reg_sta_program_reset,
                "reg_sta_program_full": self.reg_sta_program_full,
            }
            missing = [name for name, address in rl_registers.items() if address is None]
            if missing:
                raise ValueError(
                    "arm rl_program mode requires registers: " + ", ".join(missing)
                )
        if mode == "task_number" and self.reg_task_command == self.reg_task_complete:
            raise ValueError("arm task command and completion registers must differ")


class ModbusArmClient:
    def __init__(self, config: Optional[ModbusArmConfig] = None) -> None:
        self.config = config or ModbusArmConfig()
        self.client = ModbusTcpClient(
            self.config.host,
            self.config.port,
            unit_id=self.config.unit_id,
            timeout_sec=self.config.timeout_sec,
            retries=self.config.retries,
        )
        self._initialized = False

    @property
    def label(self) -> str:
        return self.config.label or "机械臂"

    def supports_action(self, action: str) -> bool:
        """Return whether this controller owns the named workflow action."""

        mode = self.config.command_mode.strip().lower()
        if mode == "task_number":
            return action in self.config.action_task_map
        if mode == "move_to_point":
            return action in self.config.action_point_map
        return True

    def close(self) -> None:
        self.client.close()

    async def preflight(self) -> None:
        """Verify this arm can be started without issuing a motion command."""

        if not self.config.enabled:
            raise ArmActionError(
                "%s Modbus 控制已禁用，拒绝把未执行的动作判为成功" % self.label,
                error_code="arm_modbus_disabled",
            )
        try:
            if self.config.auto_power_on_startup:
                await self.initialize_startup()
            await self._do_sync(self._check_prerequisites)
            if self.config.command_mode.strip().lower() == "rl_program":
                program = await self._read_optional(
                    self.config.reg_sta_program,
                    "sta_program",
                )
                if program != 0:
                    raise ArmActionError(
                        "%s RL 程序已在运行，拒绝重复启动" % self.label,
                        error_code="arm_rl_program_already_running",
                    )
        except ArmActionError:
            raise
        except ModbusError as exc:
            details = str(exc)
            error_code = (
                "arm_connection_refused"
                if "connection refused" in details.lower()
                else "arm_modbus_communication_error"
            )
            raise ArmActionError(
                "%s Modbus 通信失败（%s:%d）：%s"
                % (self.label, self.config.host, self.config.port, details),
                error_code=error_code,
            ) from exc

    async def initialize_startup(self) -> Dict[str, Any]:
        """Switch xCore to automatic mode and power its motors at bridge startup."""

        if not self.config.enabled or not self.config.auto_power_on_startup:
            return {
                "label": self.label,
                "automatic_power_on": False,
                "skipped": True,
            }

        mode_reg = self.config.reg_sta_operation_mode
        motor_reg = self.config.reg_sta_motor
        combined_reg = self.config.reg_ctrl_switch_auto_motoron
        mode_control_reg = self.config.reg_ctrl_switch_operation_auto
        motor_control_reg = self.config.reg_ctrl_motor_on
        use_separate_controls = (
            mode_control_reg is not None and motor_control_reg is not None
        )
        if mode_reg is None or motor_reg is None or (
            not use_separate_controls and combined_reg is None
        ):
            raise ArmActionError(
                "%s自动上电缺少必需寄存器配置" % self.label,
                error_code="arm_auto_power_register_not_configured",
            )

        started = time.monotonic()
        deadline = started + self.config.auto_power_on_timeout_sec
        last_mode: Optional[int] = None
        last_motor: Optional[int] = None
        last_error: Optional[Exception] = None
        mode_pulse_sent = False
        motor_pulse_sent = False
        combined_pulse_sent = False

        while time.monotonic() < deadline:
            try:
                last_mode = await self._read_optional(
                    mode_reg,
                    "sta_operation_mode",
                )
                last_motor = await self._read_optional(motor_reg, "sta_motor")
                # These controls can behave as edge-triggered switches on a
                # commissioned controller.  Never pulse a channel whose readback
                # is already 1; repeating the edge may switch it back off.
                if last_mode == 1 and last_motor == 1:
                    return {
                        "label": self.label,
                        "automatic_power_on": True,
                        "automatic_mode": True,
                        "motor_on": True,
                        "duration_sec": time.monotonic() - started,
                    }

                if use_separate_controls:
                    if last_mode != 1 and not mode_pulse_sent:
                        await self._do_sync(self._write_uint16, mode_control_reg, 0)
                        await asyncio.sleep(max(0.1, self.config.settle_delay_sec))
                        await self._pulse_register(
                            mode_control_reg,
                            "ctrl_switch_operation_auto",
                        )
                        mode_pulse_sent = True
                    elif last_motor != 1 and not motor_pulse_sent:
                        await self._do_sync(self._write_uint16, motor_control_reg, 0)
                        await asyncio.sleep(max(0.1, self.config.settle_delay_sec))
                        await self._pulse_register(
                            motor_control_reg,
                            "ctrl_motor_on",
                        )
                        motor_pulse_sent = True
                elif (
                    (last_mode != 1 or last_motor != 1)
                    and not combined_pulse_sent
                ):
                    # Compatibility fallback for older commissioned layouts.
                    await self._do_sync(self._write_uint16, combined_reg, 0)
                    await asyncio.sleep(max(0.1, self.config.settle_delay_sec))
                    await self._pulse_register(
                        combined_reg,
                        "ctrl_switch_auto_motoron",
                    )
                    combined_pulse_sent = True
                last_error = None
            except ModbusError as exc:
                # xCore may still be booting when the bridge service starts.
                last_error = exc

            await asyncio.sleep(self.config.poll_interval_sec)

        detail = (
            "最后通信错误：%s" % last_error
            if last_error is not None
            else "sta_operation_mode=%s，sta_motor=%s" % (last_mode, last_motor)
        )
        raise ArmActionError(
            "%s自动切换模式并上电超时：%s" % (self.label, detail),
            error_code="arm_auto_power_on_timeout",
        )

    async def preflight_estop_reset(self) -> None:
        """Require an idle xCore before issuing an emergency-stop reset pulse."""

        if not self.config.enabled:
            raise ArmActionError(
                "%s Modbus 控制已禁用" % self.label,
                error_code="arm_modbus_disabled",
            )
        checks = (
            (self.config.reg_sta_robot_moving, "sta_robot_moving"),
            (self.config.reg_sta_robot_is_busy, "sta_robot_is_busy"),
            (self.config.reg_sta_program, "sta_program"),
        )
        for address, name in checks:
            if address is None:
                continue
            value = await self._read_optional(address, name)
            if value != 0:
                raise ArmActionError(
                    "%s当前不空闲（%s=%d），拒绝复位急停"
                    % (self.label, name, value),
                    error_code="arm_estop_reset_not_idle",
                )

    async def reset_estop_and_clear_alarm(self) -> Dict[str, Any]:
        """Pulse the configured xCore emergency-stop reset control."""

        await self.preflight_estop_reset()
        address = self.config.reg_ctrl_estop_reset_clear_alarm
        if address is None:
            raise ArmActionError(
                "%s未配置 ctrl_estop_reset_clear_alarm 寄存器" % self.label,
                error_code="arm_estop_reset_register_not_configured",
            )
        await self._do_sync(self._write_uint16, address, 0)
        await asyncio.sleep(max(0.1, self.config.settle_delay_sec))
        await self._pulse_register(address, "ctrl_estop_reset_clear_alarm")
        return {
            "label": self.label,
            "accepted": True,
            "register": address,
            "message": "急停复位和报警清除脉冲已下发",
        }

    async def run_manual_control(
        self, action: str, *, speed_percent: Optional[int] = None
    ) -> Dict[str, Any]:
        """Execute one explicitly selected, non-motion xCore control.

        This deliberately exposes no generic register write.  Every supported
        action has an idle preflight and uses the configured xCore function.
        """

        normalized = str(action).strip().lower()
        if normalized not in {
            "prepare", "switch_auto", "motor_on", "reset_arm", "pptomain",
            "clear_alarm", "clear_task_command", "estop_reset", "set_speed", "home", "open_gripper",
            "close_gripper", "start_rl_program", "stop_rl_program",
        }:
            raise ArmActionError("不支持的机械臂控制操作", error_code="arm_control_invalid_action")
        status = await self.get_status()
        if status.get("connected") is not True:
            raise ArmActionError(
                "%s Modbus 未连接" % self.label,
                error_code="arm_control_not_connected",
            )
        if status.get("robot_moving") is not False:
            raise ArmActionError(
                "%s当前仍在运动，拒绝执行控制操作" % self.label,
                error_code="arm_control_moving",
            )
        if normalized in {
            "pptomain", "prepare", "home", "open_gripper", "close_gripper",
            "start_rl_program", "stop_rl_program",
        } and status.get("task_handshake_idle") is not True:
            raise ArmActionError(
                "%s任务握手未清零，拒绝切换状态或复位程序指针" % self.label,
                error_code="arm_control_task_handshake_active",
            )

        if normalized == "home":
            unsafe = (
                status.get("automatic_mode") is not True
                or status.get("motor_on") is not True
                or status.get("alarm_active") is not False
                or status.get("estop_active") is not False
                or status.get("collision_alarm") is not False
                or status.get("safe_door_open") is not False
                or status.get("soft_estop_active") is not False
            )
            if unsafe:
                raise ArmActionError(
                    "%s不满足Home任务安全条件" % self.label,
                    error_code="arm_home_preflight_failed",
                )
            if status.get("at_home") is True:
                return {"label": self.label, "action": normalized, "changed": False, "at_home": True}
            result = await self._run_task_number("home", asyncio.Event(), 180.0)
            final_status = await self.get_status()
            if final_status.get("at_home") is not True:
                raise ArmActionError(
                    "%s任务111已完成，但sta_home仍不为1" % self.label,
                    error_code="arm_home_feedback_missing",
                )
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "at_home": True,
                **result,
            }

        if normalized in {"open_gripper", "close_gripper"}:
            unsafe = (
                status.get("automatic_mode") is not True
                or status.get("motor_on") is not True
                or status.get("alarm_active") is not False
                or status.get("estop_active") is not False
                or status.get("collision_alarm") is not False
                or status.get("safe_door_open") is not False
                or status.get("soft_estop_active") is not False
            )
            if unsafe:
                operation = "打开" if normalized == "open_gripper" else "抓紧"
                raise ArmActionError(
                    "%s不满足夹爪%s任务安全条件" % (self.label, operation),
                    error_code="arm_gripper_%s_preflight_failed"
                    % ("open" if normalized == "open_gripper" else "close"),
                )
            result = await self._run_task_number(
                normalized, asyncio.Event(), 60.0
            )
            return {
                "label": self.label,
                "action": normalized,
                "task_number": 999 if normalized == "open_gripper" else 888,
                **result,
            }

        if normalized == "prepare":
            result = await self.initialize_startup()
            return {"label": self.label, "action": normalized, **result}
        if normalized == "switch_auto":
            if status.get("automatic_mode") is True:
                return {"label": self.label, "action": normalized, "changed": False}
            await self._pulse_register(
                self.config.reg_ctrl_switch_operation_auto,
                "ctrl_switch_operation_auto",
            )
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "register": self.config.reg_ctrl_switch_operation_auto,
            }
        if normalized == "motor_on":
            if status.get("motor_on") is True:
                return {"label": self.label, "action": normalized, "changed": False}
            if status.get("automatic_mode") is not True:
                raise ArmActionError(
                    "%s未处于自动模式，拒绝上电" % self.label,
                    error_code="arm_control_not_automatic",
                )
            if status.get("alarm_active") is True or status.get("estop_active") is True:
                raise ArmActionError(
                    "%s仍有报警或急停，拒绝上电" % self.label,
                    error_code="arm_control_alarm_active",
                )
            await self._pulse_register(self.config.reg_ctrl_motor_on, "ctrl_motor_on")
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "register": self.config.reg_ctrl_motor_on,
            }
        if normalized == "reset_arm":
            return {
                "label": self.label,
                "action": normalized,
                **(await self.reset_estop_and_clear_alarm()),
            }
        if normalized == "pptomain":
            await self._pulse_register(self.config.reg_ctrl_pptomain, "ctrl_pptomain")
            return {"label": self.label, "action": normalized, "register": self.config.reg_ctrl_pptomain}
        if normalized == "start_rl_program":
            unsafe = (
                status.get("automatic_mode") is not True
                or status.get("motor_on") is not True
                or status.get("alarm_active") is not False
                or status.get("estop_active") is not False
                or status.get("collision_alarm") is not False
                or status.get("safe_door_open") is not False
                or status.get("soft_estop_active") is not False
            )
            if unsafe:
                raise ArmActionError(
                    "%s不满足 RL 程序启动安全条件" % self.label,
                    error_code="arm_rl_start_preflight_failed",
                )
            if status.get("program_idle") is not True:
                return {"label": self.label, "action": normalized, "changed": False}
            await self._pulse_register(
                self.config.reg_ctrl_program_start, "ctrl_program_start"
            )
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "register": self.config.reg_ctrl_program_start,
            }
        if normalized == "stop_rl_program":
            if status.get("program_idle") is True:
                return {"label": self.label, "action": normalized, "changed": False}
            await self._pulse_register(
                self.config.reg_ctrl_program_stop, "ctrl_program_stop"
            )
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "register": self.config.reg_ctrl_program_stop,
            }
        if normalized == "clear_alarm":
            await self._pulse_register(self.config.reg_ctrl_clear_alarm, "ctrl_clear_alarm")
            return {"label": self.label, "action": normalized, "register": self.config.reg_ctrl_clear_alarm}
        if normalized == "clear_task_command":
            task_complete = int(status.get("task_complete") or 0)
            if task_complete != 0:
                raise ArmActionError(
                    "%s任务完成反馈未清零（40101=%d），拒绝清除任务号"
                    % (self.label, task_complete),
                    error_code="arm_task_feedback_not_idle",
                )
            task_command = int(status.get("task_command") or 0)
            if task_command == 0:
                return {
                    "label": self.label,
                    "action": normalized,
                    "changed": False,
                    "task_command": 0,
                    "task_complete": 0,
                }
            await self._do_sync(
                self._write_uint16, self.config.reg_task_command, 0
            )
            final_command = await self._do_sync(
                self._read_uint16, self.config.reg_task_command
            )
            final_complete = await self._do_sync(
                self._read_uint16, self.config.reg_task_complete
            )
            if final_command != 0 or final_complete != 0:
                raise ArmActionError(
                    "%s任务号清零回读失败（40100=%d，40101=%d）"
                    % (self.label, final_command, final_complete),
                    error_code="arm_task_command_clear_failed",
                )
            return {
                "label": self.label,
                "action": normalized,
                "changed": True,
                "task_command": 0,
                "task_complete": 0,
            }
        if normalized == "estop_reset":
            await self._pulse_register(self.config.reg_ctrl_estop_reset, "ctrl_estop_reset")
            return {"label": self.label, "action": normalized, "register": self.config.reg_ctrl_estop_reset}

        if speed_percent is None or not 1 <= int(speed_percent) <= 100:
            raise ArmActionError("程序速度必须为 1 到 100 的整数", error_code="arm_control_invalid_speed")
        address = self.config.reg_ctrl_set_program_speed
        if address is None:
            raise ArmActionError(
                "%s未配置 ctrl_set_program_speed 寄存器" % self.label,
                error_code="arm_control_register_not_configured",
            )
        await self._do_sync(self._write_uint16, address, int(speed_percent))
        return {"label": self.label, "action": normalized, "register": address, "speed_percent": int(speed_percent)}

    async def preflight_action(self, action: str) -> None:
        """Validate the requested action before allowing the AMR to move."""
        name = str(action).strip()
        if not name:
            raise ArmActionError("机械臂动作名不能为空", error_code="missing_arm_action")
        await self.preflight()
        # RL mode always starts the already-loaded controller program through
        # PPToMain + ProgramStart.  The workflow action name is audit metadata
        # only; point IDs are exclusively a move_to_point concern.
        if self.config.command_mode == "rl_program":
            return
        if self.config.command_mode == "task_number":
            await self._do_sync(self._resolve_task_number, name)
            return
        await self._do_sync(self._resolve_action, name)

    def _resolve_task_number(self, action: str) -> int:
        name = str(action).strip()
        if name in self.config.action_task_map:
            task_number = int(self.config.action_task_map[name])
        else:
            try:
                task_number = int(name)
            except (TypeError, ValueError) as exc:
                raise ArmActionError(
                    "%s动作 %r 未配置任务号；请设置 "
                    "AMR_ARM_MODBUS_ACTION_TASK_MAP" % (self.label, name),
                    error_code="arm_task_number_not_configured",
                ) from exc
        if not 1 <= task_number <= 65535:
            raise ArmActionError(
                "%s动作 %r 的任务号必须在 1..65535，0 保留用于清零"
                % (self.label, name),
                error_code="invalid_arm_task_number",
            )
        return task_number

    def _task_completion_matches(self, value: int, task_number: int) -> bool:
        if self.config.task_completion_mode == "echo_task_number":
            return value == task_number
        return value != 0

    async def _clear_task_command(self) -> None:
        try:
            await self._do_sync(
                self._write_uint16,
                self.config.reg_task_command,
                0,
            )
        except Exception:  # noqa: BLE001 - preserve the original failure
            pass

    async def _check_active_safety_alarm_during_task(self, stage: str) -> None:
        """Fail fast when a controller raises a live safety alarm mid-task.

        ``reg_sta_error_code`` is deliberately only diagnostic: xCore can keep
        historical error codes after the live alarm bit has cleared.
        """
        checks = (
            (self.config.reg_sta_alarm, "活动报警"),
            (self.config.reg_sta_estop, "急停"),
            (self.config.reg_sta_collision_alarm, "碰撞报警"),
            (self.config.reg_sta_safe_door, "安全门打开"),
            (self.config.reg_sta_soft_estop, "软急停"),
        )
        active = []
        for register, description in checks:
            if register is not None and await self._read_optional(register, description) == 1:
                active.append(description)
        if not active:
            return

        error_code = None
        if self.config.reg_sta_error_code is not None:
            error_code = await self._read_optional(
                self.config.reg_sta_error_code,
                "sta_error_code",
            )
        detail = "、".join(active)
        if error_code not in (None, 0):
            detail += "（控制器错误码 %d）" % error_code
        raise ArmActionError(
            "%s执行任务时检测到%s，已终止%s并清理任务号"
            % (self.label, detail, stage),
            error_code="arm_active_alarm_during_task",
        )

    async def _run_task_number(
        self,
        action: str,
        cancel_event: asyncio.Event,
        timeout_sec: float,
    ) -> Dict[str, Any]:
        task_number = await self._do_sync(self._resolve_task_number, action)
        command = await self._do_sync(
            self._read_uint16,
            self.config.reg_task_command,
        )
        complete = await self._do_sync(
            self._read_uint16,
            self.config.reg_task_complete,
        )
        if command != 0 or complete != 0:
            raise ArmActionError(
                "%s任务握手未空闲（%d=%d，%d=%d），拒绝覆盖残留状态"
                % (
                    self.label,
                    self.config.reg_task_command,
                    command,
                    self.config.reg_task_complete,
                    complete,
                ),
                error_code="arm_task_handshake_not_idle",
            )

        if (
            self.config.reg_sta_robot_moving is not None
            and await self._read_optional(
                self.config.reg_sta_robot_moving, "sta_robot_moving"
            ) != 0
        ):
            raise ArmActionError(
                "%s当前仍在运动（sta_robot_moving 非零），拒绝覆盖任务邮箱"
                % self.label,
                error_code="arm_controller_moving",
            )

        program_reg = self.config.reg_sta_program
        program_was_running = (
            program_reg is not None
            and await self._read_optional(program_reg, "sta_program") != 0
        )

        started = time.monotonic()
        deadline = started + timeout_sec if timeout_sec > 0 else None

        def check_wait(stage: str) -> None:
            if cancel_event.is_set():
                raise ArmActionCancelled("%s%s时收到取消请求" % (self.label, stage))
            if deadline is not None and time.monotonic() > deadline:
                raise ArmActionTimeout(
                    "%s任务号 %d 在 %.1f 秒内未完成%s"
                    % (self.label, task_number, timeout_sec, stage)
                )

        try:
            await self._do_sync(
                self._write_uint16,
                self.config.reg_task_command,
                task_number,
            )

            # A running RL main program is the task-mailbox consumer.  In
            # that state, publish the next task directly and leave the program
            # running.  Only bootstrap PPToMain + ProgramStart when it was
            # genuinely idle before this task arrived.
            if not program_was_running:
                await self._pulse_register(
                    self.config.reg_ctrl_pptomain,
                    "ctrl_pptomain",
                )
                while True:
                    check_wait("等待 RL 程序复位就绪")
                    await self._check_active_safety_alarm_during_task(
                        "等待 RL 程序复位就绪"
                    )
                    is_busy = 0
                    if self.config.reg_sta_robot_is_busy is not None:
                        is_busy = await self._read_optional(
                            self.config.reg_sta_robot_is_busy,
                            "sta_robot_is_busy",
                        )
                    is_reset = await self._read_optional(
                        self.config.reg_sta_program_reset,
                        "sta_program_reset",
                    )
                    if not is_busy and is_reset == 1:
                        break
                    await asyncio.sleep(self.config.poll_interval_sec)

                await self._pulse_register(
                    self.config.reg_ctrl_program_start,
                    "ctrl_program_start",
                )
            while True:
                check_wait(
                    "等待 %d 完成反馈" % self.config.reg_task_complete
                )
                await self._check_active_safety_alarm_during_task(
                    "等待 %d 完成反馈" % self.config.reg_task_complete
                )
                complete = await self._do_sync(
                    self._read_uint16,
                    self.config.reg_task_complete,
                )
                if self._task_completion_matches(complete, task_number):
                    break
                await asyncio.sleep(self.config.poll_interval_sec)

            await self._do_sync(
                self._write_uint16,
                self.config.reg_task_command,
                0,
            )
            while True:
                check_wait("等待 %d 清零" % self.config.reg_task_complete)
                await self._check_active_safety_alarm_during_task(
                    "等待 %d 清零" % self.config.reg_task_complete
                )
                complete = await self._do_sync(
                    self._read_uint16,
                    self.config.reg_task_complete,
                )
                if complete == 0:
                    break
                await asyncio.sleep(self.config.poll_interval_sec)

        except BaseException:
            await self._clear_task_command()
            raise

        return {
            "task_number": task_number,
            "task_command_register": self.config.reg_task_command,
            "task_complete_register": self.config.reg_task_complete,
            "task_completion_mode": self.config.task_completion_mode,
            "used_running_rl_program": program_was_running,
            "program_stopped": False,
        }

    async def _run_task_number_on_running_program(
        self,
        action: str,
        cancel_event: asyncio.Event,
        timeout_sec: float,
    ) -> Dict[str, Any]:
        """Send a mailbox task to an already-running, idle RL main program.

        This narrow path is for the right gripper-open task only.  It never
        changes the RL program pointer or emits start/stop pulses, so it is
        safe to use only while the controller reports no physical motion and
        the 40100/40101 handshake is completely idle.
        """
        task_number = await self._do_sync(self._resolve_task_number, action)
        command = await self._do_sync(self._read_uint16, self.config.reg_task_command)
        complete = await self._do_sync(self._read_uint16, self.config.reg_task_complete)
        if command != 0 or complete != 0:
            raise ArmActionError(
                "%s任务握手未空闲（%d=%d，%d=%d），拒绝覆盖正在处理的任务"
                % (
                    self.label,
                    self.config.reg_task_command,
                    command,
                    self.config.reg_task_complete,
                    complete,
                ),
                error_code="arm_task_handshake_not_idle",
            )

        started = time.monotonic()
        deadline = started + timeout_sec if timeout_sec > 0 else None

        def check_wait(stage: str) -> None:
            if cancel_event.is_set():
                raise ArmActionCancelled("%s%s时收到取消请求" % (self.label, stage))
            if deadline is not None and time.monotonic() > deadline:
                raise ArmActionTimeout(
                    "%s运行中 RL 任务号 %d 在 %.1f 秒内未完成%s"
                    % (self.label, task_number, timeout_sec, stage)
                )

        try:
            await self._do_sync(self._write_uint16, self.config.reg_task_command, task_number)
            while True:
                check_wait("等待夹爪任务完成反馈")
                await self._check_active_safety_alarm_during_task(
                    "等待夹爪任务完成反馈"
                )
                complete = await self._do_sync(self._read_uint16, self.config.reg_task_complete)
                if self._task_completion_matches(complete, task_number):
                    break
                await asyncio.sleep(self.config.poll_interval_sec)

            await self._do_sync(self._write_uint16, self.config.reg_task_command, 0)
            while True:
                check_wait("等待夹爪任务完成反馈清零")
                await self._check_active_safety_alarm_during_task(
                    "等待夹爪任务完成反馈清零"
                )
                complete = await self._do_sync(self._read_uint16, self.config.reg_task_complete)
                if complete == 0:
                    break
                await asyncio.sleep(self.config.poll_interval_sec)
        except BaseException:
            await self._clear_task_command()
            raise

        return {
            "task_number": task_number,
            "task_command_register": self.config.reg_task_command,
            "task_complete_register": self.config.reg_task_complete,
            "task_completion_mode": self.config.task_completion_mode,
            "used_running_rl_program": True,
            "program_stopped": False,
        }

    def _read_status_snapshot(self) -> Dict[str, Any]:
        """Read xCore readiness registers without writing any register."""

        snapshot: Dict[str, Any] = {
            "label": self.label,
            "enabled": self.config.enabled,
            "host": self.config.host,
            "port": self.config.port,
            "unit_id": self.config.unit_id,
            "command_mode": self.config.command_mode,
            "configured_actions": sorted(self.config.action_task_map),
            "connected": False,
            "ready": False,
        }
        if not self.config.enabled:
            snapshot["error"] = "机械臂联调未启用"
            return snapshot

        # This deliberately omits sta_error_code.  It is not an operator-ready
        # condition for this project and must not be misread as a controller
        # alarm.  A single contiguous FC03 read keeps the dashboard lightweight.
        addresses = [
            address
            for address in (
                self.config.reg_sta_robot_moving,
                self.config.reg_sta_motor,
                self.config.reg_sta_operation_mode,
                self.config.reg_sta_robot_is_busy,
                self.config.reg_sta_program_reset,
                self.config.reg_sta_program,
                self.config.reg_sta_program_full,
                self.config.reg_sta_error_code,
                self.config.reg_sta_alarm,
                self.config.reg_sta_estop,
                self.config.reg_sta_collision_alarm,
                self.config.reg_sta_program_speed,
                self.config.reg_sta_safe_door,
                self.config.reg_sta_soft_estop,
            )
            if address is not None
        ]
        try:
            values: Dict[int, int] = {}
            if addresses:
                ordered = sorted(set(addresses))
                ranges: List[tuple[int, int]] = []
                first = previous = ordered[0]
                for address in ordered[1:]:
                    if address != previous + 1:
                        ranges.append((first, previous))
                        first = address
                    previous = address
                ranges.append((first, previous))
                for first, last in ranges:
                    registers = self._read_registers(first, last - first + 1)
                    values.update(
                        {address: registers[address - first] for address in range(first, last + 1)}
                    )
            home_address = self.config.reg_sta_home
            if home_address is not None and home_address not in values:
                values[home_address] = self._read_uint16(home_address)
            if self.config.reg_task_complete == self.config.reg_task_command + 1:
                task_values = self._read_registers(
                    self.config.reg_task_command,
                    2,
                )
                task_command, task_complete = task_values
            else:
                task_command = self._read_uint16(self.config.reg_task_command)
                task_complete = self._read_uint16(self.config.reg_task_complete)

            def status_value(address: Optional[int]) -> Optional[int]:
                return values.get(address) if address is not None else None

            mode = status_value(self.config.reg_sta_operation_mode)
            motor = status_value(self.config.reg_sta_motor)
            moving = status_value(self.config.reg_sta_robot_moving)
            busy = status_value(self.config.reg_sta_robot_is_busy)
            program = status_value(self.config.reg_sta_program)
            reset = status_value(self.config.reg_sta_program_reset)
            home = status_value(self.config.reg_sta_home)
            snapshot.update(
                connected=True,
                automatic_mode=(mode == 1) if mode is not None else None,
                motor_on=(motor == 1) if motor is not None else None,
                robot_moving=(moving == 1) if moving is not None else None,
                robot_busy=(busy == 1) if busy is not None else None,
                program_idle=(program == 0) if program is not None else None,
                program_reset=(reset == 1) if reset is not None else None,
                at_home=(home == 1) if home is not None else None,
                sta_home=home,
                task_command=task_command,
                task_complete=task_complete,
                task_handshake_idle=(task_command == 0 and task_complete == 0),
                program_full=status_value(self.config.reg_sta_program_full),
                error_code=status_value(self.config.reg_sta_error_code),
                alarm_active=(status_value(self.config.reg_sta_alarm) == 1)
                if self.config.reg_sta_alarm is not None else None,
                estop_active=(status_value(self.config.reg_sta_estop) == 1)
                if self.config.reg_sta_estop is not None else None,
                collision_alarm=(status_value(self.config.reg_sta_collision_alarm) == 1)
                if self.config.reg_sta_collision_alarm is not None else None,
                program_speed=status_value(self.config.reg_sta_program_speed),
                safe_door_open=(status_value(self.config.reg_sta_safe_door) == 1)
                if self.config.reg_sta_safe_door is not None else None,
                soft_estop_active=(status_value(self.config.reg_sta_soft_estop) == 1)
                if self.config.reg_sta_soft_estop is not None else None,
                program_full_test_override=(
                    status_value(self.config.reg_sta_program_full) in (2, 12)
                ) if self.config.reg_sta_program_full is not None else False,
            )
            required = [
                item
                for item in (
                    snapshot["automatic_mode"],
                    snapshot["motor_on"],
                    snapshot["task_handshake_idle"],
                    (not snapshot["alarm_active"])
                    if snapshot["alarm_active"] is not None else None,
                    (not snapshot["estop_active"])
                    if snapshot["estop_active"] is not None else None,
                    (not snapshot["collision_alarm"])
                    if snapshot["collision_alarm"] is not None else None,
                    (not snapshot["safe_door_open"])
                    if snapshot["safe_door_open"] is not None else None,
                    (not snapshot["soft_estop_active"])
                    if snapshot["soft_estop_active"] is not None else None,
                    (not snapshot["robot_moving"])
                    if snapshot["robot_moving"] is not None
                    else None,
                )
                if item is not None
            ]
            snapshot["ready"] = bool(required) and all(required)
        except ModbusError as exc:
            snapshot["error"] = str(exc)
        return snapshot

    async def get_status(self) -> Dict[str, Any]:
        """Read readiness only; this method never issues a motion pulse."""

        return await self._do_sync(self._read_status_snapshot)

    def _read_registers(self, address: int, count: int) -> List[int]:
        if not self.config.enabled:
            raise ModbusError("arm Modbus control is disabled")
        return self.client.read_holding_registers(address, count)

    def _write_register(self, address: int, value: int) -> None:
        if not self.config.enabled:
            return
        self.client.write_register(address, value)

    def _write_registers(self, address: int, values: List[int]) -> None:
        if not self.config.enabled:
            return
        for offset, value in enumerate(values):
            self.client.write_register(address + offset, value & 0xFFFF)

    def _read_uint16(self, address: int) -> int:
        values = self._read_registers(address, 1)
        return values[0]

    def _write_uint16(self, address: int, value: int) -> None:
        self._write_register(address, int(value) & 0xFFFF)

    def _do_sync(self, func, *args, **kwargs):
        return asyncio.to_thread(func, *args, **kwargs)

    async def _initialize_remote_control(self) -> None:
        await self._do_sync(self._write_uint16, self.config.reg_ext_cmd_set, 0)
        await self._do_sync(self._write_uint16, self.config.reg_ext_resp_get, 0)
        await self._do_sync(self._write_uint16, self.config.reg_ext_reset, 1)

        started = time.monotonic()
        while True:
            resp_set = await self._do_sync(self._read_uint16, self.config.reg_ext_resp_set)
            if resp_set == 0:
                break
            # A failed or interrupted previous command can leave a response
            # latched in xCore.  Acknowledge it before treating the channel as
            # unusable; otherwise every bridge restart waits for a bit that
            # will never clear by itself.
            await self._clear_response()
            if time.monotonic() - started > 5.0:
                raise ArmActionError(
                    "%s远程控制初始化超时：ext_resp_set 未在 5 秒内清零"
                    % self.label,
                    error_code="arm_remote_control_init_timeout",
                )
            await asyncio.sleep(self.config.poll_interval_sec)

        self._initialized = True

    async def _clear_response(self) -> None:
        await self._do_sync(self._write_uint16, self.config.reg_ext_resp_get, 1)
        await self._do_sync(self._write_uint16, self.config.reg_ext_cmd_set, 0)
        await asyncio.sleep(self.config.settle_delay_sec)

        started = time.monotonic()
        observed_active = False
        start_deadline_sec = min(5.0, timeout_sec) if timeout_sec > 0 else 5.0
        while True:
            resp_set = await self._do_sync(self._read_uint16, self.config.reg_ext_resp_set)
            if resp_set == 0:
                break
            if time.monotonic() - started > 5.0:
                raise ArmActionError(
                    "%s响应清理超时：ext_resp_set 未在 5 秒内清零"
                    % self.label,
                    error_code="arm_response_clear_timeout",
                )
            await asyncio.sleep(self.config.poll_interval_sec)

        await self._do_sync(self._write_uint16, self.config.reg_ext_resp_get, 0)

    async def _send_command(
        self,
        cmd_code: int,
        params: List[int],
        cancel_event: asyncio.Event,
        timeout_sec: float,
    ) -> List[int]:
        request = [0] * self.config.request_data_length
        request[0] = cmd_code & 0xFFFF
        for i, p in enumerate(params):
            if i + 1 < self.config.request_data_length:
                request[i + 1] = p & 0xFFFF

        await self._do_sync(
            self._write_registers,
            self.config.reg_ext_request_data,
            request,
        )
        await asyncio.sleep(self.config.settle_delay_sec)
        await self._do_sync(self._write_uint16, self.config.reg_ext_cmd_set, 1)

        started = time.monotonic()
        resp_set = 0
        ext_error = 0
        while True:
            if cancel_event.is_set():
                raise ArmActionCancelled("等待%s控制器响应时收到取消请求" % self.label)

            elapsed = time.monotonic() - started
            if timeout_sec > 0 and elapsed > timeout_sec:
                raise ArmActionTimeout("%s控制器在限定时间内未确认动作指令" % self.label)

            resp_set = await self._do_sync(self._read_uint16, self.config.reg_ext_resp_set)
            ext_error = await self._do_sync(self._read_uint16, self.config.reg_ext_error_code)

            if ext_error != XCORE_EXT_ERROR_NONE:
                await self._do_sync(self._write_uint16, self.config.reg_ext_cmd_set, 0)
                msg = XCORE_EXT_ERROR_MESSAGES.get(
                    ext_error,
                    "控制器返回未知外部错误码 %d" % ext_error,
                )
                raise ArmActionError(
                    "%s拒绝执行动作：%s" % (self.label, msg),
                    error_code="arm_controller_rejected_command",
                )

            if resp_set == 1:
                break

            await asyncio.sleep(self.config.poll_interval_sec)

        response = await self._do_sync(
            self._read_registers,
            self.config.reg_ext_response_data,
            self.config.response_data_length,
        )

        resp_cmd = response[0] if len(response) > 0 else -1
        resp_result = response[1] if len(response) > 1 else 1
        resp_err = response[2] if len(response) > 2 else 0

        if resp_cmd != cmd_code:
            await self._clear_response()
            raise ArmActionError(
                "%s响应的指令号不匹配：期望 %d，实际 %d"
                % (self.label, cmd_code, resp_cmd),
                error_code="arm_response_mismatch",
            )
        if resp_result != 0:
            await self._clear_response()
            raise ArmActionError(
                "%s执行“运动到点位”失败："
                "请求=(%d,%s)，xCore 响应=(%d,%d,%d)，ext_error_code=0。"
                "该码来自 ext_response_data，不能直接按 ext_error_code 的错误表解释；"
                "请由珞石/集成方确认命令响应错误码含义，"
                "以及远程 MoveToPoint 对 RL 工程编译和任务/程序指针状态的要求。"
                % (
                    self.label,
                    cmd_code,
                    ",".join(str(value) for value in params),
                    resp_cmd,
                    resp_result,
                    resp_err,
                ),
                error_code="arm_controller_command_failed",
            )

        await self._clear_response()
        return response

    async def _wait_motion_complete(
        self,
        cancel_event: asyncio.Event,
        timeout_sec: float,
    ) -> None:
        if not self.config.wait_for_motion_complete:
            return

        moving_reg = self.config.reg_sta_robot_moving
        busy_reg = self.config.reg_sta_robot_is_busy
        if moving_reg is None and busy_reg is None:
            return

        await asyncio.sleep(self.config.settle_delay_sec)

        started = time.monotonic()
        while True:
            if cancel_event.is_set():
                raise ArmActionCancelled("等待%s运动完成时收到取消请求" % self.label)

            elapsed = time.monotonic() - started
            if timeout_sec > 0 and elapsed > timeout_sec:
                raise ArmActionTimeout("%s运动在 %.1f 秒内未完成" % (self.label, elapsed))

            is_moving = False
            is_busy = False

            if moving_reg is not None:
                val = await self._do_sync(self._read_uint16, moving_reg)
                is_moving = bool(val)

            if busy_reg is not None:
                val = await self._do_sync(self._read_uint16, busy_reg)
                is_busy = bool(val)

            if is_moving or is_busy:
                observed_active = True

            if not observed_active and elapsed >= start_deadline_sec:
                raise ArmActionError(
                    "%s下发动作后 %.1f 秒内未观察到 moving/busy 启动信号，"
                    "拒绝把动作判为完成" % (self.label, elapsed),
                    error_code="arm_motion_start_not_observed",
                )

            if observed_active and not is_moving and not is_busy:
                await asyncio.sleep(self.config.settle_delay_sec)
                recheck_moving = False
                recheck_busy = False
                if moving_reg is not None:
                    val = await self._do_sync(self._read_uint16, moving_reg)
                    recheck_moving = bool(val)
                if busy_reg is not None:
                    val = await self._do_sync(self._read_uint16, busy_reg)
                    recheck_busy = bool(val)
                if not recheck_moving and not recheck_busy:
                    break

            await asyncio.sleep(self.config.poll_interval_sec)

    def _resolve_action(self, action: str) -> Dict[str, int]:
        action_map = self.config.action_point_map
        if action in action_map:
            entry = action_map[action]
            return {
                "point_id": int(entry.get("point_id", 1)),
                "move_type": int(entry.get("move_type", XCORE_MOVE_MOVEJ)),
            }

        try:
            point_id = int(action)
            return {"point_id": point_id, "move_type": XCORE_MOVE_MOVEJ}
        except (TypeError, ValueError):
            pass

        raise ArmActionError(
            "%s动作“%s”未配置对应点位。请配置该动作对应的 xCore 点位后再运行。"
            % (self.label, action),
            error_code="arm_action_not_configured",
        )

    def _check_prerequisites(self) -> None:
        if not self.config.enabled:
            return

        if self.config.reg_sta_operation_mode is not None:
            mode = self._read_uint16(self.config.reg_sta_operation_mode)
            if mode != 1:
                raise ArmActionError(
                    "%s未处于自动模式（sta_operation_mode=%d，期望 1）。"
                    "请在 xCore HMI 切换到自动模式。" % (self.label, mode),
                    error_code="arm_not_in_auto_mode",
                )

        if self.config.reg_sta_motor is not None:
            motor = self._read_uint16(self.config.reg_sta_motor)
            if motor != 1:
                raise ArmActionError(
                    "%s电机未上电（sta_motor=%d，期望 1）。"
                    "请确认急停释放后，在 xCore HMI 上使能电机。"
                    % (self.label, motor),
                    error_code="arm_motors_off",
                )

        if (
            self.config.command_mode.strip().lower() != "task_number"
            and self.config.reg_sta_home is not None
        ):
            home = self._read_uint16(self.config.reg_sta_home)
            if home != 1:
                raise ArmActionError(
                    "%s未处于复位位置（sta_home=%d，期望 1）。"
                    "请先执行已验证的复位程序，确认人员及周边设备安全。"
                    % (self.label, home),
                    error_code="arm_not_home",
                )

    async def _abort_remote_command(self) -> None:
        """Best-effort documented stop of the remote xCore command channel.

        This is used only for a software cancellation or timeout.  It closes
        the external-control handshake; the next explicit task initializes it
        again.  It is not a replacement for the hardware emergency stop.
        """

        self._initialized = False
        try:
            await self._do_sync(self._write_uint16, self.config.reg_ext_reset, 0)
            await self._do_sync(self._write_uint16, self.config.reg_ext_cmd_set, 0)
        except Exception:  # noqa: BLE001 - preserve the original stop result
            pass

    async def _pulse_register(self, address: Optional[int], name: str) -> None:
        if address is None:
            raise ArmActionError(
                "%s RL 程序控制缺少寄存器配置：%s" % (self.label, name),
                error_code="arm_rl_register_not_configured",
            )
        await self._do_sync(self._write_uint16, address, 1)
        try:
            await asyncio.sleep(max(0.1, self.config.settle_delay_sec))
        finally:
            # Edge-triggered xCore controls must be returned to zero so a
            # later bridge restart can generate a new rising edge.
            await self._do_sync(self._write_uint16, address, 0)

    async def _read_optional(self, address: Optional[int], name: str) -> int:
        if address is None:
            raise ArmActionError(
                "%s RL 程序控制缺少寄存器配置：%s" % (self.label, name),
                error_code="arm_rl_register_not_configured",
            )
        return await self._do_sync(self._read_uint16, address)

    async def _run_rl_program(
        self,
        cancel_event: asyncio.Event,
        timeout_sec: float,
    ) -> Dict[str, Any]:
        program_reg = self.config.reg_sta_program
        if program_reg is None:
            raise ArmActionError(
                "%s RL 程序控制缺少寄存器配置：sta_program" % self.label,
                error_code="arm_rl_register_not_configured",
            )

        if await self._read_optional(program_reg, "sta_program") != 0:
            raise ArmActionError(
                "%s RL 程序已在运行，拒绝重复启动" % self.label,
                error_code="arm_rl_program_already_running",
            )

        # The RL main program consumes 40100 as soon as it starts.  A task
        # number can remain after a prior manual/controller interruption, so
        # remove only an unacknowledged command before issuing ProgramStart.
        # Never write 40101: a nonzero acknowledgement must be resolved by
        # the RL program rather than being forged by the bridge.
        task_command = await self._do_sync(
            self._read_uint16, self.config.reg_task_command
        )
        task_complete = await self._do_sync(
            self._read_uint16, self.config.reg_task_complete
        )
        if task_complete != 0:
            raise ArmActionError(
                "%s RL 程序启动前任务反馈未清零（%d=%d），"
                "请等待 RL 程序清零反馈后再启动"
                % (self.label, self.config.reg_task_complete, task_complete),
                error_code="arm_rl_task_feedback_not_idle",
            )
        if task_command != 0:
            await self._do_sync(
                self._write_uint16, self.config.reg_task_command, 0
            )
            task_command = await self._do_sync(
                self._read_uint16, self.config.reg_task_command
            )
            if task_command != 0:
                raise ArmActionError(
                    "%s RL 程序启动前无法清零任务号（%d=%d）"
                    % (self.label, self.config.reg_task_command, task_command),
                    error_code="arm_rl_task_command_clear_failed",
                )

        started = time.monotonic()
        await self._pulse_register(self.config.reg_ctrl_pptomain, "ctrl_pptomain")

        while True:
            if cancel_event.is_set():
                raise ArmActionCancelled("等待%s程序复位时收到取消请求" % self.label)
            if timeout_sec > 0 and time.monotonic() - started > timeout_sec:
                raise ArmActionTimeout("%s RL 程序 PPToMain 等待超时" % self.label)

            is_busy = 0
            if self.config.reg_sta_robot_is_busy is not None:
                is_busy = await self._read_optional(
                    self.config.reg_sta_robot_is_busy,
                    "sta_robot_is_busy",
                )
            is_reset = await self._read_optional(
                self.config.reg_sta_program_reset,
                "sta_program_reset",
            )
            if not is_busy and is_reset == 1:
                break
            await asyncio.sleep(self.config.poll_interval_sec)

        await self._pulse_register(
            self.config.reg_ctrl_program_start,
            "ctrl_program_start",
        )

        accepted = False
        accepted_at = time.monotonic()
        while True:
            if cancel_event.is_set():
                raise ArmActionCancelled("%s RL 程序执行中收到取消请求" % self.label)
            elapsed = time.monotonic() - started
            if timeout_sec > 0 and elapsed > timeout_sec:
                raise ArmActionTimeout("%s RL 程序在 %.1f 秒内未完成" % (self.label, elapsed))

            program = await self._read_optional(program_reg, "sta_program")
            program_reset = await self._read_optional(
                self.config.reg_sta_program_reset,
                "sta_program_reset",
            )
            moving = 0
            if self.config.reg_sta_robot_moving is not None:
                moving = await self._read_optional(
                    self.config.reg_sta_robot_moving,
                    "sta_robot_moving",
                )

            if program == 1 or program_reset == 0 or moving == 1:
                accepted = True

            if accepted and program == 0 and moving == 0:
                return {
                    "program_reset": program_reset,
                    "program_full": await self._read_optional(
                        self.config.reg_sta_program_full,
                        "sta_program_full",
                    ),
                }

            if not accepted and time.monotonic() - accepted_at > 5.0:
                program_full = await self._read_optional(
                    self.config.reg_sta_program_full,
                    "sta_program_full",
                )
                raise ArmActionError(
                    "%s未接受 RL 程序启动脉冲（sta_program_full=%d）。"
                    "请确认当前工程已同步、程序指针在 main，并查看 xCore 日志。"
                    % (self.label, program_full),
                    error_code="arm_rl_program_start_rejected",
                )

            await asyncio.sleep(self.config.poll_interval_sec)

    async def _stop_rl_program(self) -> None:
        try:
            await self._pulse_register(
                self.config.reg_ctrl_program_stop,
                "ctrl_program_stop",
            )
        except Exception:  # noqa: BLE001 - preserve cancellation/timeout result
            pass

    async def run_action(
        self,
        action: str,
        *,
        task_id: str,
        timeout_sec: float,
        cancel_event: asyncio.Event,
    ) -> Dict[str, Any]:
        if not self.config.enabled:
            raise ArmActionError(
                "%s Modbus 控制已禁用，拒绝把未执行的动作判为成功" % self.label,
                error_code="arm_modbus_disabled",
            )

        started = time.monotonic()

        try:
            await self.preflight()

            if self.config.command_mode.strip().lower() == "rl_program":
                result = await self._run_rl_program(cancel_event, timeout_sec)
                return {
                    "task_id": task_id,
                    "action": action,
                    "modbus": True,
                    "command_mode": "rl_program",
                    "duration_sec": time.monotonic() - started,
                    **result,
                }

            if self.config.command_mode.strip().lower() == "task_number":
                result = await self._run_task_number(
                    action,
                    cancel_event,
                    timeout_sec,
                )
                return {
                    "task_id": task_id,
                    "action": action,
                    "modbus": True,
                    "command_mode": "task_number",
                    "duration_sec": time.monotonic() - started,
                    **result,
                }

            if not self._initialized:
                await self._initialize_remote_control()

            action_info = await self._do_sync(self._resolve_action, action)
            point_id = action_info["point_id"]
            move_type = action_info["move_type"]

            move_type_names = {
                XCORE_MOVE_MOVEABSJ: "MoveAbsj",
                XCORE_MOVE_MOVEJ: "MoveJ",
                XCORE_MOVE_MOVEL: "MoveL",
            }
            move_name = move_type_names.get(move_type, "unknown(%d)" % move_type)

            cmd_timeout = min(timeout_sec, 10.0) if timeout_sec > 0 else 10.0
            await self._send_command(
                XCORE_CMD_MOVE_TO_POINT,
                [move_type, point_id],
                cancel_event,
                cmd_timeout,
            )

            remaining = timeout_sec - (time.monotonic() - started) if timeout_sec > 0 else 0
            motion_timeout = min(max(remaining, 5.0), self.config.motion_poll_timeout_sec)
            await self._wait_motion_complete(cancel_event, motion_timeout)

        except (ArmActionCancelled, ArmActionTimeout):
            if self.config.command_mode.strip().lower() == "rl_program":
                await self._stop_rl_program()
            elif self.config.command_mode.strip().lower() == "task_number":
                await self._clear_task_command()
            else:
                await self._abort_remote_command()
            raise
        except ArmActionError:
            raise
        except ModbusError as exc:
            details = str(exc)
            error_code = (
                "arm_connection_refused"
                if "connection refused" in details.lower()
                else "arm_modbus_communication_error"
            )
            raise ArmActionError(
                "%s Modbus 通信失败（%s:%d）：%s"
                % (self.label, self.config.host, self.config.port, details),
                error_code=error_code,
            ) from exc
        except Exception as exc:
            raise ArmActionError(
                "%s动作执行异常：%s" % (self.label, str(exc)),
                error_code="arm_action_failed",
            ) from exc

        return {
            "task_id": task_id,
            "action": action,
            "modbus": True,
            "point_id": point_id,
            "move_type": move_name,
            "duration_sec": time.monotonic() - started,
        }


class DualArmClient:
    """Run one guarded operation across both arms and an optional torso.

    Both arms are preflighted before either start pulse is issued.  Once the
    two start coroutines are running, a failure on either arm raises the shared
    cancellation signal so the other client sends its documented RL stop pulse.
    This is still a software stop, not a replacement for the hardware E-stop.
    """

    label = "左右臂与躯干"

    def __init__(
        self,
        right_arm: ModbusArmClient,
        left_arm: ModbusArmClient,
        torso: Optional[ModbusArmClient] = None,
    ) -> None:
        self.right_arm = right_arm
        self.left_arm = left_arm
        self.torso = torso
        self.controllers = tuple(
            controller
            for controller in (right_arm, left_arm, torso)
            if controller is not None
        )

    def close(self) -> None:
        for controller in self.controllers:
            controller.close()

    def controller_for_key(self, controller_key: str) -> ModbusArmClient:
        controllers = {
            "right_arm": self.right_arm,
            "left_arm": self.left_arm,
            "torso": self.torso,
        }
        controller = controllers.get(str(controller_key).strip())
        if controller is None:
            raise ArmActionError("未知或未启用的控制器", error_code="arm_control_invalid_controller")
        return controller

    @staticmethod
    def _raise_arm_error(label: str, error: BaseException) -> None:
        if isinstance(error, ArmActionCancelled):
            raise ArmActionCancelled("%s动作已取消：%s" % (label, error))
        if isinstance(error, ArmActionTimeout):
            raise ArmActionTimeout("%s动作超时：%s" % (label, error))
        if isinstance(error, ArmActionError):
            raise ArmActionError(
                "%s动作失败：%s" % (label, error),
                error_code=error.error_code,
            )
        raise ArmActionError("%s动作异常：%s" % (label, error))

    async def _preflight(
        self, controllers: Optional[tuple[ModbusArmClient, ...]] = None
    ) -> None:
        """Check only the controllers participating in the next action.

        A serial hand-off intentionally leaves one manipulator away from Home
        while the next manipulator acts (for example torso lift before the
        right-arm grab).  Requiring every controller to be Home at each
        hand-off incorrectly prevents that next action.  Chassis moves still
        use their separate all-manipulators-home guard.
        """
        selected = controllers or self.controllers
        results = await asyncio.gather(
            *(controller.preflight() for controller in selected),
            return_exceptions=True,
        )
        for controller, result in zip(selected, results):
            if isinstance(result, BaseException):
                self._raise_arm_error(controller.label, result)

    async def initialize_startup(self) -> Dict[str, Any]:
        """Initialize all controllers concurrently and require all to succeed."""

        results = await asyncio.gather(
            *(controller.initialize_startup() for controller in self.controllers),
            return_exceptions=True,
        )
        for controller, result in zip(self.controllers, results):
            if isinstance(result, BaseException):
                self._raise_arm_error(controller.label, result)
        return {
            "automatic_power_on": True,
            "arms": results,
        }

    async def reset_estop_and_clear_alarm(self) -> Dict[str, Any]:
        """Preflight every controller before sending any reset pulse."""

        preflight = await asyncio.gather(
            *(
                controller.preflight_estop_reset()
                for controller in self.controllers
            ),
            return_exceptions=True,
        )
        for controller, result in zip(self.controllers, preflight):
            if isinstance(result, BaseException):
                self._raise_arm_error(controller.label, result)

        results = await asyncio.gather(
            *(
                controller.reset_estop_and_clear_alarm()
                for controller in self.controllers
            ),
            return_exceptions=True,
        )
        for controller, result in zip(self.controllers, results):
            if isinstance(result, BaseException):
                self._raise_arm_error(controller.label, result)
        return {"accepted": True, "arms": results}

    async def preflight_action(self, action: str) -> None:
        controllers = self._controllers_for_action(action)
        await self._preflight(controllers)
        results = await asyncio.gather(
            *(
                controller.preflight_action(action)
                for controller in controllers
            ),
            return_exceptions=True,
        )
        for controller, result in zip(controllers, results):
            if isinstance(result, BaseException):
                self._raise_arm_error(controller.label, result)

    def _controllers_for_action(self, action: str) -> tuple[ModbusArmClient, ...]:
        controllers = tuple(
            controller
            for controller in self.controllers
            if getattr(controller, "supports_action", lambda _action: True)(action)
        )
        if not controllers:
            raise ArmActionError(
                "动作未配置到右臂、左臂或躯干：%s" % action,
                error_code="arm_action_not_configured",
            )
        return controllers

    def _controller_for_key(self, controller_key: str) -> ModbusArmClient:
        expected = {"right_arm": "右臂", "left_arm": "左臂", "torso": "躯干"}.get(controller_key)
        for controller in self.controllers:
            if controller.label == expected:
                return controller
        raise ArmActionError("未配置控制器：%s" % controller_key, error_code="arm_controller_not_configured")

    async def run_task_number(self, controller_key: str, task_number: int, *, task_id: str, timeout_sec: float, cancel_event: asyncio.Event) -> Dict[str, Any]:
        controller = self._controller_for_key(controller_key)
        if not 1 <= int(task_number) <= 65535:
            raise ArmActionError("任务号必须在1～65535", error_code="invalid_arm_task_number")
        await controller.preflight()
        result = await controller._run_task_number(str(int(task_number)), cancel_event, timeout_sec)
        return {"task_id": task_id, "task_number": int(task_number), **result}

    async def get_status(self) -> Dict[str, Any]:
        """Collect all readiness snapshots concurrently, without motion."""

        results = await asyncio.gather(
            *(controller.get_status() for controller in self.controllers),
            return_exceptions=True,
        )
        arms: list[Dict[str, Any]] = []
        for controller, result in zip(self.controllers, results):
            if isinstance(result, BaseException):
                arms.append(
                    {
                        "label": controller.label,
                        "connected": False,
                        "ready": False,
                        "error": str(result),
                    }
                )
            else:
                arms.append(result)
        return {
            "arms": arms,
            "ready": bool(arms) and all(bool(arm.get("ready")) for arm in arms),
        }

    async def run_action(
        self,
        action: str,
        *,
        task_id: str,
        timeout_sec: float,
        cancel_event: asyncio.Event,
    ) -> Dict[str, Any]:
        controllers = self._controllers_for_action(action)
        await self._preflight(controllers)
        started = time.monotonic()
        shared_cancel = asyncio.Event()

        async def relay_cancel() -> None:
            await cancel_event.wait()
            shared_cancel.set()

        cancel_relay = asyncio.create_task(
            relay_cancel(), name=f"manipulator-cancel-{task_id}"
        )
        arm_tasks = {
            controller.label: asyncio.create_task(
                controller.run_action(
                    action,
                    task_id=task_id,
                    timeout_sec=timeout_sec,
                    cancel_event=shared_cancel,
                ),
                name=f"manipulator-{index}-{task_id}",
            )
            for index, controller in enumerate(controllers)
        }

        try:
            done, _pending = await asyncio.wait(
                set(arm_tasks.values()),
                return_when=asyncio.FIRST_EXCEPTION,
            )
            first_error = next(
                (
                    task.exception()
                    for task in done
                    if not task.cancelled() and task.exception() is not None
                ),
                None,
            )
            if first_error is not None:
                shared_cancel.set()

            results = await asyncio.gather(
                *arm_tasks.values(), return_exceptions=True
            )
            if first_error is not None:
                for label, result in zip(arm_tasks, results):
                    if result is first_error:
                        self._raise_arm_error(label, first_error)
            for label, result in zip(arm_tasks, results):
                if isinstance(result, BaseException):
                    self._raise_arm_error(label, result)

            return {
                "task_id": task_id,
                "action": action,
                "controllers": [controller.label for controller in controllers],
                "duration_sec": time.monotonic() - started,
                "results": {
                    controller.label: result
                    for controller, result in zip(controllers, results)
                },
            }
        finally:
            cancel_relay.cancel()
            try:
                await cancel_relay
            except asyncio.CancelledError:
                pass
