#!/usr/bin/env python3
"""控制躯干的一个关节转动指定角度，停留后返回原位。"""

import math
import sys
import time

sys.path.append("../xCoreSDK-Python-0.7.1/Release/linux/arm")
import xCoreSDK_python as sdk

# 修改关节号（1～4）和转动角度
joint_number = 3  # 关节号（1～4）
move_angle = 3    # 转动角度，单位为度


def execute_command(robot, ec, command):
    """发送运动指令并等待动作完成。"""
    robot.executeCommand([command], ec)
    time.sleep(0.25)
    # 等待机器人完成动作
    while robot.operationState(ec) != sdk.OperationState.idle:
        time.sleep(0.1)


def main():
    # 连接躯干
    ec = {}
    robot = sdk.PCB4Robot("192.168.71.162")  # 躯干 IP

    # 设置自动模式、上电并进入非实时指令模式
    robot.setOperateMode(sdk.OperateMode.automatic, ec)
    robot.setPowerState(True, ec)
    robot.setMotionControlMode(sdk.MotionControlMode.NrtCommandMode, ec)

    # 读取当前关节角：前 4 个属于躯干，后 2 个属于头部外部轴
    current = list(robot.jointPos(ec))
    start_trunk = current[:4]
    head_external = current[4:6]
    target_trunk = start_trunk.copy()
    target_trunk[joint_number - 1] += math.radians(move_angle)

    # 设置初始点位和目标点位，并保持头部当前位置不变
    start = sdk.JointPosition(start_trunk)
    start.external = head_external
    target = sdk.JointPosition(target_trunk)
    target.external = head_external

    # 创建躯干转动指令和返回原位指令
    move_out = sdk.MoveAbsJCommand(target)
    move_out.jointSpeed = 0.10  # 最大关节速度的 10%
    move_back = sdk.MoveAbsJCommand(start)
    move_back.jointSpeed = 0.10

    print(f"躯干第 {joint_number} 关节转动 {move_angle} 度，并停留 2 秒")
    execute_command(robot, ec, move_out)
    time.sleep(2)
    print("躯干开始返回原位")
    execute_command(robot, ec, move_back)
    print("躯干已返回原位")

    # 躯干下电并断开连接
    robot.setMotionControlMode(sdk.MotionControlMode.Idle, ec)
    robot.setPowerState(False, ec)
    robot.disconnectFromRobot(ec)


if __name__ == "__main__":
    main()
