# -*- coding: utf-8 -*-
"""
@file: follow_joint_position.py
@brief: CR7 机型 — 点位跟随（FollowPosition_6）；AR 块已注释，切换机型时取消对应注释即可
@copyright: Copyright (C) 2024 ROKAE (Beijing) Technology Co., LTD. All Rights Reserved.
"""

import setup_path
import platform
import math
import threading
import sys
import time
from datetime import timedelta

# 根据操作系统导入相应的模块
if platform.system() == "Windows":
    from Release.windows import xCoreSDK_python
    from Release.windows.xCoreSDK_python import model, planner
    from Release.windows.xCoreSDK_python import utility
    from Release.windows.xCoreSDK_python.model import SegmentFrame, TorqueType
elif platform.system() == "Linux":
    from Release.linux import xCoreSDK_python
    from Release.linux.xCoreSDK_python import model, planner
    from Release.linux.xCoreSDK_python import utility
    from Release.linux.xCoreSDK_python.model import SegmentFrame, TorqueType
else:
    raise ImportError("Unsupported operating system")
from log import print_log, print_separator

M_PI = math.pi

# ---------- CR7 6 轴（当前默认机型）----------
RTMotionController = xCoreSDK_python.motioncontrolRT.PyRTmotioncontrol6
XMateModel = model.xmateModel_1_6
FollowPosition = planner.FollowPosition_6

q_drag_cr7 = [0, M_PI / 6, -M_PI / 2, 0, -M_PI / 3, 0]
points_xMateCR7 = [
    [0.0, 0.52359877559829882, -1.5707963267948966, 0.0, -1.0471975511965976, 0.0],
    [0.035487243764309395, 0.51814607597827012, -1.5806637828906964, 2.2607167760800269e-06, -1.0427832278773319, 0.035483868678714996],
    [0.035487413139973299, 0.49909067450196087, -1.5511913155197452, 9.3407434715976597e-07, -1.0913084154146433, 0.035484721003813273],
    [0.071110628309228666, 0.49472131619011839, -1.5588670555401505, 2.9525157013044446e-06, -1.088002334582413, 0.071110798879156752],
    [0.07111079887915675, 0.47725271541391456, -1.5271895838122274, 1.6430438164069251e-06, -1.1371457593165677, 0.071105740122233752],
    [0.035487819996022588, 0.48173318109035573, -1.5195061702471038, -7.7889329104740884e-08, -1.1403483431212154, 0.035485819230280602],
    [-3.914398970759767e-07, 0.49302452409585185, -1.5204379705599096, -1.4197211698704796e-06, -1.1281255631689342, 1.198405110455232e-07],
    [-0.011784714972041753, 0.50683103334891477, -1.5375423532367758, -1.2986068389168909e-06, -1.0972162124211495, -0.011783476036831626],
    [-7.7890503523341657e-07, 0.51711158261127554, -1.5612157759668301, 2.5489758866954378e-07, -1.0632642491857673, -9.773599037238323e-07],
]
points_xMateCR7_array = [
    [-1.0, -1.2246467991473527e-16, 3.8857805861880484e-16, 0.556769145362398, -1.2246467991473532e-16, 1.0, -1.2246467991473527e-16, -0.15000000000000005, -3.8857805861880484e-16, -1.2246467991473532e-16, -1.0, 0.41335244785437497, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999973737, -2.2360948079042907e-06, -5.021686623566647e-07, 0.5586271073753248, -2.2360957802151904e-06, 0.9999999999956254, 1.936231554086809e-06, -0.13026178992316625, 5.021643327571429e-07, 1.9362326769789513e-06, -0.9999999999979992, 0.4133071250450868, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999949849, -2.2612263482989e-06, 2.2173344919751e-06, 0.5589044764432676, -2.2612243350023805e-06, 0.9999999999970313, 9.07982604018757e-07, -0.13025199169344276, -2.2173365451227053e-06, 9.079775901234916e-07, -0.9999999999971294, 0.4331525264616479, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999972693, 1.5412869969520132e-06, 1.7565566120187959e-06, 0.5607619392865555, 1.5412918218467185e-06, 0.9999999999950397, 2.746793418863331e-06, -0.11043623764495855, -1.756552378413103e-06, 2.746796126222171e-06, -0.9999999999946845, 0.4331177220398218, 0.0, 0.0, 0.0, 1.0],
    [-0.999999999980435, -4.368379975668135e-06, 4.477500461444657e-06, 0.5610188730463997, -4.368371854977351e-06, 0.999999999988814, 1.8136742717162988e-06, -0.1104179848345723, -4.477508384212942e-06, 1.813654712293817e-06, -0.9999999999883316, 0.452981728740564, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999856397, -2.0332673278020223e-06, 4.958520167455138e-06, 0.5591596556776541, -2.0332668061301747e-06, 0.9999999999979273, 1.052122033538044e-07, -0.13024282093457995, -4.958520381369397e-06, 1.0520212135782949e-07, -0.9999999999877012, 0.4530162561559928, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999894347, -9.685739370751905e-08, 4.5957649851832976e-06, 0.5572144929327519, -9.686328951084552e-08, 0.9999999999991724, -1.2828772581404572e-06, -0.15000038104102736, -4.595764860923347e-06, -1.2828777032878175e-06, -0.9999999999886164, 0.446437780731501, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999951676, 6.466762926683569e-07, 3.0407521000433567e-06, 0.556423836885425, 6.466726693105917e-07, 0.999999999999081, -1.1916000307144647e-06, -0.1565681632439256, -3.0407528706200524e-06, -1.1915980643374295e-06, -0.9999999999946669, 0.4332147453625901, 0.0, 0.0, 0.0, 1.0],
    [-0.9999999999994507, -7.456929202462628e-08, 1.0458261075987368e-06, 0.5568629758301338, -7.45690590500887e-08, 0.9999999999999724, 2.227660744248311e-07, -0.15000040545202156, -1.0458261242102163e-06, 2.2276599643843988e-07, -0.9999999999994287, 0.41996528267601696, 0.0, 0.0, 0.0, 1.0],
]

