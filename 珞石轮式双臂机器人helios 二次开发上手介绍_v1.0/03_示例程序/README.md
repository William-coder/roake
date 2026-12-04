# 珞石轮式机器人基础示例程序

本目录提供与《珞石机器人 SDK 新手使用手册》第 3～8 章对应的基础示例。每个程序只演示一个核心功能，便于首次使用时确认 SDK、网络和设备是否正常。

| 目录 | 程序 | 演示功能 |
| --- | --- | --- |
| `01_底盘` | `chassis_system_state_demo.py` | 读取一次底盘系统状态 |
| `01_底盘` | `chassis_battery_state_demo.py` | 读取一次底盘电池状态 |
| `01_底盘` | `chassis_move_to_station_demo.py` | 控制底盘移动到指定站点 |
| `02_机械臂与躯干` | `arm_joint_demo.py` | 右臂第 4 关节转动 10°，停留后回到原位 |
| `02_机械臂与躯干` | `arm_cartesian_demo.py` | 使用 `MoveJ` 使左臂末端在参考坐标系 Z 方向移动 20 mm，停留后回到原位 |
| `02_机械臂与躯干` | `trunk_joint_demo.py` | 躯干第 3 关节转动 3°，停留后回到原位 |
| `02_机械臂与躯干` | `can_communication_demo.py` | 通过机械臂末端 CAN 接口发送数据，并使用 O6 灵巧手验证发包功能 |
| `03_头部相机` | `orbbec_frame_demo.py` | 使用奥比中光 Python SDK 拍摄并保存一张彩色 JPG 照片 |
| `04_鱼眼相机` | `fisheye_snapshot_demo.py` | 从程序中配置的 UVC 视频设备抓拍一张图片 |
| `06_麦克风与扬声器` | `mic_record_wav_demo.py` | 调用 ALSA 的 `arecord` 录制一段 WAV 音频 |
| `06_麦克风与扬声器` | `speaker_play_wav_demo.py` | 调用 ALSA 的 `aplay` 播放一段 WAV 音频 |

## 在 Orin 上的放置位置

| Windows 电脑中的目录 | Orin 上的目录 | 用途 |
| --- | --- | --- |
| `示例程序/01_底盘/` | `~/rokae_sdk/sros/demo/` | 底盘示例 |
| `示例程序/02_机械臂与躯干/` | `~/rokae_sdk/xcore/demo/` | 机械臂、躯干和 CAN Python 示例 |
| `示例程序/03_头部相机/` | `~/rokae_sdk/orbbec/demo/` | Orbbec 相机示例 |
| `示例程序/04_鱼眼相机/` | `~/rokae_sdk/fisheye/demo/` | 鱼眼相机示例 |
| `示例程序/06_麦克风与扬声器/` | `~/rokae_sdk/audio/demo/` | 麦克风录音和扬声器播放示例 |

各示例程序和它所使用的 SDK 放在同一类目录下，不需要把整个 `示例程序` 文件夹上传到同一个位置。具体上传命令见手册对应章节。

## 使用原则

1. 运行运动类程序前，清理机器人周围人员和障碍物，并确认急停按钮可用。
2. 机械臂和躯干运动程序启动后会立即上电并执行动作，没有 `RUN` 二次确认；运行前必须先检查目标 IP、关节号、移动量和速度。
3. 首次演示建议一次只运行一个程序。
4. 按 `Ctrl+C` 可停止程序；若出现异常运动，应立即按下实体急停按钮。

具体运行命令见手册对应章节，也可查看各子目录中的源码注释。本目录中的示例程序均使用 Python，不需要编译。
