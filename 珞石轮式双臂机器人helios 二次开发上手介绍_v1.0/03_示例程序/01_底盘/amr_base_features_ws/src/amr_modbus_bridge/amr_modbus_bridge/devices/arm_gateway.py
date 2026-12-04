"""Guarded, single-command access to the configured xCore Modbus controllers.

This module intentionally contains no customer workflow, station sequencing,
automatic-door, or pre-processing-device logic.  Each request performs one
explicit arm operation only.
"""

import asyncio
from typing import Any, Callable, Dict

from ..core import protocol
from .arm_client import ArmActionError
from .modbus_client import ModbusError

JsonSender = Callable[[Dict[str, Any]], None]


class ArmGateway:
    def __init__(self, bridge: Any, arm: Any, *, default_timeout_sec: float = 180.0) -> None:
        self.bridge = bridge
        self.arm = arm
        self.default_timeout_sec = float(default_timeout_sec)
        self._lock = asyncio.Lock()

    def _motion_is_active(self) -> bool:
        runtime = self.bridge.get_runtime_status(active_clients=0)
        return bool(runtime.get("active_move", {}).get("active"))

    def _controller(self, key: str) -> Any:
        selector = getattr(self.arm, "controller_for_key", None)
        if callable(selector):
            return selector(key)
        if key == "right_arm":
            return self.arm
        raise ArmActionError("当前机械臂配置不支持该控制器", error_code="arm_control_unavailable")

    async def send_status(self, request_id: str, send_json: JsonSender) -> None:
        try:
            status = await self.arm.get_status()
            if not isinstance(status.get("arms"), list):
                status = {"arms": [dict(status)], "ready": bool(status.get("ready", False))}
        except Exception as exc:  # noqa: BLE001
            status = {"arms": [{"label": "机械臂", "connected": False, "ready": False, "error": str(exc)}], "ready": False}
        send_json(protocol.make_arm_status(request_id, status))

    async def prepare(self, request_id: str, send_json: JsonSender) -> None:
        cmd = "prepare_arms"
        async with self._lock:
            if self._motion_is_active():
                send_json(protocol.make_error(cmd, request_id, "arm_prepare_move_active", "AMR 正在移动，拒绝切换机械臂模式或上电"))
                return
            try:
                result = await self.arm.initialize_startup()
            except ArmActionError as exc:
                send_json(protocol.make_error(cmd, request_id, exc.error_code, str(exc)))
                return
            except ModbusError as exc:
                send_json(protocol.make_error(cmd, request_id, "arm_prepare_modbus_error", str(exc)))
                return
        send_json(protocol.make_ack(cmd, request_id, message="机械臂自动模式与上电指令已下发", result=result))

    async def reset_estop(self, request_id: str, send_json: JsonSender) -> None:
        cmd = "reset_arm_estop"
        async with self._lock:
            if self._motion_is_active():
                send_json(protocol.make_error(cmd, request_id, "arm_estop_reset_move_active", "AMR 正在移动，拒绝复位机械臂急停"))
                return
            try:
                result = await self.arm.reset_estop_and_clear_alarm()
            except ArmActionError as exc:
                send_json(protocol.make_error(cmd, request_id, exc.error_code, str(exc)))
                return
            except ModbusError as exc:
                send_json(protocol.make_error(cmd, request_id, "arm_estop_reset_modbus_error", str(exc)))
                return
        send_json(protocol.make_ack(cmd, request_id, message="机械臂急停复位与报警清除指令已下发", result=result))

    async def manual_control(self, request_id: str, message: Dict[str, Any], send_json: JsonSender) -> None:
        cmd = "manual_arm_control"
        controller_key = str(message.get("controller") or "").strip()
        action = str(message.get("action") or "").strip()
        if action in {"open_gripper", "close_gripper"} and controller_key != "right_arm":
            send_json(protocol.make_error(cmd, request_id, "arm_control_invalid_controller", "夹爪开合只允许由右臂执行"))
            return
        async with self._lock:
            if action != "set_speed" and self._motion_is_active():
                send_json(protocol.make_error(cmd, request_id, "arm_control_move_active", "AMR 正在移动，拒绝机械臂控制"))
                return
            try:
                control = getattr(self._controller(controller_key), "run_manual_control", None)
                if not callable(control):
                    raise ArmActionError("当前机械臂配置不支持该操作", error_code="arm_control_unavailable")
                result = await control(action, speed_percent=message.get("speed_percent"))
            except ArmActionError as exc:
                send_json(protocol.make_error(cmd, request_id, exc.error_code, str(exc)))
                return
            except ModbusError as exc:
                send_json(protocol.make_error(cmd, request_id, "arm_control_modbus_error", str(exc)))
                return
        send_json(protocol.make_ack(cmd, request_id, message="机械臂控制指令已下发", result=result))

    async def run_action(self, request_id: str, message: Dict[str, Any], send_json: JsonSender) -> None:
        """Run one explicitly named or numbered controller action; no workflow is inferred."""
        cmd = "run_arm_action"
        controller_key = str(message.get("controller") or "").strip()
        action = str(message.get("action") or message.get("task_number") or "").strip()
        if not action:
            send_json(protocol.make_error(cmd, request_id, "missing_arm_action", "action 或 task_number 不能为空"))
            return
        try:
            timeout_sec = float(message.get("timeout_sec") or self.default_timeout_sec)
            if timeout_sec <= 0:
                raise ValueError
        except (TypeError, ValueError):
            send_json(protocol.make_error(cmd, request_id, "invalid_timeout", "timeout_sec 必须为正数"))
            return
        async with self._lock:
            if self._motion_is_active():
                send_json(protocol.make_error(cmd, request_id, "arm_action_move_active", "AMR 正在移动，拒绝机械臂动作"))
                return
            try:
                controller = self._controller(controller_key)
                await controller.preflight_action(action)
                result = await controller.run_action(
                    action,
                    task_id=request_id,
                    timeout_sec=timeout_sec,
                    cancel_event=asyncio.Event(),
                )
            except ArmActionError as exc:
                send_json(protocol.make_error(cmd, request_id, exc.error_code, str(exc)))
                return
            except ModbusError as exc:
                send_json(protocol.make_error(cmd, request_id, "arm_action_modbus_error", str(exc)))
                return
        send_json(protocol.make_ack(cmd, request_id, message="机械臂独立动作完成", result=result))
