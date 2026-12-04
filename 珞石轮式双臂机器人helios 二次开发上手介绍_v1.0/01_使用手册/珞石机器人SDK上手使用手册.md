# 珞石机器人 SDK 新手使用手册

## 目录

- 阅读说明（请先阅读，避免歧义）
- 第 1 章 轮式机器人软件开发架构
  - 1.1 整机通信架构与 Orin 二次开发平台
  - 1.2 设备地址与主机信息
- 第 2 章 开发基础环境搭建（以轮式机器人 Orin 为开发环境举例）
  - 2.1 在 Windows 电脑上安装 VSCode 和插件
  - 2.2 使用 VSCode 连接 Orin 并建立远程开发环境
    - 2.2.1 连接机器人网络
    - 2.2.2 使用 VSCode 连接 Orin
- 第 3 章 底盘 SDK 部署和使用
  - 3.1 SDK 部署和构建
    - 3.1.1 创建底盘 SDK 工作目录
    - 3.1.2 上传底盘 SDK 和示例程序至 Orin
    - 3.1.3 安装底盘 Python SDK
    - 3.1.4 验证底盘 Python SDK
    - 3.1.5 准备 ROS2 工作空间
    - 3.1.6 构建底盘 ROS2 包
  - 3.2 启动 SDK 节点
  - 3.3 测试基础通信
    - 3.3.1 使用命令行测试
    - 3.3.2 使用程序 Demo
- 第 4 章 手臂 SDK 使用
  - 4.1 手臂 SDK
    - 4.1.1 xCore Python SDK
    - 4.1.2 SDK 文档
    - 4.1.3 创建 xCoreSDK 工作目录
    - 4.1.4 上传 xCore Python SDK 和示例程序至 Orin
    - 4.1.5 检查 Python SDK
  - 4.2 手臂关节运动 Demo
  - 4.3 手臂笛卡尔目标位置 Demo
  - 4.4 CAN Python 通信接口
    - 4.4.1 确认 CAN SDK 和 Demo
    - 4.4.2 CAN 帧和通信接口
    - 4.4.3 修改灵巧手测试参数
    - 4.4.4 运行 CAN 发包 Demo
- 第 5 章 躯干 SDK 使用
  - 5.1 躯干 SDK
  - 5.2 躯干关节运动 Demo
- 第 6 章 头部奥比中光（Orbbec）相机使用
  - 6.1 Python SDK
    - 6.1.1 Python SDK 和文档
    - 6.1.2 创建工作目录
    - 6.1.3 上传 Python SDK 和示例程序至 Orin
    - 6.1.4 安装 Python SDK
    - 6.1.5 配置相机设备权限
    - 6.1.6 验证设备与 Python SDK
  - 6.2 奥比中光 Python 单张照片拍摄 Demo
- 第 7 章 鱼眼相机环境准备
  - 7.1 相机环境与设备识别
    - 7.1.1 创建鱼眼相机工作目录
    - 7.1.2 上传鱼眼相机资料和示例程序至 Orin
    - 7.1.3 硬件拓扑
    - 7.1.4 枚举设备和格式
  - 7.2 鱼眼相机抓拍 Demo
- 第 8 章 麦克风和扬声器
  - 8.1 音频环境与设备识别
    - 8.1.1 创建音频工作目录
    - 8.1.2 上传示例程序至 Orin
    - 8.1.3 安装 ALSA 音频工具
    - 8.1.4 查询录音和播放设备
  - 8.2 麦克风录音 Demo
  - 8.3 扬声器播放 Demo
- 第 9 章 语音交互（科大讯飞 AIUI）
  - 9.1 方案说明
  - 9.2 注册 AIUI 应用
  - 9.3 与麦克风/扬声器的关系
  - 9.4 上传 Demo 至 Orin
  - 9.5 安装依赖并配置参数
  - 9.6 运行语音交互 Demo
- 附录 A 手臂与躯干 SDK 文档教程
- 附录 B 底盘 SDK 文档
- 附录 C 本资料包目录

以上目录作为完整手册结构使用。SDK 安装、接口调用和 Demo 均放在对应设备章节中。本版提供 12 个基础示例程序：底盘 3 个、机械臂 2 个、CAN 通信 1 个、躯干 1 个、头部相机 1 个、鱼眼相机 1 个、音频 2 个、语音交互 1 个。

本手册属于「珞石轮式双臂机器人SDK上手介绍_v1.0」资料包中的二次开发上手参考文档，与配套 SDK、示例程序和接口说明一并提供，**仅供络石helios轮式双臂机器人二次开发培训与上手参考。

### 阅读说明（请先阅读，避免歧义）

