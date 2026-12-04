import time
from typing import Any, Dict, Optional


RATE_LIMIT_EXEMPT_COMMANDS = {
    "cancel",
    "cancel_move",
    "get_battery_state",
    "battery",
    "battery_state",
    "get_system_state",
    "system",
    "system_state",
    "get_state",
    "state",
    "get_status",
    "status",
    "subscribe_state",
    "unsubscribe_state",
    "ping",
}


def now_timestamp() -> float:
    return time.time()


def base_message(
    msg_type: str,
    *,
    cmd: Optional[str] = None,
    request_id: Optional[str] = None,
    **fields: Any,
) -> Dict[str, Any]:
    message: Dict[str, Any] = {
        "type": msg_type,
        "timestamp": now_timestamp(),
    }
    if cmd is not None:
        message["cmd"] = cmd
    if request_id is not None:
        message["request_id"] = request_id
    message.update(fields)
    return message


def make_hello(client_id: int) -> Dict[str, Any]:
    return base_message(
        "hello",
        protocol="ndjson-v1",
        server="amr_modbus_bridge",
        client_id=client_id,
    )


def make_ack(
    cmd: str,
    request_id: str,
    *,
    accepted: bool = True,
    message: Optional[str] = None,
    **fields: Any,
) -> Dict[str, Any]:
    payload = base_message(
        "ack",
        cmd=cmd,
        request_id=request_id,
        accepted=accepted,
        **fields,
    )
    if message:
        payload["message"] = message
    return payload


def make_error(
    cmd: Optional[str],
    request_id: Optional[str],
    error_code: str,
    message: str,
) -> Dict[str, Any]:
    return base_message(
        "error",
        cmd=cmd,
        request_id=request_id,
        error_code=error_code,
        message=message,
    )


def make_state(
    cmd: str,
    request_id: str,
    state: Dict[str, Any],
) -> Dict[str, Any]:
    return base_message(
        "state",
        cmd=cmd,
        request_id=request_id,
        state=state,
    )


def make_status(
    cmd: str,
    request_id: str,
    status: Dict[str, Any],
) -> Dict[str, Any]:
    return base_message(
        "status",
        cmd=cmd,
        request_id=request_id,
        status=status,
    )


def make_pong(cmd: str, request_id: str) -> Dict[str, Any]:
    return base_message("pong", cmd=cmd, request_id=request_id)


def make_move_feedback(
    request_id: str,
    *,
    cur_path_no: int,
    obstacle_paused: bool,
    manual_paused: bool,
) -> Dict[str, Any]:
    return base_message(
        "feedback",
        cmd="move_to_station",
        request_id=request_id,
        cur_path_no=cur_path_no,
        obstacle_paused=obstacle_paused,
        manual_paused=manual_paused,
    )


def make_move_result(
    request_id: str,
    *,
    success: bool,
    error_code: str,
    action_status: int,
    station_id: Optional[int] = None,
) -> Dict[str, Any]:
    fields: Dict[str, Any] = {
        "success": success,
        "result": success,
        "error_code": error_code,
        "action_status": action_status,
        "arrived": bool(success),
    }
    if station_id is not None:
        fields["station_id"] = station_id

    return base_message(
        "result",
        cmd="move_to_station",
        request_id=request_id,
        **fields,
    )


def make_arm_status(
    request_id: str,
    arm_status: Dict[str, Any],
) -> Dict[str, Any]:
    return base_message(
        "arm_status",
        cmd="get_arm_status",
        request_id=request_id,
        arms=arm_status,
    )
