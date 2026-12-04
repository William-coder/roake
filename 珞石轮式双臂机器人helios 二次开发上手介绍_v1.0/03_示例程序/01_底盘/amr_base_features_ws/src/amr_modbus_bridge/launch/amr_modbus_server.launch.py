from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Launch the lightweight TCP bridge.

    ARM Modbus register settings are intentionally supplied by the deployment
    environment through ``scripts/start_modbus.sh``; no customer workflow or
    external-equipment parameters are accepted here.
    """

    arguments = [
        DeclareLaunchArgument("host", default_value="127.0.0.1"),
        DeclareLaunchArgument("port", default_value="9000"),
        DeclareLaunchArgument("auth_token", default_value=""),
        DeclareLaunchArgument("simple_protocol_enabled", default_value="true"),
        DeclareLaunchArgument("simple_host", default_value="127.0.0.1"),
        DeclareLaunchArgument("simple_port", default_value="9001"),
    ]
    parameters = {
        "host": LaunchConfiguration("host"),
        "port": LaunchConfiguration("port"),
        "auth_token": LaunchConfiguration("auth_token"),
        "simple_protocol_enabled": LaunchConfiguration("simple_protocol_enabled"),
        "simple_host": LaunchConfiguration("simple_host"),
        "simple_port": LaunchConfiguration("simple_port"),
    }
    return LaunchDescription(arguments + [
        Node(
            package="amr_modbus_bridge",
            executable="amr_modbus_server",
            name="amr_modbus_server",
            output="screen",
            parameters=[parameters],
        )
    ])
