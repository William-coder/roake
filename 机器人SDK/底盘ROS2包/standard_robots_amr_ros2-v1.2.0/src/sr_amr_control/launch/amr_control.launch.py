from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
  declared_args = [
    DeclareLaunchArgument(
      'connect_ip',
    ),
    DeclareLaunchArgument('connect_username', default_value=''),
    DeclareLaunchArgument('connect_passwd', default_value=''),
    DeclareLaunchArgument('frame_id', default_value='base_link'),
  ]

  connect_ip = LaunchConfiguration('connect_ip')
  connect_username = LaunchConfiguration('connect_username')
  connect_passwd = LaunchConfiguration('connect_passwd')
  frame_id = LaunchConfiguration('frame_id')

  control_node = Node(
    package='sr_amr_control',
    executable='control_node',
    namespace='sr_amr_control',
    output='screen',
    parameters=[
      {
        'connect_ip': connect_ip,
        'connect_username': connect_username,
        'connect_passwd': connect_passwd,
        'frame_id': frame_id,
      }
    ],
  )

  return LaunchDescription(declared_args + [control_node])
