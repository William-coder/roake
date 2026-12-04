# sr_amr_battery_alert — 低电量语音告警

在 StandardRobots AMR 底盘 ROS2 包基础上**新增**的独立包，不修改 `sr_amr_control` 原有节点。

## 功能

- 订阅 `sr_amr_interfaces/BatteryState`（默认话题 `/sr_amr_control/battery_state`）
- 每 **60 秒**检测一次
- 当 **未充电**（`STATE_NO_CHARING`）且电量 **低于 20%** 时，通过 `aplay` 播放 WAV 告警音
- 扬声器设备优先自动检测 `aplay -l | grep HK`，得到 `plughw:N,0`（如 card 2 → `plughw:2,0`）

## 依赖

- ROS2 Humble
- 系统已安装 `alsa-utils`（`aplay`）
- 已编译并运行 `sr_amr_control`（发布 `battery_state` 话题）

## 编译

```bash
source /opt/ros/humble/setup.zsh
cd <workspace_root>
colcon build --packages-up-to sr_amr_battery_alert
source install/setup.zsh
```

## 运行

```bash
# 直接运行节点
ros2 run sr_amr_battery_alert battery_alert_node

# 或通过 launch
ros2 launch sr_amr_battery_alert battery_alert.launch.py

# 指定扬声器（card 3 示例）
ros2 launch sr_amr_battery_alert battery_alert.launch.py aplay_device:=plughw:3,0

# 自定义 WAV 与阈值
ros2 launch sr_amr_battery_alert battery_alert.launch.py \
  wav_file:=/path/to/your_alert.wav \
  low_threshold_percent:=15
```

## 替换告警语音

将实际语音文件替换为：

```
src/sr_amr_battery_alert/sounds/low_battery.wav
```

重新编译安装：

```bash
colcon build --packages-select sr_amr_battery_alert
```

## 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `battery_topic` | `/sr_amr_control/battery_state` | 电池状态话题 |
| `low_threshold_percent` | `20` | 低电量阈值（%） |
| `check_interval_sec` | `60.0` | 检测间隔（秒） |
| `wav_file` | 包内 `sounds/low_battery.wav` | 告警 WAV 路径 |
| `aplay_device` | 空（自动检测 HK） | ALSA 设备，如 `plughw:2,0` |
| `auto_detect_hk_device` | `true` | 是否自动检测 HK USB 扬声器 |

## 扬声器排查

```bash
aplay -l | grep HK
# 示例输出:
# card 2: REF [HK USB REF], device 0: USB Audio [USB Audio]
# 则使用 plughw:2,0

aplay -q -D plughw:2,0 share/sr_amr_battery_alert/sounds/low_battery.wav
```

也可设置环境变量 `AIUI_APLAY_DEVICE=plughw:2,0`。

## ARM Ubuntu 22.04 开机自启（systemd）

仓库根目录提供 `deploy/`：

```bash
cd <workspace_root>
sudo bash deploy/install_systemd.sh
# 或显式指定用户: sudo INSTALL_USER=<你的用户名> bash deploy/install_systemd.sh
sudo nano /etc/sr_amr/sr_amr.env   # 设置 SR_AMR_CONNECT_IP 等
sudo systemctl start sr-amr-control sr-amr-battery-alert
```

- 两个服务均在开机后 **等待 60 秒** 再启动（`ExecStartPre=/bin/sleep 60`），避免外设未就绪
- 启动脚本通过 `source /opt/ros/humble/setup.zsh` 与 workspace `setup.zsh` 加载 ROS2 环境

## 许可证

BSD-3-Clause
