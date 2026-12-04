import math

from sr_amr_joy_control.mapping import map_velocity


def test_maps_configured_axes_and_scale():
    command = map_velocity(
        [0.0, 0.0, -0.5, 0.75],
        linear_axis=3,
        angular_axis=2,
        linear_scale=0.2,
        angular_scale=0.4,
        deadzone=0.1,
    )
    assert command.linear_x == 0.15
    assert command.angular_z == -0.2


def test_invalid_small_and_non_finite_axes_are_zero():
    command = map_velocity(
        [math.nan, 0.05],
        linear_axis=0,
        angular_axis=1,
        linear_scale=1.0,
        angular_scale=1.0,
        deadzone=0.1,
    )
    assert command.linear_x == 0.0
    assert command.angular_z == 0.0


def test_missing_axis_is_zero():
    command = map_velocity(
        [],
        linear_axis=3,
        angular_axis=2,
        linear_scale=1.0,
        angular_scale=1.0,
        deadzone=0.1,
    )
    assert command.linear_x == 0.0
    assert command.angular_z == 0.0
