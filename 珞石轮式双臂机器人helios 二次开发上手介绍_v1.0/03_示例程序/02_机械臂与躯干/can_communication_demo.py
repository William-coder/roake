#!/usr/bin/env python3
"""通过机械臂末端 CAN 接口发送数据，并用 O6 灵巧手开合验证发包功能。"""

import sys
import time

sys.path.append("../xCoreSDK-Python-0.7.1/Release/linux/arm")
import xCoreSDK_python as sdk

# 填写机械臂控制器 IP、Orin IP 和灵巧手 CAN ID
robot_ip = "192.168.71.161"  # 右臂填写 192.168.71.160；左臂填写 192.168.71.161
local_ip = "192.168.71.51"   # Orin IP
can_id = 0x28                # 左手为 0x28，右手为 0x27

# O6 灵巧手位置指令：0x01 后面的 6 个字节是 6 个关节的目标位置
open_data = [0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]
close_data = [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]

def send_can_frame(robot, ec, data, action):
    """构造一帧标准 CAN 数据并通过机械臂末端接口发送。"""
    frame = sdk.CANFrame()
    frame.frame_id = can_id
    frame.frame_format = 0       # 0 表示标准帧
    frame.frame_type = 2         # 2 表示经典 CAN
    frame.frame_valid_length = len(data)
    frame.data = data

    data_text = " ".join(f"{value:02X}" for value in data)
    print(f"发送 CAN 帧：ID=0x{can_id:X}，DATA={data_text}")

    ec.clear()
    robot.CANSendData("uint8", [frame], ec)
    if ec.get("ec", 0) != 0:
        raise RuntimeError(f"{action}指令发送失败：{ec.get('message', ec)}")

    print(f"{action}指令发送成功")


def main():
    ec = {}
    robot = None

    try:
        # CAN 接口属于机械臂控制器，连接后不需要给机械臂上电
        robot = sdk.xMateErProRobot(robot_ip, local_ip)
        print(f"已连接机械臂控制器：{robot_ip}")

        send_can_frame(robot, ec, close_data, "闭合")
        print("灵巧手保持闭合 2 秒")
        time.sleep(1)

        send_can_frame(robot, ec, open_data, "张开")
        print("灵巧手保持张开 2 秒")
        time.sleep(1)

        send_can_frame(robot, ec, open_data, "张开")
        print("CAN 发包及灵巧手开合测试完成")

    except Exception as error:
        print(f"CAN 通信测试失败：{error}")

    finally:
        if robot is not None:
            ec.clear()
            robot.disconnectFromRobot(ec)


if __name__ == "__main__":
    main()
