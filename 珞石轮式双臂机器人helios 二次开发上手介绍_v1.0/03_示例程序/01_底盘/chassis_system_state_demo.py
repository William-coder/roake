#!/usr/bin/env python3
"""读取并打印一次底盘系统状态。"""

import rclpy
from rclpy.node import Node

from sr_amr_interfaces.msg import SystemState


def main():
    rclpy.init()
    node = Node("chassis_system_state_demo")
    messages = []

    # 接收 sr_amr_control 节点发布的系统状态。
    subscription = node.create_subscription(
        SystemState,
        "/sr_amr_control/system_state",
        messages.append,
        10,
    )

    print("正在等待底盘系统状态……")
    rclpy.spin_once(node, timeout_sec=5.0)
    print(messages[0] if messages else "未收到系统状态，请检查 SDK 节点。")

    node.destroy_subscription(subscription)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
