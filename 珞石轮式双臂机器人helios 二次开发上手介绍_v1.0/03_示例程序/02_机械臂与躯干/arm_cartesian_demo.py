#!/usr/bin/env python3
"""通过 MoveJ 控制机械臂末端到达指定位置，停留后返回原位。"""

import sys
import time

sys.path.append("../xCoreSDK-Python-0.7.1/Release/linux/arm")
import xCoreSDK_python as sdk

# 修改机械臂末端在参考坐标系 X、Y、Z 方向的移动距离，单位为毫米
move_x = 0
move_y = 0
move_z = 20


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
        "192.168.71.161",  # 右臂填写 192.168.71.160；左臂填写 192.168.71.161
        "192.168.71.51",   # Orin IP
    )

    # 设置自动模式、上电并进入非实时指令模式
    robot.setOperateMode(sdk.OperateMode.automatic, ec)
    robot.setPowerState(True, ec)
    robot.setMotionControlMode(sdk.MotionControlMode.NrtCommandMode, ec)

    # 保存当前末端位姿，并计算目标位置
    start = robot.cartPosture(sdk.CoordinateType.endInRef, ec)
    # 保留当前臂角，避免七轴机械臂计算目标关节角时失败
    start.hasElbow = True
    target = sdk.CartesianPosition(list(start.trans), list(start.rpy))
    target.trans = [
        start.trans[0] + move_x / 1000.0,
        start.trans[1] + move_y / 1000.0,
        start.trans[2] + move_z / 1000.0,
    ]
    target.elbow = start.elbow
    target.hasElbow = True

    # MoveJ 按关节空间运动，末端实际轨迹不一定是直线
    move_out = sdk.MoveJCommand(target)
    move_out.jointSpeed = 0.15  # 最大关节速度的 15%
    move_back = sdk.MoveJCommand(start)
    move_back.jointSpeed = 0.15

    print(f"机械臂末端移动 X={move_x} mm，Y={move_y} mm，Z={move_z} mm，并停留 2 秒")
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
