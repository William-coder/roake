import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    description_share = get_package_share_directory("robot_description")
    bringup_share = get_package_share_directory("bringup")
    urdf_file = os.path.join(description_share, "urdf", "wheel_robot.urdf")
    controller_yaml = os.path.join(bringup_share, "config", "controller.yaml")

    with open(urdf_file, "r", encoding="utf-8") as stream:
        robot_description = stream.read()

    arguments = [
        DeclareLaunchArgument("joy_device_id", default_value="0"),
        DeclareLaunchArgument("joy_deadzone", default_value="0.15"),
        DeclareLaunchArgument("start_rviz", default_value="false"),
    ]

    nodes = [
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            output="screen",
            parameters=[{"robot_description": robot_description}],
        ),
        Node(
            package="controller_manager",
            executable="ros2_control_node",
            output="screen",
            parameters=[{"robot_description": robot_description}, controller_yaml],
        ),
        Node(
            package="controller_manager",
            executable="spawner",
            arguments=["joint_state_broadcaster", "--controller-manager-timeout", "60"],
            output="screen",
        ),
        Node(
            package="controller_manager",
            executable="spawner",
            arguments=["whole_body_controller", "--controller-manager-timeout", "60"],
            output="screen",
        ),
        Node(
            package="joy",
            executable="joy_node",
            name="joy_driver",
            output="screen",
            parameters=[
                {
                    "device_id": ParameterValue(
                        LaunchConfiguration("joy_device_id"), value_type=int
                    ),
                    "deadzone": ParameterValue(
                        LaunchConfiguration("joy_deadzone"), value_type=float
                    ),
                    "autorepeat_rate": 20.0,
                }
            ],
        ),
        Node(
            package="joy_node",
            executable="joy_node",
            name="whole_body_joy_control",
            output="screen",
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            output="screen",
            condition=IfCondition(LaunchConfiguration("start_rviz")),
        ),
    ]
    return LaunchDescription(arguments + nodes)
