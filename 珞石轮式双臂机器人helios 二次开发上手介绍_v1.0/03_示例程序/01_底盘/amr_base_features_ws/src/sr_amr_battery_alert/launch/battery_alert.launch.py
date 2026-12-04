from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
  declared_args = [
    DeclareLaunchArgument(
      'battery_topic',
      default_value='/sr_amr_control/battery_state',
    ),
    DeclareLaunchArgument('low_threshold_percent', default_value='20'),
    DeclareLaunchArgument('check_interval_sec', default_value='300.0'),
    DeclareLaunchArgument('wav_file', default_value=''),
    DeclareLaunchArgument('aplay_device', default_value=''),
    DeclareLaunchArgument('auto_detect_hk_device', default_value='true'),
  ]

  battery_topic = LaunchConfiguration('battery_topic')
  low_threshold_percent = ParameterValue(
    LaunchConfiguration('low_threshold_percent'), value_type=int
  )
  check_interval_sec = ParameterValue(
    LaunchConfiguration('check_interval_sec'), value_type=float
  )
  wav_file = LaunchConfiguration('wav_file')
  aplay_device = LaunchConfiguration('aplay_device')
  auto_detect_hk_device = ParameterValue(
    LaunchConfiguration('auto_detect_hk_device'), value_type=bool
  )

  battery_alert_node = Node(
    package='sr_amr_battery_alert',
    executable='battery_alert_node',
    output='screen',
    parameters=[
      {
        'battery_topic': battery_topic,
        'low_threshold_percent': low_threshold_percent,
        'check_interval_sec': check_interval_sec,
        'wav_file': wav_file,
        'aplay_device': aplay_device,
        'auto_detect_hk_device': auto_detect_hk_device,
      }
    ],
  )

  return LaunchDescription(declared_args + [battery_alert_node])
