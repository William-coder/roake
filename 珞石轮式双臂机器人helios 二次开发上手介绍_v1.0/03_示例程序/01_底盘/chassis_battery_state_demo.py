#!/usr/bin/env python3
"""读取并打印一次底盘电池状态。"""

import rclpy
from rclpy.node import Node

from sr_amr_interfaces.msg import BatteryState


def main():
    rclpy.init()
    node = Node("chassis_battery_state_demo")
    messages = []

    # 接收 sr_amr_control 节点发布的电池状态。
    subscription = node.create_subscription(
        BatteryState,
        "/sr_amr_control/battery_state",
        messages.append,
        10,
    )

    print("正在等待底盘电池状态……")
    rclpy.spin_once(node, timeout_sec=5.0)
    print(messages[0] if messages else "未收到电池状态，请检查 SDK 节点。")

    node.destroy_subscription(subscription)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