0. **资料属性**：本资料包为二次开发上手参考文档（v1.0 初版），用于培训与入门指导，所使用的仅有各模块sdk的部分，并非sdk所有接口样例。现场装机、量产或项目验收所使用的sdk软件版本，以实际交付时候的版本为准。
1. **二次开发平台**：NVIDIA Jetson Orin 为珞石推荐的二次开发系统平台（已经内置进轮式机器人）；客户也可使用自备工控机（或其它上位机）作为二次开发平台。本教程按 orin 环境编写（含 IP、上传路径、ARM64 库与操作步骤）；若使用自备工控机，请自行替换为本机网络地址与对应平台的 SDK 库文件，接口用法可参考本教程。
2. **底盘 SDK 版本**：本资料包中的底盘 SDK 为编写本手册时的参考版本。实际项目请以实际交付时的最新版本为准；若版本号或安装包文件名与正文不一致，以现场交付物为准，安装与使用步骤仍可按本章思路执行。
3. **手臂与躯干 SDK**：机械臂、躯干同时提供 python 与 c++ 两套 xCore SDK。本教程以 python sdk 做入门指导；需要 C++ 开发时，需要另行获取对应的sdk包。
4. **头部相机**：头部深度相机为奥比中光（Orbbec）**Gemini 335L**。厂商同时支持 python sdk与 ROS2 等接入方式，可按项目需要从奥比中光官网或开源仓库自行下载最新匹配版本。本教程以 Python SDK 做入门指导；
5. **语音交互**：整机语音交互模块推荐使用科大讯飞 AIUI 平台。需自行注册讯飞账号并创建 AIUI 应用；本教程提供 Python Demo 入门指导，平台使用能力与相关计费以讯飞官方为准。

## 第 1 章 轮式机器人软件开发架构

### 1.1 整机通信架构与 Orin 二次开发平台

图 1-1  整机通信架构（控制链与网络链路）

![1.5 代轮式双臂机器人通信架构](assets/20/communication-architecture-v20.png)

珞石**推荐**以 NVIDIA Jetson Orin 作为二次开发系统平台；客户也可选用自备工控机等上位机。Orin 是基于 ARM64 架构的嵌入式 AI 计算平台，在整机中常承担中央计算、设备通信、SDK 运行和用户程序开发等任务。本教程按 Orin 阐述：开发者可通过 Windows 电脑远程登录 Orin，在统一的 Ubuntu 与 ROS2 环境中调用底盘、机械臂、躯干和相机等设备接口。使用自备工控机时，网络规划与 SDK 平台选型（如 x86_64 / aarch64）需自行匹配，接口调用方式可参照本手册。

当前 Orin 二次开发平台（教程示例环境）已配置如下：

| 项目     | 配置                      |
| ------ | ----------------------- |
| 设备     | NVIDIA Jetson Orin      |
| 主机地址   | 192.168.71.51           |
| SSH 登录 | admin / admin            |
| 架构     | ARM64 / aarch64         |
| 操作系统   | Ubuntu 22.04 LTS        |
| 已具备环境  | Python 3.10、ROS2 Humble |
| 开发方式   | VSCode Remote-SSH       |

### 1.2 设备地址与主机信息

| 设备 / 主机     | IP 地址或标识        | 登录 / 接口       | 通信方式与用途                               |
| ----------- | --------------- | ------------- | ------------------------------------- |
| Windows 电脑   | 192.168.71.x    | 电脑登录账号        | 经交换机或无线网络接入；使用 VSCode 连接 Orin       |
| Jetson Orin | 192.168.71.51   | admin / admin | 中央算力主机；SSH / SCP / ROS2               |
| 底盘控制器       | 192.168.71.50   | SROS 接口       | sr_amr_control → sros_sdk_py → TCP/IP |
| 右臂控制器       | 192.168.71.160  | xCore SDK     | TCP/IP；右侧 7 轴机械臂                      |
| 左臂控制器       | 192.168.71.161  | xCore SDK     | TCP/IP；左侧 7 轴机械臂                      |
| 躯干控制器       | 192.168.71.162  | xCore SDK     | TCP/IP；躯干 4 轴控制器                    |
| 相机设备        | 无固定 IP          | USB 3.x / UVC | 鱼眼相机 ×4；Orbbec Gemini 335L            |



## 第 2 章 开发基础环境搭建（以轮式机器人 Orin 为开发环境举例）

> 本章及后续上传、安装步骤均以 **Orin** 为例。若使用自备工控机作为二次开发平台，请将文中的 Orin IP、SSH 账号与 ARM64 库路径，替换为实际主机地址与对应平台 SDK。

### 2.1 在 Windows 电脑上安装 VSCode 和插件

1. 在 Windows 电脑上安装 Visual Studio Code。
2. 打开 VSCode 扩展市场，搜索并安装 Microsoft 发布的 `Remote - SSH` 插件。

![VSCode Remote-SSH 扩展安装界面](assets/20/vscode-remote-ssh-extension-5478780.png)

### 2.2 使用 VSCode 连接 Orin 并建立远程开发环境

#### 2.2.1 连接机器人网络

将 Windows 电脑连接到机器人交换机、路由器或指定无线网络。

确认 Windows 电脑能够访问 `192.168.71.51`，在 PowerShell 中执行：

```powershell
ping 192.168.71.51
```

#### 2.2.2 使用 VSCode 连接 Orin

1. 打开远程资源管理器，选择“新建远程”。
2. 输入 `ssh admin@192.168.71.51` 并回车。
3. 选择要更新的 SSH 配置文件。
4. 选择“在当前窗口中连接”，按提示输入密码 `admin`。

![VSCode Remote-SSH 新建远程连接界面](assets/20/vscode-remote-ssh-connection-5478780.png)



## 第 3 章 底盘 SDK 部署和使用

> **版本说明**：本章正文中的安装包文件名与版本号，对应编写本手册时**本资料包**内的底盘 SDK（培训参考用）。实际项目请以**最终交付/现场版本为准**；若文件名不同，请替换为现场包中的 whl / ROS2 源码后再按相同步骤安装与验证。

### 3.1 SDK 部署和构建

#### 3.1.1 创建底盘 SDK 工作目录

在 Orin 的 VSCode 远程终端执行：