# ---------- AR 7 轴（已注释，恢复 AR 测试时取消注释并注释掉上方 CR 块）----------
# from move_example import wait_robot
# Q_DRAG_AR = [
#     -0.3490658504, 1.2217304764, 1.3089969390, 1.7453292520, 0.4363323130, 0.0, 0.0,
# ]
# POINTS_AR = [
#     [-0.4363323130, 1.0471975512, 1.5882496193, 1.8849555922, 0.4537856055, 0.0, -0.0268780705],
#     [-0.3490658504, 1.0471975512, 1.4835298642, 1.5882496193, 0.3979350695, -0.0589921287, -0.1221730476],
# ]
# FollowPosition7 = planner.FollowPosition_7

running = True


def updater_thread(follow_pose: FollowPosition, points_list: list):
    global running
    time.sleep(2)

    follow_pose.setScale(2)
    it_idx = 0

    try:
        while running:
            while running:
                follow_pose.update(points_list[it_idx])
                it_idx += 1
                time.sleep(0.6)

                if it_idx == len(points_list):
                    it_idx -= 1
                    break

            while running:
                follow_pose.update(points_list[it_idx])
                it_idx -= 1
                time.sleep(0.6)

                if it_idx < 0:
                    it_idx = 0
                    break
    except IndexError:
        pass


def console_input_thread():
    global running
    print("Press 'q' and hit Enter to stop...")
    while True:
        if sys.stdin.read(1).lower() == "q":
            running = False
            break


def example_followPosition_CR(robot: xCoreSDK_python.xMateRobot, ec: dict):
    """CR7 点位跟随：FollowPosition_6，start/update 支持 6 关节角或 16 元素笛卡尔位姿"""
    global running
    rtCon: RTMotionController = robot.getRtMotionController()
    updater = None
    follow_pose = None
    try:
        rtCon.MoveJ(0.3, robot.jointPos(ec), q_drag_cr7)
        time.sleep(1)

        mdl: XMateModel = robot.model()
        follow_pose = FollowPosition(robot, mdl)
        print("start follow (CR7, FollowPosition_6)")

        # 目标点：TCP 位姿（16 元素行优先 4x4 齐次矩阵）
        bMe_desire = [
            -1.0, 0.0, 0.0, 0.464,
            0.0, 1.0, 0.0, 0.136,
            0.0, 0.0, -1.0, 0.364,
            0.0, 0.0, 0.0, 1.0,
        ]
        follow_pose.start(bMe_desire)

        # 目标点：关节角（6 轴）
        # jnt_desire = [0.6040245700346581, 0.42571977624355756, -1.922172672770141, -6.353182535575415e-08, -0.7936999130773172, 0.6040245308286039]
        # follow_pose.start(jnt_desire)

        # 更新：关节角序列
        # updater = threading.Thread(
        #     target=updater_thread, args=(follow_pose, points_xMateCR7)
        # )

        # 更新：笛卡尔位姿序列
        updater = threading.Thread(
            target=updater_thread, args=(follow_pose, points_xMateCR7_array)
        )

        updater.start()
        threading.Thread(target=console_input_thread, daemon=True).start()
        while running:
            time.sleep(0.1)
        follow_pose.stop()
        updater.join()
    except Exception as e:
        print(f"An error occurred: {e}")
        if follow_pose is not None:
            follow_pose.stop()
        running = False
        if updater is not None and updater.is_alive():
            updater.join()


