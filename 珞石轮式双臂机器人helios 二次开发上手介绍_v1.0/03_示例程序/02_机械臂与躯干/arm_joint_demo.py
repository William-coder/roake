#!/usr/bin/env python3
"""控制机械臂的一个关节转动指定角度，停留后返回原位。"""

import math
import sys
import time

sys.path.append("../xCoreSDK-Python-0.7.1/Release/linux/arm")
import xCoreSDK_python as sdk

# 修改关节号（1～7）和转动角度
joint_number = 4  # 关节号（1～7）
move_angle = 10   # 转动角度，单位为度


def execute_command(robot, ec, command):
    """发送运动指令并等待动作完成。"""
    robot.executeCommand([command], ec)
    time.sleep(0.25)
    # 等待机器人完成动作
    while robot.operationState(ec) != sdk.OperationState.idle:
        time.sleep(0.1)


def main():
    # 连接机械臂
    ec = {}
    robot = sdk.xMateErProRobot(
        "192.168.71.160",  # 右臂填写 192.168.71.160；左臂填写 192.168.71.161
        "192.168.71.51",   # Orin IP
    )

    # 设置自动模式、上电并进入非实时指令模式
    robot.setOperateMode(sdk.OperateMode.automatic, ec)
    robot.setPowerState(True, ec)
    robot.setMotionControlMode(sdk.MotionControlMode.NrtCommandMode, ec)

    # 保存当前关节角，并计算目标关节角
    start = list(robot.jointPos(ec))[:7]
    target = start.copy()
    target[joint_number - 1] += math.radians(move_angle)

    # 创建转动指令和返回原位指令
    move_out = sdk.MoveAbsJCommand(sdk.JointPosition(target))
    move_out.jointSpeed = 0.50  # 最大关节速度的 50%
    move_back = sdk.MoveAbsJCommand(sdk.JointPosition(start))
    move_back.jointSpeed = 0.50

    print(f"机械臂第 {joint_number} 关节转动 {move_angle} 度，并停留 2 秒")
    execute_command(robot, ec, move_out)
    time.sleep(2)
    print("机械臂开始返回原位")
    execute_command(robot, ec, move_back)
    print("机械臂已返回原位")

    # 机器人下电并断开连接
    robot.setMotionControlMode(sdk.MotionControlMode.Idle, ec)
    robot.setPowerState(False, ec)
    robot.disconnectFromRobot(ec)


if __name__ == "__main__":
    main()