```bash
mkdir -p ~/rokae_sdk/sros/demo ~/rokae_sdk/ros2_ws/src
```

#### 3.1.2 上传底盘 SDK 和示例程序至 Orin

文件位置见附录 C。在解压后的本资料包根目录打开 PowerShell，然后执行：

```powershell
scp "02_SDK/01_底盘SDK/sros_sdk_py-1.4.1-py3-none-any.whl" admin@192.168.71.51:rokae_sdk/sros/

scp -r "02_SDK/01_底盘SDK/standard_robots_amr_ros2-v1.3.0/src/." admin@192.168.71.51:rokae_sdk/ros2_ws/src/

scp -r "03_示例程序/01_底盘/." admin@192.168.71.51:rokae_sdk/sros/demo/
```

上传完成后，底盘 Python SDK 和底盘示例程序都位于 `~/rokae_sdk/sros/` 下，后续查找和使用更直观。

#### 3.1.3 安装底盘 Python SDK

使用 Orin 系统 Python 安装底盘 SDK：

```bash
/usr/bin/python3 -m pip install --user ~/rokae_sdk/sros/sros_sdk_py-1.4.1-py3-none-any.whl
/usr/bin/python3 -m pip show sros-sdk-py protobuf
```

安装完成后，`python3 -m pip show` 能正常显示 `sros-sdk-py` 和 `protobuf` 的版本及安装路径即可。


#### 3.1.4 验证底盘 Python SDK

```bash
/usr/bin/python3 -c "from sros_sdk_py import SrpClient; print('底盘 Python SDK 安装成功')"
```

![image-20260731115146944](assets/20/image-20260731115146944.png)

#### 3.1.5 准备 ROS2 工作空间

打开新的 VSCode 远程终端并加载 ROS2 环境：

```bash
source /opt/ros/humble/setup.zsh
echo "$ROS_DISTRO"
```

![image-20260731115638615](assets/20/image-20260731115638615.png)

#### 3.1.6 构建底盘 ROS2 包

```bash
cd ~/rokae_sdk/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-up-to sr_amr_control
source install/setup.zsh
```

检查构建结果：

![image-20260731121815120](assets/20/image-20260731121815120.png)

### 3.2 启动 SDK 节点

确认 Orin 能够访问底盘控制器 `192.168.71.50` 后执行：

```bash
cd ~/rokae_sdk/ros2_ws
source /opt/ros/humble/setup.zsh
source install/setup.zsh
ros2 launch sr_amr_control amr_control.launch.py connect_ip:=192.168.71.50
```

![image-20260731122543351](assets/20/image-20260731122543351.png)

节点启动后保持当前终端运行。若连接失败，先执行 `ping 192.168.71.50` 检查网络，不要发送运动命令。

### 3.3 测试基础通信

#### 3.3.1 使用命令行测试

打开另一个 VSCode 远程终端并加载 ROS2 工作空间：

```bash
cd ~/rokae_sdk/ros2_ws
source /opt/ros/humble/setup.zsh
source install/setup.zsh
```

获取一次系统状态：

```bash
ros2 topic echo --once /sr_amr_control/system_state
```

获取一次电池状态：

```bash
ros2 topic echo --once /sr_amr_control/battery_state
```

移动到指定站点（示例目标为站点 `1`）：

```bash
ros2 action send_goal --feedback \
  /sr_amr_control/move_to_station \
  sr_amr_interfaces/action/MoveToStation \
  "{station_id: 1}"
```

执行移动命令前，必须确认底盘已经定位、站点 ID 有效、运动路径无人且急停按钮可用。

#### 3.3.2 使用程序 Demo

三个 Demo 分别用于读取系统状态、读取电池状态和移动到指定站点。运行前先加载 ROS2 工作空间：

```bash
cd ~/rokae_sdk/ros2_ws
source /opt/ros/humble/setup.zsh
source install/setup.zsh

cd ~/rokae_sdk/sros/demo
```

获取一次系统状态：

```bash
/usr/bin/python3 chassis_system_state_demo.py
```

获取一次电池状态：

```bash
/usr/bin/python3 chassis_battery_state_demo.py
```

移动到指定站点（示例目标为站点 `1`）：

```bash
/usr/bin/python3 chassis_move_to_station_demo.py 1
```

读取程序会输出一条对应状态。移动程序会等待动作结束并输出成功或错误码；



## 第 4 章 手臂 SDK 使用

### 4.1 手臂 SDK

机械臂与躯干均提供 Python*与 c++ 两套 xCore SDK。本教程按 Python 版本做入门指导。机械臂、躯干和机械臂末端 CAN 通信统一使用本资料包中的 `xCoreSDK-Python-0.7.1`  sdk包。文件位置见附录 C。

#### 4.1.1 xCore Python SDK

xCoreSDK Python 用于左右机械臂和躯干的连接、状态读取、非实时运动、I/O 和末端 CAN 通信等功能。本资料包内的 SDK 已按本机器人和 Orin 环境准备完成，请直接使用本资料包中的文件。

如需自行更换 SDK 或升级机器人控制器，请先联系珞石技术支持确认兼容性。

#### 4.1.2 SDK 文档

