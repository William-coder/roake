#!/usr/bin/env python3
"""控制底盘移动到指定站点。"""

import argparse

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node

from sr_amr_interfaces.action import MoveToStation


def main():
    parser = argparse.ArgumentParser(description="控制底盘移动到指定站点")
    parser.add_argument("station_id", type=int, help="目标站点 ID")
    args = parser.parse_args()

    rclpy.init()
    node = Node("chassis_move_to_station_demo")
    client = ActionClient(
        node,
        MoveToStation,
        "/sr_amr_control/move_to_station",
    )

    # 等待 sr_amr_control 节点提供移动接口。
    if not client.wait_for_server(timeout_sec=5.0):
        print("未找到移动接口，请检查 SDK 节点。")
        node.destroy_node()
        rclpy.shutdown()
        return

    # 发送目标站点 ID。
    goal = MoveToStation.Goal()
    goal.station_id = args.station_id
    print(f"正在移动到站点 {args.station_id}……")

    send_future = client.send_goal_async(goal)
    rclpy.spin_until_future_complete(node, send_future)
    goal_handle = send_future.result()
    if not goal_handle.accepted:
        print("移动请求被拒绝，请检查站点 ID 和定位状态。")
    else:
        result_future = goal_handle.get_result_async()
        rclpy.spin_until_future_complete(node, result_future)
        result = result_future.result().result
        print("移动完成。" if result.result else f"移动失败：{result.error_code}")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
