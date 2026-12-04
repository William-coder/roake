from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    arguments = [
        DeclareLaunchArgument("device_id", default_value="0"),
        DeclareLaunchArgument("deadzone", default_value="0.1"),
        DeclareLaunchArgument("linear_axis", default_value="3"),
        DeclareLaunchArgument("angular_axis", default_value="2"),
        DeclareLaunchArgument("deadman_button", default_value="6"),
        DeclareLaunchArgument("linear_scale", default_value="0.2"),
        DeclareLaunchArgument("angular_scale", default_value="0.2"),
        DeclareLaunchArgument("timeout_sec", default_value="1.0"),
        DeclareLaunchArgument("obstacle_avoidance", default_value="true"),
    ]
    joy_driver = Node(
        package="joy",
        executable="joy_node",
        name="joy_driver",
        output="screen",
        parameters=[
            {
                "device_id": ParameterValue(
                    LaunchConfiguration("device_id"), value_type=int
                ),
                "deadzone": ParameterValue(
                    LaunchConfiguration("deadzone"), value_type=float
                ),
                "autorepeat_rate": 20.0,
            }
        ],
    )
    controller = Node(
        package="sr_amr_joy_control",
        executable="joy_control_node",
        output="screen",
        parameters=[
            {
                "linear_axis": ParameterValue(
                    LaunchConfiguration("linear_axis"), value_type=int
                ),
                "angular_axis": ParameterValue(
                    LaunchConfiguration("angular_axis"), value_type=int
                ),
                "deadman_button": ParameterValue(
                    LaunchConfiguration("deadman_button"), value_type=int
                ),
                "linear_scale": ParameterValue(
                    LaunchConfiguration("linear_scale"), value_type=float
                ),
                "angular_scale": ParameterValue(
                    LaunchConfiguration("angular_scale"), value_type=float
                ),
                "deadzone": ParameterValue(
                    LaunchConfiguration("deadzone"), value_type=float
                ),
                "timeout_sec": ParameterValue(
                    LaunchConfiguration("timeout_sec"), value_type=float
                ),
                "obstacle_avoidance": ParameterValue(
                    LaunchConfiguration("obstacle_avoidance"), value_type=bool
                ),
            }
        ],
    )
    return LaunchDescription(arguments + [joy_driver, controller])