珞石技术文档总入口：[https://docs.rokae.com/](https://docs.rokae.com/)

| 内容 | 链接 |
| --- | --- |
| Python SDK 简介 | [打开官网文档](https://docs.rokae.com/docs/SDK/python/py_Intro) |
| Python SDK 接口说明 | [打开官网文档](https://docs.rokae.com/docs/SDK/python/py_API) |

#### 4.1.3 创建 xCoreSDK 工作目录

在 Orin 的 VSCode 远程终端执行：

```bash
mkdir -p ~/rokae_sdk/xcore/demo
```

#### 4.1.4 上传 xCore Python SDK 和示例程序至 Orin

文件位置见附录 C。在解压后的本资料包根目录打开 PowerShell，然后执行：

```powershell
scp -r "02_SDK/02_机械臂与躯干SDK/xCoreSDK-Python-0.7.1" admin@192.168.71.51:rokae_sdk/xcore/

scp -r "03_示例程序/02_机械臂与躯干/." admin@192.168.71.51:rokae_sdk/xcore/demo/
```

机械臂、躯干和 CAN 通信共用这套 Python SDK，对应示例程序统一放在 `~/rokae_sdk/xcore/demo/` 中。

#### 4.1.5 检查 Python SDK

```bash
/usr/bin/python3 --version
uname -m

test -f ~/rokae_sdk/xcore/xCoreSDK-Python-0.7.1/Release/linux/arm/xCoreSDK_python.cpython-310-aarch64-linux-gnu.so \
  && echo "xCoreSDK Python 3.10 ARM64 库文件存在"

cd ~/rokae_sdk/xcore/demo
/usr/bin/python3 -c "import sys; sys.path.append('../xCoreSDK-Python-0.7.1/Release/linux/arm'); import xCoreSDK_python as sdk; print('xCoreSDK Python 导入成功，版本：', sdk.BaseRobot.sdkVersion())"
```

预期 Python 版本为 3.10，系统架构为 `aarch64`，最后一条命令能显示 SDK 版本。检查通过后即可直接运行下方 Python Demo。

### 4.2 手臂关节运动 Demo

本示例使用固定配置连接右臂 `192.168.71.160`，读取当前 7 个关节角，使第 4 关节正向转动 10°，停留 2 秒后回到原位。

执行前先确认机器人周围无人、无障碍物，急停按钮可用。脚本运行后会立即上电并执行动作，没有二次确认提示。

```bash
cd ~/rokae_sdk/xcore/demo
/usr/bin/python3 arm_joint_demo.py
```

![image-20260803114836841](assets/image-20260803114836841.png)

​    随后脚本将机械臂切换为空闲模式、下电并断开连接。如要测试左臂，先在脚本中将机械臂 IP 改为 `192.168.71.161`。

### 4.3 手臂笛卡尔目标位置 Demo

本示例使用固定配置连接左臂 `192.168.71.161`，读取当前末端位姿，在保持末端姿态不变的情况下，将参考坐标系中的目标 Z 坐标增加 20 mm。机械臂使用 `MoveJ` 按关节空间运动到目标位置，停留 2 秒后再返回原位；默认的 X、Y 方向位移均为 0 mm。

`MoveJ` 不保证末端轨迹为直线。执行前应为机械臂预留足够运动空间，并确认机器人周围安全。脚本运行后会立即上电并执行动作，没有二次确认提示。

```bash
cd ~/rokae_sdk/xcore/demo
/usr/bin/python3 arm_cartesian_demo.py
```

![image-20260803115218421](assets/image-20260803115218421.png)

正常结果是左臂以最大关节速度 15% 的设置速度到达目标位置，停留 2 秒，再返回启动位置。参考坐标系的实际方向由机器人当前坐标系配置决定；如需更改目标方向、距离或手臂，先修改脚本顶部的 `move_x`、`move_y`、`move_z` 和机械臂 IP。

### 4.4 CAN Python 通信接口

`xCoreSDK-Python-0.7.1` 提供机械臂末端 CAN 通信所需的 `CANFrame`、`CANSendData()` 和 `CANReceiveData()` 等 Python 接口。本节重点演示如何构造并发送一帧 CAN 数据，并使用 O6 灵巧手的张开和闭合动作验证 CAN 发包功能。

注：CAN 接口属于机械臂控制器。此 Demo 只连接控制器并发送末端 CAN 数据，不给机械臂上电、不切换运动模式，也不会移动机械臂。

#### 4.4.1 确认 CAN SDK 和 Demo

CAN 通信与机械臂、躯干使用同一套 SDK。完成 4.1.4 节的上传后，不需要再次上传其他 SDK 或 Demo。对应文件位于：

```text
~/rokae_sdk/xcore/xCoreSDK-Python-0.7.1/
~/rokae_sdk/xcore/demo/can_communication_demo.py
```

程序通过下面的相对路径加载支持 CAN 的 ARM64 Python SDK：

```python
sys.path.append("../xCoreSDK-Python-0.7.1/Release/linux/arm")
```

#### 4.4.2 CAN 帧和通信接口

发送 CAN 数据前，先创建 `CANFrame` 并填写帧参数：

```python
frame = sdk.CANFrame()
frame.frame_id = can_id
frame.frame_format = 0
frame.frame_type = 2
frame.frame_valid_length = len(data)
frame.data = data

robot.CANSendData("uint8", [frame], ec)
```

| 参数 | 说明 |
| --- | --- |
| `frame_id` | CAN 帧 ID，机器人左手使用 `0x28`，右手使用 `0x27` |
| `frame_format` | CAN 帧格式，`0` 表示标准帧 |
| `frame_type` | CAN 类型，`2` 表示经典 CAN |
| `frame_valid_length` | 本帧有效数据长度 |
| `data` | 需要发送的 CAN 字节数据 |
| `"uint8"` | 按无符号 8 位整数发送各个数据字节 |

Python SDK 提供的主要 CAN 接口如下：

| 接口 | 功能 |
| --- | --- |
| `CANSendData(data_type, send_frames, ec)` | 发送一帧或多帧 CAN 数据 |
| `CANReceiveData(timeout_ms, data_type, recv_frame, ec)` | 在指定超时时间内接收一帧 CAN 数据 |

本 Demo 以发送功能为主。程序会打印每次发送的 CAN ID 和 DATA，并检查 `CANSendData()` 返回的错误码；灵巧手产生对应动作，即可直观确认 CAN 帧已经发送到末端设备。

#### 4.4.3 修改灵巧手测试参数

程序默认连接左臂控制器，并向左手发送 CAN 数据：

```python
robot_ip = "192.168.71.161"
local_ip = "192.168.71.51"
can_id = 0x28
```

测试右手时修改为：

```python
robot_ip = "192.168.71.160"
local_ip = "192.168.71.51"
can_id = 0x27
```

O6 灵巧手位置指令的第一个字节为 `0x01`，后续 6 个字节表示 6 个关节的目标位置。本 Demo 使用的张开和闭合数据如下：

```python
open_data = [0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]
close_data = [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
```

不同型号的末端设备可能使用不同的 CAN ID、指令字节和数据格式。控制其他设备时，应根据 `04_接口与协议/02_末端工具协议/` 中对应设备的协议修改 CAN 帧，不能直接套用 O6 灵巧手数据。

#### 4.4.4 运行 CAN 发包 Demo

运行前确保灵巧手内部没有人员手指或易损物品，然后执行：

```bash
cd ~/rokae_sdk/xcore/demo
/usr/bin/python3 can_communication_demo.py
```

程序会依次发送闭合、张开和再次张开的 CAN 帧。终端会显示 CAN ID、DATA 和发送结果；灵巧手完成对应动作并显示“CAN 发包及灵巧手开合测试完成”，表示 CAN 发送功能测试通过。




## 第 5 章 躯干 SDK 使用

### 5.1 躯干 SDK

躯干与机械臂共用同一套 xCore SDK（同样具备 Python / C++ 版本），只不过躯干和手臂的实例化对象不一样。本教程继续以 Python 入门，与机械臂使用同一套 xCoreSDK Python v0.7.1。完成第 4 章的 SDK 上传和检查后，不需要为躯干重复安装。躯干控制器地址为 `192.168.71.162`。

### 5.2 躯干关节运动 Demo

本示例使用固定地址 `192.168.71.162` 连接躯干，读取躯干和头部的当前关节角，使躯干第 3 关节正向转动 3°，停留 2 秒后回到原位；头部外部轴保持当前位置不动。

执行前先确认躯干、双臂和头部周围无人、无障碍物，急停按钮可用。

```bash
cd ~/rokae_sdk/xcore/demo
/usr/bin/python3 trunk_joint_demo.py
```

![image-20260803115402243](assets/image-20260803115402243.png)

  正常结果是躯干第 3 关节以最大关节速度 10% 的设置速度转动 3°，停留 2 秒，再回到启动位置；随后脚本将躯干切换为空闲模式、下电并断开连接。



## 第 6 章 头部奥比中光（Orbbec）相机使用

头部深度相机为奥比中光（Orbbec）Gemini 335L。厂商提供多种开发方式（含 Python SDK、ROS2等），可按项目需要从奥比中光官网或开源仓库自行下载**最新版本**。本教程以 Python SDK 做入门指导；交付包内安装包用于 Orin 快速验证，不强制锁定该版本。

### 6.1 Python SDK

#### 6.1.1 Python SDK 和文档

本手册示例使用官方 `pyorbbecsdk2`（编写时对应 v2.1.1）。安装文件适用于 Orin 的 Linux ARM64 和 Python 3.10，可以直接安装，不需要编译。文件位置见附录 C。若需更新版本或改用 ROS2，请以奥比中光官方发布为准。

| 资料 | 链接 |
| --- | --- |
| Python SDK 官方仓库 | [打开 pyorbbecsdk](https://github.com/orbbec/pyorbbecsdk) |
| v2.1.1 发布页面 | [打开 v2.1.1 下载页面](https://github.com/orbbec/pyorbbecsdk/releases/tag/v2.1.1) |
| Python SDK 使用文档 | [打开 Python SDK 文档](https://orbbec.github.io/pyorbbecsdk/) |
| Gemini 335L 产品支持 | [打开奥比中光 SDK 设备支持列表](https://github.com/orbbec/OrbbecSDK) |
| ROS2 相关资源 | 请至奥比中光官网 / GitHub 按机型与系统自行获取最新包 |

安装文件名中的 `cp310` 表示 Python 3.10，`linux_aarch64` 表示 Linux ARM64。安装包名称是 `pyorbbecsdk2`，程序中的导入名称是 `pyorbbecsdk`。

#### 6.1.2 创建工作目录

在 Orin 的 VSCode 远程终端执行：

```bash
mkdir -p ~/rokae_sdk/orbbec/demo
```

#### 6.1.3 上传 Python SDK 和示例程序至 Orin

文件位置见附录 C。在解压后的本资料包根目录打开 PowerShell，然后执行：

```powershell
scp "02_SDK/03_头部相机SDK/pyorbbecsdk2-2.1.1-cp310-cp310-linux_aarch64.whl" admin@192.168.71.51:rokae_sdk/orbbec/

scp "03_示例程序/03_头部相机/orbbec_frame_demo.py" admin@192.168.71.51:rokae_sdk/orbbec/demo/
```

上传完成后，Python SDK 安装文件位于 `~/rokae_sdk/orbbec/`，示例程序位于 `~/rokae_sdk/orbbec/demo/`。

#### 6.1.4 安装 Python SDK

在 Orin 上执行：

```bash
cd ~/rokae_sdk/orbbec
/usr/bin/python3 --version
uname -m
/usr/bin/python3 -m pip install --user --no-deps \
  ./pyorbbecsdk2-2.1.1-cp310-cp310-linux_aarch64.whl
```

#### 6.1.5 配置相机设备权限

首次安装后执行一次官方环境配置程序：

```bash
env -u LD_LIBRARY_PATH /usr/bin/python3 \
  ~/.local/lib/python3.10/site-packages/pyorbbecsdk/shared/setup_env.py

sudo udevadm control --reload-rules
sudo udevadm trigger
```

设备权限配置只需在首次安装后执行一次。执行后拔插 Gemini 335L。正确配置时，普通用户可以打开相机，不需要 sudo 运行采集程序。以后新开终端不需要重复配置设备权限。

#### 6.1.6 验证设备与 Python SDK

```bash
lsusb | grep -i -E "Orbbec|2bc5"

env -u LD_LIBRARY_PATH /usr/bin/python3 -c \
  "from pyorbbecsdk import Pipeline; print('奥比中光 Python SDK 可正常导入')"

/usr/bin/python3 -m pip show pyorbbecsdk2
```

第一条命令应显示奥比中光设备，第二条命令应显示导入成功，第三条命令应显示版本 `2.1.1`。

### 6.2 奥比中光 Python 单张照片拍摄 Demo

本示例使用奥比中光 Python SDK 启动 Gemini 335L 的 MJPEG 彩色流，等待画面稳定后拍摄一张彩色照片。程序不显示图形窗口、不需要编译，也不依赖 OpenCV；照片以 `orbbec_color_日期_时间.jpg` 的名称保存在当前目录。

```bash
cd ~/rokae_sdk/orbbec/demo
env -u LD_LIBRARY_PATH /usr/bin/python3 orbbec_frame_demo.py
```

![image-20260803114124431](assets/image-20260803114124431.png)



## 第 7 章 鱼眼相机环境准备

### 7.1 相机环境与设备识别

#### 7.1.1 创建鱼眼相机工作目录

在 Orin 的 VSCode 远程终端执行：

```bash
mkdir -p ~/rokae_sdk/fisheye/demo
```

#### 7.1.2 上传鱼眼相机资料和示例程序至 Orin

文件位置见附录 C。在解压后的本资料包根目录打开 PowerShell，然后执行：

```powershell
scp -r "02_SDK/04_鱼眼相机资料/." admin@192.168.71.51:rokae_sdk/fisheye/

scp "03_示例程序/04_鱼眼相机/fisheye_snapshot_demo.py" admin@192.168.71.51:rokae_sdk/fisheye/demo/
```

上传完成后，鱼眼相机资料位于 `~/rokae_sdk/fisheye/`，抓拍示例程序位于其中的 `demo/` 目录。

#### 7.1.3 硬件拓扑

| 位置 | 镜头数 | USB 连接 | 视频表现 |
| --- | --- | --- | --- |
| 前方 | 2 | 共用 1 路 USB | 一路左右拼接 Side-by-Side 画面 |
| 后方 | 2 | 各自独立 USB | 两路独立单目画面 |

因此 4 个镜头通常表现为 3 个 USB 视频设备。每个设备还可能暴露多个 /dev/videoX 节点，编号会随启动顺序变化。

#### 7.1.4 枚举设备和格式

如果 Orin 中没有 `v4l2-ctl`，先安装工具：

```bash
sudo apt install v4l-utils
```

使用下面的命令查询视频设备：

```bash
v4l2-ctl --list-devices
```

找到鱼眼相机对应的设备

![image-20260804101831166](assets/image-20260804101831166.png)

分别查看这些设备支持的图像格式：

```bash
v4l2-ctl --device=/dev/video0 --list-formats-ext
v4l2-ctl --device=/dev/video2 --list-formats-ext
v4l2-ctl --device=/dev/video4 --list-formats-ext
```

选择支持 `MJPG`、`1920x1080` 的设备。假如是 `/dev/video0`，在 `fisheye_snapshot_demo.py` 中填写：

```python
device_number = 0
```

相机重新拔插或设备重启后，设备号可能变化，需要重新查询并修改 `device_number`。

### 7.2 鱼眼相机抓拍 Demo

安装 OpenCV 、NumPy Python 包：

```bash
sudo apt update
sudo apt install -y python3-opencv python3-numpy
```

检查安装：

```bash
/usr/bin/python3 -s -c "import cv2, numpy; print(cv2.__version__, numpy.__version__)"
```

![image-20260804104616979](assets/image-20260804104616979.png)

先按照 7.1.4 节查询设备，并在程序顶部填写正确的 `device_number`。然后直接运行：

```bash
cd ~/rokae_sdk/fisheye/demo
/usr/bin/python3 -s fisheye_snapshot_demo.py
```

程序会以 `MJPG`、`1920x1080` 打开相机，读取若干帧后在当前目录保存一张带时间的 JPG 图片，并显示实际分辨率。



## 第 8 章 麦克风和扬声器

### 8.1 音频环境与设备识别

本章使用 Linux ALSA 音频工具测试麦克风和扬声器。Python Demo 通过 `subprocess` 调用 `arecord` 录音、调用 `aplay` 播放，不需要安装额外的 Python 音频包。

#### 8.1.1 创建音频工作目录

在 Orin 的 VSCode 远程终端执行：

```bash
mkdir -p ~/rokae_sdk/audio/demo
```

#### 8.1.2 上传示例程序至 Orin

文件位置见附录 C。在解压后的本资料包根目录打开 PowerShell，然后执行：

```powershell
scp -r "03_示例程序/06_麦克风与扬声器/." admin@192.168.71.51:rokae_sdk/audio/demo/
```

上传完成后，麦克风和扬声器示例程序位于 `~/rokae_sdk/audio/demo/`。

#### 8.1.3 安装 ALSA 音频工具

在 Orin 上执行：

```bash
sudo apt update
sudo apt install -y alsa-utils
```

安装完成后，系统会提供录音工具 `arecord`、播放工具 `aplay` 和音量设置工具 `alsamixer`。

#### 8.1.4 查询录音和播放设备

分别查询麦克风和扬声器设备：

```bash
arecord -l
aplay -l
```

假如查询结果中显示：

![image-20260804155825889](assets/image-20260804155825889.png)

对应的 ALSA 设备名称为：

```text
plughw:CARD=E3,DEV=0
```

使用声卡名称 `E3`，可以避免 Orin 重启或 USB 设备重新连接后卡号发生变化。麦克风和扬声器可能属于不同的声卡，录音设备以 `arecord -l` 的结果为准，播放设备以 `aplay -l` 的结果为准。

### 8.2 麦克风录音 Demo

打开 `mic_record_wav_demo.py`，根据查询结果填写录音设备，并按需修改录音参数：

```python
audio_device = "plughw:CARD=E3,DEV=0"

output_name = "test.wav"
record_time = 5
sample_rate = 16000
channel_number = 2
```

参数说明：

| 参数 | 说明 |
| --- | --- |
| `audio_device` | ALSA 录音设备 |
| `output_name` | 保存的 WAV 文件名 |
| `record_time` | 录音时长，单位为秒 |
| `sample_rate` | 采样率，单位为 Hz |
| `channel_number` | 声道数，`1` 为单声道，`2` 为双声道 |

运行录音 Demo：

```bash
cd ~/rokae_sdk/audio/demo
/usr/bin/python3 mic_record_wav_demo.py
```

程序默认录制 5 秒，并在当前目录保存 `test.wav`。出现“录音完成”表示麦克风录音测试通过。

### 8.3 扬声器播放 Demo

打开 `speaker_play_wav_demo.py`，根据查询结果填写播放设备。`audio_name` 应填写需要播放的 WAV 文件：

```python
audio_device = "plughw:CARD=E3,DEV=0"
audio_name = "test.wav"
```

播放上一节录制的音频：

```bash
cd ~/rokae_sdk/audio/demo
/usr/bin/python3 speaker_play_wav_demo.py
```

能够从扬声器听到录制内容，并显示“播放完成”，表示扬声器播放测试通过。

如果程序显示播放完成但扬声器没有声音，可以打开对应声卡的音量设置：

```bash
alsamixer -c E3
```

检查播放音量是否为零或处于静音状态。`MM` 表示静音，可以按 `M` 键取消静音，使用方向键调整音量。



## 第 9 章 语音交互（科大讯飞 AIUI）

### 9.1 方案说明

轮式机器人的语音交互能力（语义理解、语音交互大模型、语音合成等）推荐采用科大讯飞 AIUI 云端方案。

| 项目 | 说明 |
| --- | --- |
| 推荐平台 | 科大讯飞 AIUI |
| 控制台 | [https://aiui.xfyun.cn/app](https://aiui.xfyun.cn/app) |
| 官方文档 | [https://aiui-doc.xf-yun.com/project-1/doc-584/](https://aiui-doc.xf-yun.com/project-1/doc-584/) |
| 本资料 Demo | `03_示例程序/07_语音交互/aiui_demo.py` |
| 运行环境 | Orin + Python 3 + 公网访问 |

典型链路：

1. 麦克风采集语音（第 8 章 ALSA 设备）
2. Demo 通过 WebSocket 将音频上传至 AIUI
3. 云端返回识别文本、语义/技能结果，以及 TTS 音频
4. 扬声器播放合成语音（第 8 章 ALSA 设备）

说明：

- AIUI 为云端服务，Orin 需能访问公网；账号、应用、资源额度与计费以讯飞开放平台为准。
- 本手册仅做上手演示；正式产品中的唤醒词、技能、人设、隐私合规等，请按项目需求在 AIUI 控制台配置，并遵守讯飞及当地法规要求。
- 本章解决「语音如何接入 AIUI 完成交互」。

### 9.2 注册 AIUI 应用

1. 打开 [AIUI 控制台](https://aiui.xfyun.cn/app)，使用科大讯飞账号登录（无账号请先注册）。
2. 创建 AIUI 应用，记录应用的 APPID、APIKey、APISecret。
3. 按官方文档配置场景（Demo 默认场景名可参考脚本中的 `SCENE`，需与控制台一致或按控制台实际场景名修改）。
4. 详细步骤与参数说明见：[AIUI 平台使用文档](https://aiui-doc.xf-yun.com/project-1/doc-584/)。

### 9.3 与麦克风/扬声器的关系

请先完成第 8 章，确认录音与播放正常，再运行本章 Demo。







| 功能 | 第 8 章 | 第 9 章 |
| --- | --- | --- |
| 录音设备 | `arecord -l` 查询 | `ALSA_DEVICE` 填同一设备 |
| 播放设备 | `aplay -l` 查询 | TTS 通过 `aplay -D` 播放 |
| 推荐写法 | `plughw:CARD=E3,DEV=0` | 与第 8 章保持一致 |

补充：

- 使用声卡名称（如 `CARD=E3`）比使用卡号（如 `plughw:2,0`）更稳定，避免重启或 USB 重枚举后设备号变化。

### 9.4 上传 Demo 至 Orin

在 Orin 远程终端创建目录：

```bash
mkdir -p ~/rokae_sdk/voice/demo
```

在解压后的本资料包根目录打开 PowerShell，执行：

```powershell
scp "03_示例程序/07_语音交互/aiui_demo.py" admin@192.168.71.51:rokae_sdk/voice/demo/
scp "03_示例程序/07_语音交互/readme.txt" admin@192.168.71.51:rokae_sdk/voice/demo/
```

上传完成后，文件位于 `~/rokae_sdk/voice/demo/`。

### 9.5 安装依赖并配置参数

在 Orin 上安装 WebSocket 客户端库：

```bash
/usr/bin/python3 -m pip install --user websocket-client
```

编辑 `~/rokae_sdk/voice/demo/aiui_demo.py`，至少修改下列参数：

```python
APPID = "你的APPID"
API_KEY = "你的APIKey"
API_SECRET = "你的APISecret"

# 与第 8 章确认过的录音/播放设备保持一致
ALSA_DEVICE = "plughw:CARD=E3,DEV=0"
ALSA_RECORD_DURATION_SEC = 5

# audio：麦克风交互；text：仅文本请求（便于无麦时联调云端）
DATA_TYPE = "audio"
```

可选：

| 参数 | 含义 |
| --- | --- |
| `SCENE` | AIUI 场景名，需与控制台配置匹配 |
| `VCN` | TTS 发音人 |
| `QUESTION` | `DATA_TYPE="text"` 时的提问文本 |
| `ALSA_DEVICE=""` | 改为读本地 pcm 文件 `AUDIO_PATH`，且不自动 aplay 播放 |

### 9.6 运行语音交互 Demo

确认 Orin 网络正常后执行：

```bash
cd ~/rokae_sdk/voice/demo
/usr/bin/python3 aiui_demo.py
```

`DATA_TYPE="audio"` 时，程序会：

1. 使用 `arecord` 按 `ALSA_RECORD_DURATION_SEC` 录音
2. 经 WebSocket 分帧上传 AIUI
3. 在终端打印识别结果、语义结果等
4. 若返回 TTS 且配置了 `ALSA_DEVICE`，则通过 `aplay` 播放；同时可将音频落盘为 `*.pcm`

无麦克风、仅验证云端连通时，可将 `DATA_TYPE` 改为 `"text"` 后再次运行。

#### 常见问题

| 现象 | 排查建议 |
| --- | --- |
| 鉴权/连接失败 | 检查 APPID、APIKey、APISecret；确认 Orin 可访问公网； |
| 录音无数据 | 先按第 8 章用 `arecord` 验证；核对 `ALSA_DEVICE` |
| 有识别无声音 | 先按第 8 章用 `aplay` 验证；检查 `alsamixer` 是否静音 |
| 回复不符合预期 | 在 AIUI 控制台核对场景名、技能与发音人配置 |

更完整的协议字段、技能与产品化配置，请以 [AIUI 官方文档](https://aiui-doc.xf-yun.com/project-1/doc-584/) 为准。



## 附录

### 附录 A 手臂与躯干 SDK 文档教程

| 内容 | 文档或链接 |
| --- | --- |
| 珞石技术文档首页 | [打开官网文档](https://docs.rokae.com/) |
| SDK 文档总览 | [打开 SDK 文档](https://docs.rokae.com/docs/SDK) |
| Python SDK 教程 | [Python SDK 简介](https://docs.rokae.com/docs/SDK/python/py_Intro) |
| 机械臂与躯干 Python 接口说明 | [Python SDK 接口说明](https://docs.rokae.com/docs/SDK/python/py_API) |
| xCore 控制系统使用手册 | [打开 xCore 使用手册](https://docs.rokae.com/docs/xCore) |

### 附录 B 底盘 SDK 文档

| 文档 | 文件位置 |
| --- | --- |
| AMR Control SDK 文档 | `04_接口与协议/01_底盘接口文档/*` |

### 附录 C 本资料包目录

正文提示上传 SDK、Demo 或查看接口文档时，可按下表快速找到对应类别。具体文件名和上传命令以正文为准。

| 资料包目录 | 内容 |
| --- | --- |
| `01_使用手册/` | 本上手参考手册（v1.0）及图片资源 |
| `02_SDK/` | 底盘、机械臂与躯干、头部相机 SDK，以及鱼眼相机资料（培训参考用） |
| `03_示例程序/` | 按设备分类的底盘、机械臂、躯干、CAN、相机、音频和语音交互 Demo |
| `04_接口与协议/` | 底盘接口文档和末端工具协议 |

说明：上表为本上手介绍资料包（v1.0）的目录结构，仅供二次开发培训与上手参考。

手臂和躯干运动 Demo 启动后会立即上电并执行动作。运行前必须确认机器人周围安全。 
