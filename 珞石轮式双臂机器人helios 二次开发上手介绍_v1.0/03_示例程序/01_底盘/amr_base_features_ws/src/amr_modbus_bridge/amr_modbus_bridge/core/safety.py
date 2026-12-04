"""Shared fail-closed checks for commands that can start AMR motion."""

from __future__ import annotations

import math
from numbers import Real
from typing import Any, Dict


# The AMR may leave a station at 5% or above.  Below this threshold it must
# remain parked and be recovered/charged before another movement is accepted.
MINIMUM_BATTERY_PERCENT = 5.0
MAXIMUM_LINEAR_SPEED_MPS = 0.01
MAXIMUM_ANGULAR_SPEED_RAD_S = 0.02


class MotionSafetyError(RuntimeError):
    """Raised when current telemetry cannot prove that motion may start safely."""


def _mapping(value: Any, name: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise MotionSafetyError(f"control precheck failed: {name} is unavailable")
    return value


def validate_motion_state(state: Dict[str, Any]) -> None:
    """Validate fresh AMR system and battery telemetry before sending a goal."""

    system = _mapping(state.get("system"), "system state")
    if system.get("available") is not True:
        raise MotionSafetyError("control precheck failed: system state is unavailable")
    if system.get("stale") is not False:
        raise MotionSafetyError("control precheck failed: system state is stale")
    system_data = _mapping(system.get("data"), "system state data")
    if system_data.get("estop_active") is not False:
        raise MotionSafetyError("control precheck failed: emergency stop is active")
    if system_data.get("location_state") != 3:
        raise MotionSafetyError(
            "control precheck failed: AMR localization is not running"
        )
    if system_data.get("executing_movement_task") is not False:
        raise MotionSafetyError(
            "control precheck failed: AMR is already executing movement"
        )
    # manual_control_oba_state is only the obstacle-avoidance setting used
    # while remote control is active.  It can remain enabled in automatic
    # mode, so only the AMR operation mode is a motion interlock here.
    if system_data.get("remote_control_active") is not False:
        raise MotionSafetyError(
            "control precheck failed: manual remote control is active"
        )
    if system_data.get("movement_task_manual_paused") is not False or system_data.get(
        "movement_task_obstacle_paused"
    ) is not False:
        raise MotionSafetyError(
            "control precheck failed: a previous movement remains paused"
        )

    velocities = {
        "linear_velocity_x": MAXIMUM_LINEAR_SPEED_MPS,
        "linear_velocity_y": MAXIMUM_LINEAR_SPEED_MPS,
        "angular_velocity": MAXIMUM_ANGULAR_SPEED_RAD_S,
    }
    for name, limit in velocities.items():
        value = system_data.get(name)
        if (
            isinstance(value, bool)
            or not isinstance(value, Real)
            or not math.isfinite(float(value))
        ):
            raise MotionSafetyError(
                f"control precheck failed: {name} is unavailable"
            )
        if abs(float(value)) > limit:
            raise MotionSafetyError(
                "control precheck failed: AMR has not stopped "
                f"({name}={float(value):.3f})"
            )

    battery = _mapping(state.get("battery"), "battery state")
    if battery.get("available") is not True:
        raise MotionSafetyError("control precheck failed: battery state is unavailable")
    if battery.get("stale") is not False:
        raise MotionSafetyError("control precheck failed: battery state is stale")
    battery_data = _mapping(battery.get("data"), "battery state data")
    charge_state = battery_data.get("state")
    if charge_state == 1:
        raise MotionSafetyError("control precheck failed: AMR is charging")
    if charge_state != 3:
        raise MotionSafetyError(
            "control precheck failed: battery charging state is unknown"
        )
    percentage = battery_data.get("remaining_percentage")
    if (
        isinstance(percentage, bool)
        or not isinstance(percentage, Real)
        or not math.isfinite(float(percentage))
    ):
        raise MotionSafetyError(
            "control precheck failed: battery percentage is unavailable"
        )
    if float(percentage) < MINIMUM_BATTERY_PERCENT:
        raise MotionSafetyError(
            "control precheck failed: battery must be at least "
            f"{MINIMUM_BATTERY_PERCENT:g}%"
        )
