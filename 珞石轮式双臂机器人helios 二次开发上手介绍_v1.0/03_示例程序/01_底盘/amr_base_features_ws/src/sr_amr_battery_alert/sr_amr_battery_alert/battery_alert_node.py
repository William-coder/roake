"""Subscribe to BatteryState and play a voice alert when battery is low."""

from __future__ import annotations

import os

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from sr_amr_interfaces.msg import BatteryState

from .speaker import play_wav, resolve_aplay_device


class BatteryAlertNode(Node):
  def __init__(self) -> None:
    super().__init__('battery_alert_node')

    default_wav = os.path.join(
      get_package_share_directory('sr_amr_battery_alert'),
      'sounds',
      'low_battery.wav',
    )

    self.declare_parameter('battery_topic', '/sr_amr_control/battery_state')
    self.declare_parameter('low_threshold_percent', 20)
    self.declare_parameter('check_interval_sec', 300.0)
    self.declare_parameter('wav_file', default_wav)
    self.declare_parameter('aplay_device', '')
    self.declare_parameter('auto_detect_hk_device', True)

    self._battery_topic = self.get_parameter('battery_topic').value
    self._low_threshold = int(self.get_parameter('low_threshold_percent').value)
    self._check_interval = float(self.get_parameter('check_interval_sec').value)
    wav_param = str(self.get_parameter('wav_file').value).strip()
    self._wav_file = wav_param if wav_param else default_wav
    self._aplay_device_param = str(self.get_parameter('aplay_device').value)
    self._auto_detect_hk = bool(self.get_parameter('auto_detect_hk_device').value)

    self._latest_battery: BatteryState | None = None
    self._is_playing = False

    self._subscription = self.create_subscription(
      BatteryState,
      self._battery_topic,
      self._battery_callback,
      10,
    )
    self._timer = self.create_timer(self._check_interval, self._check_battery)

    resolved_device = resolve_aplay_device(
      self._aplay_device_param, self._auto_detect_hk
    )
    self.get_logger().info(
      f'Battery alert started: topic={self._battery_topic}, '
      f'threshold={self._low_threshold}%, interval={self._check_interval}s, '
      f'wav={self._wav_file}, aplay_device={resolved_device}'
    )

  def _battery_callback(self, msg: BatteryState) -> None:
    self._latest_battery = msg

  def _check_battery(self) -> None:
    if self._latest_battery is None:
      self.get_logger().warn(
        f'No battery data received yet on {self._battery_topic}'
      )
      return

    battery = self._latest_battery
    is_not_charging = battery.state == BatteryState.STATE_NO_CHARING
    is_low = battery.remaining_percentage < self._low_threshold

    self.get_logger().debug(
      f'Battery check: {battery.remaining_percentage}%, '
      f'state={battery.state}, not_charging={is_not_charging}, low={is_low}'
    )

    if not (is_not_charging and is_low):
      return

    if self._is_playing:
      self.get_logger().warn('Skipping alert: previous playback still running')
      return

    device = resolve_aplay_device(self._aplay_device_param, self._auto_detect_hk)
    self.get_logger().info(
      f'Low battery alert: {battery.remaining_percentage}% (not charging), '
      f'playing {self._wav_file} on {device}'
    )

    self._is_playing = True
    try:
      ok, message = play_wav(self._wav_file, device)
    finally:
      self._is_playing = False

    if ok:
      self.get_logger().info(f'Playback finished: {message}')
    else:
      self.get_logger().error(
        f'Playback failed: {message}. '
        'Check: aplay -l | grep -E "HK|CF001", set aplay_device or AIUI_APLAY_DEVICE'
      )


def main(args=None) -> None:
  rclpy.init(args=args)
  node = BatteryAlertNode()
  try:
    rclpy.spin(node)
  except KeyboardInterrupt:
    pass
  finally:
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
  main()
