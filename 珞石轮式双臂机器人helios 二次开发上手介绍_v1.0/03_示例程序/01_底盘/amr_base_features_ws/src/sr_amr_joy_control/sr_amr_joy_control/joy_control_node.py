from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_srvs.srv import SetBool

from .mapping import map_velocity


class JoyControlNode(Node):
    """Publish chassis commands only while the configured deadman button is held."""

    def __init__(self) -> None:
        super().__init__("sr_amr_joy_control")
        self.declare_parameter("joy_topic", "/joy")
        self.declare_parameter("cmd_vel_topic", "/remote_control_cmd_vel")
        self.declare_parameter("linear_axis", 3)
        self.declare_parameter("angular_axis", 2)
        self.declare_parameter("deadman_button", 6)
        self.declare_parameter("linear_scale", 0.2)
        self.declare_parameter("angular_scale", 0.2)
        self.declare_parameter("deadzone", 0.1)
        self.declare_parameter("timeout_sec", 1.0)
        self.declare_parameter("obstacle_avoidance", True)

        self._linear_axis = int(self.get_parameter("linear_axis").value)
        self._angular_axis = int(self.get_parameter("angular_axis").value)
        self._deadman_button = int(self.get_parameter("deadman_button").value)
        self._linear_scale = float(self.get_parameter("linear_scale").value)
        self._angular_scale = float(self.get_parameter("angular_scale").value)
        self._deadzone = float(self.get_parameter("deadzone").value)
        self._timeout_sec = float(self.get_parameter("timeout_sec").value)
        self._obstacle_avoidance = bool(
            self.get_parameter("obstacle_avoidance").value
        )

        self._publisher = self.create_publisher(
            Twist, str(self.get_parameter("cmd_vel_topic").value), 10
        )
        self._remote_client = self.create_client(
            SetBool, "/remote_control_enabled"
        )
        self._oba_client = self.create_client(
            SetBool, "/remote_control_oba_enabled"
        )
        self.create_subscription(
            Joy,
            str(self.get_parameter("joy_topic").value),
            self._on_joy,
            10,
        )
        self.create_timer(0.1, self._watchdog)

        self._last_joy_time: Optional[float] = None
        self._deadman_active = False
        self._remote_enable_requested = False
        self._timed_out = False
        self.get_logger().info(
            "Joystick chassis control ready; hold button %d to drive"
            % self._deadman_button
        )

    def _button_pressed(self, message: Joy) -> bool:
        return (
            0 <= self._deadman_button < len(message.buttons)
            and bool(message.buttons[self._deadman_button])
        )

    def _set_remote_mode(self, enabled: bool) -> bool:
        request_sent = False
        if self._remote_client.service_is_ready():
            request = SetBool.Request()
            request.data = enabled
            self._remote_client.call_async(request)
            request_sent = True
        if self._oba_client.service_is_ready():
            request = SetBool.Request()
            request.data = self._obstacle_avoidance if enabled else True
            self._oba_client.call_async(request)
        return request_sent

    def _publish_stop(self) -> None:
        self._publisher.publish(Twist())

    def _on_joy(self, message: Joy) -> None:
        self._last_joy_time = self.get_clock().now().nanoseconds / 1e9
        self._timed_out = False
        pressed = self._button_pressed(message)

        if pressed and not self._deadman_active:
            self._deadman_active = True
            self.get_logger().info("Joystick drive enabled")
        elif not pressed and self._deadman_active:
            self._deadman_active = False
            self._remote_enable_requested = False
            self._publish_stop()
            self._set_remote_mode(False)
            self.get_logger().info("Joystick drive disabled")

        if not pressed:
            return

        if not self._remote_enable_requested:
            self._remote_enable_requested = self._set_remote_mode(True)

        velocity = map_velocity(
            message.axes,
            linear_axis=self._linear_axis,
            angular_axis=self._angular_axis,
            linear_scale=self._linear_scale,
            angular_scale=self._angular_scale,
            deadzone=self._deadzone,
        )
        command = Twist()
        command.linear.x = velocity.linear_x
        command.angular.z = velocity.angular_z
        self._publisher.publish(command)

    def _watchdog(self) -> None:
        if self._last_joy_time is None or self._timed_out:
            return
        now = self.get_clock().now().nanoseconds / 1e9
        if now - self._last_joy_time <= self._timeout_sec:
            return
        self._timed_out = True
        if self._deadman_active:
            self._deadman_active = False
            self._remote_enable_requested = False
            self._publish_stop()
            self._set_remote_mode(False)
            self.get_logger().error("Joystick timeout; chassis stop sent")

    def stop(self) -> None:
        self._publish_stop()
        self._set_remote_mode(False)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = JoyControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
