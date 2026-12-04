from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class VelocityCommand:
    linear_x: float
    angular_z: float


def _axis(axes: Sequence[float], index: int, deadzone: float) -> float:
    if index < 0 or index >= len(axes):
        return 0.0
    value = float(axes[index])
    if not math.isfinite(value) or abs(value) < deadzone:
        return 0.0
    return max(-1.0, min(1.0, value))


def map_velocity(
    axes: Sequence[float],
    *,
    linear_axis: int,
    angular_axis: int,
    linear_scale: float,
    angular_scale: float,
    deadzone: float,
) -> VelocityCommand:
    """Convert joystick axes into a bounded chassis velocity command."""
    return VelocityCommand(
        linear_x=_axis(axes, linear_axis, deadzone) * linear_scale,
        angular_z=_axis(axes, angular_axis, deadzone) * angular_scale,
    )