# def example_followPosition_AR(robot: xCoreSDK_python.ArRobot, ec: dict):
#     """AR 关节跟随：FollowPosition_7"""
#     global running
#     updater = None
#     follow_pose = None
#     try:
#         mdl = robot.model()
#         follow_pose = FollowPosition7(robot, mdl)
#         print("开始跟随 (FollowPosition_7), 按 q 结束")
#         jnt_start = list(robot.jointPos(ec)[:7])
#         follow_pose.start(jnt_start)
#         updater = threading.Thread(target=updater_thread, args=(follow_pose, POINTS_AR))
#         updater.start()
#         threading.Thread(target=console_input_thread, daemon=True).start()
#         while running:
#             time.sleep(0.1)
#         follow_pose.stop()
#         if updater and updater.is_alive():
#             updater.join()
#     except Exception as e:
#         print(f"跟随异常: {e}")
#         if follow_pose is not None:
#             follow_pose.stop()
#         running = False
#         if updater and updater.is_alive():
#             updater.join()


if __name__ == "__main__":
    try:
        remote_ip = "10.0.2.163"
        local_ip = "10.0.2.111"

        robot: xCoreSDK_python.xMateRobot = xCoreSDK_python.xMateRobot(
            remote_ip, local_ip
        )
        ec = {}
        info = robot.robotInfo(ec)
        print(f"robot: {info.type}, dof={info.joint_num}")

        robot.setRtNetworkTolerance(20, ec)
        robot.setMotionControlMode(xCoreSDK_python.MotionControlMode.RtCommandMode, ec)
        robot.setOperateMode(xCoreSDK_python.OperateMode.automatic, ec)
        robot.setPowerState(True, ec)
        robot.startReceiveRobotState(
            timedelta(milliseconds=1),
            [xCoreSDK_python.RtSupportedFields.jointPos_m],
        )
        example_followPosition_CR(robot, ec)
        print("Program finished.")

        # ---------- AR 7 轴 main（恢复 AR 测试时取消注释并注释掉上方 CR 块）----------
        # remote_ip = "10.0.2.163"
        # local_ip = "10.0.2.111"
        # robot = xCoreSDK_python.ArRobot(remote_ip, local_ip)
        # ec = {}
        # info = robot.robotInfo(ec)
        # print(f"robot: {info.type}, dof={info.joint_num}")
        # robot.setMotionControlMode(xCoreSDK_python.MotionControlMode.NrtCommandMode, ec)
        # robot.setOperateMode(xCoreSDK_python.OperateMode.automatic, ec)
        # robot.setPowerState(True, ec)
        # cmd = xCoreSDK_python.MoveAbsJCommand(Q_DRAG_AR, 100, 10)
        # cmd_id = xCoreSDK_python.PyString()
        # robot.moveAppend([cmd], cmd_id, ec)
        # robot.moveStart(ec)
        # wait_robot(robot, ec)
        # robot.setRtNetworkTolerance(20, ec)
        # robot.setMotionControlMode(xCoreSDK_python.MotionControlMode.RtCommandMode, ec)
        # robot.startReceiveRobotState(
        #     timedelta(milliseconds=1),
        #     [xCoreSDK_python.RtSupportedFields.jointPos_m],
        # )
        # example_followPosition_AR(robot, ec)
        # robot.setMotionControlMode(xCoreSDK_python.MotionControlMode.Idle, ec)
        # robot.setOperateMode(xCoreSDK_python.OperateMode.manual, ec)
        # robot.setPowerState(False, ec)
        # print("Program finished.")
    except Exception as e:
        print(f"main error: {e}")
