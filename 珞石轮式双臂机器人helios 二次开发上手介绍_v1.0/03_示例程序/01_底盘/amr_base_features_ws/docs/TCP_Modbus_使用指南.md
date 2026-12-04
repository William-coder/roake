# AMR 基础包 TCP / Modbus 客户接入指南

本文面向部署和集成客户，说明如何使用基础包的 `tcp` 模式控制底盘、机械臂和躯干。

> 安全前提：所有会导致上电、复位或运动的请求只能在现场清空、急停可触及、操作者确认安全后发送。网络命令不能替代现场急停。

## 1. 功能范围

基础包提供一个 TCP 服务，客户的上位机只需要向它发送一行一个 JSON 的请求（NDJSON）。服务会按设备类型转发：

| 设备 | 实际控制链路 | 客户可调用的能力 |
| --- | --- | --- |
| 底盘 | TCP → ROS Action → StandardRobots SDK | 按站点号导航、取消导航、查询状态 |
| 右臂 / 左臂 / 躯干 | TCP → Modbus TCP → xCore | 查询状态、急停复位/清报警、自动模式/上电、调用客户定义任务号 |

基础包**不提供通用的机械臂关节、笛卡尔点位或客户业务流程接口**。客户应把每个可执行动作（如回零、取料、放料）编写为 xCore 中的 RL 程序，再为它分配任务号；TCP 服务只负责可靠地触发该任务号及读取结果。

## 2. Modbus 配置

### 2.1 xCore 配置

每个要通过 Modbus 控制的 xCore（右臂、左臂或躯干）均需完成以下配置：

1. 设置固定 IP，与 Orin 处于可路由网段；启用 **Modbus TCP Server**，通常为端口 `502`，并记录 Unit ID。
2. 导入或按相同语义创建 Modbus 寄存器。随交付提供的 `register(1).xml` 定义了本基础包默认使用的寄存器名称与地址。
3. 编写并部署 RL 程序：当任务命令寄存器出现非零任务号时，执行对应动作；完成后写入完成标志，并保证下次任务前握手恢复空闲。
4. 在 xCore / RobotAssist 侧确认急停、安全门、报警、自动模式和电机上电策略符合现场安全要求。

### 2.2 默认寄存器约定

| 地址 | XML 名称 | 用途 |
| --- | --- | --- |
| 40000 | `ext_reset` | 外部复位 |
| 40001 / 40002 | `ext_cmd_set` / `ext_resp_get` | 外部命令请求/应答握手 |
| 40003–40010 | `ext_request_data` | 8 个请求数据寄存器 |
| 40011–40020 | `ext_error_code`、`ext_resp_set`、`ext_response_data` | 错误码、应答及 8 个返回数据寄存器 |
| 40021–40025 | `sta_robot_moving`、`sta_motor`、`sta_operation_mode`、`sta_error_code`、`sta_robot_is_busy` | 运动、电机、模式、报警、忙状态 |
| 40026–40029 | `ctrl_pptomain`、`ctrl_program_start`、`ctrl_program_stop`、`sta_program_reset` | 程序切换/启动/停止/复位状态 |
| 40030 / 40031 | `sta_program` / `sta_program_full` | 程序状态 |
| 40032 / 40035–40037 | 自动上电切换、电机上电、急停复位清报警、自动模式切换 | 上电和安全准备 |
| 40050 | `sta_home` | 回零状态 |
| 40100 / 40101 | 任务命令 / 任务完成 | 基础包调用 RL 动作的主握手 |

默认约定为：`40100=0` 且 `40101=0` 代表空闲；桥接服务将任务号写入 `40100`；xCore 动作结束后把 `40101` 写为非零。实际项目如采用不同地址或完成语义，必须同步修改 `/etc/amr_base_features.env` 中对应的 `AMR_ARM_REG_*` 参数，并先做静止单步验证。

### 2.3 Orin 侧 Modbus 与 TCP 配置

编辑 `/etc/amr_base_features.env`，至少填写每个控制器的 IP，并为外部 TCP 访问配置令牌：

```ini
AMR_CONTROL_PROFILE=tcp

# TCP 服务：生产环境不要留空令牌
AMR_TCP_HOST=0.0.0.0
AMR_TCP_PORT=9000
AMR_TCP_TOKEN=请替换为随机长字符串
AMR_TCP_ALLOW_UNAUTHENTICATED_REMOTE=false

# Modbus 控制器（按实际机器人填写）
AMR_ARM_MODBUS_HOST=右臂_xCore_IP
AMR_ARM_MODBUS_PORT=502
AMR_LEFT_ARM_MODBUS_ENABLED=true
AMR_LEFT_ARM_MODBUS_HOST=左臂_xCore_IP
AMR_LEFT_ARM_MODBUS_PORT=502
AMR_TORSO_MODBUS_ENABLED=true
AMR_TORSO_MODBUS_HOST=躯干控制器_IP
AMR_TORSO_MODBUS_PORT=502
```

切换到 TCP 模式会停止其他控制通道，再启动底盘 SDK、TCP/Modbus 桥和低电量告警：

```bash
sudo /home/admin/amr_base_features_ws/scripts/switch_amr_control_mode.sh 2
```

确认服务状态：

```bash
systemctl is-active amr-base.target amr-control.service amr-modbus-bridge.service
sudo journalctl -u amr-modbus-bridge.service -f
```

`full_joystick` 与 `tcp` 是互斥模式。不得在手柄 xCoreSDK 实时控制仍在运行时同时启用 Modbus 机械臂控制。

## 3. 使用 TCP / Modbus

请先完成第 2 节配置，并按 [部署与模式切换手册](使用手册.md) 切换到 TCP / Modbus 模式。

### 3.1 TCP 协议

- 地址：`192.168.71.51:9000`；默认仅监听本机 `127.0.0.1`，配置 `AMR_TCP_HOST=0.0.0.0` 后才可由局域网上位机访问。
- 编码：UTF-8；每一行一个 JSON 对象，以换行结尾（NDJSON）。
- 每个请求应包含 `type`、`cmd`、`request_id` 和 `timestamp`；启用令牌后必须包含 `token`。
- 返回值也是 JSON。`type=ack` 表示请求已接受；`type=error` 表示被拒绝或执行失败；机械臂和底盘动作可能在 `ack` 后继续返回状态/结果。

在 Linux 上位机可用以下方式发送单个请求（将 IP 和令牌替换为现场值）：

```bash
printf '%s\n' '{"type":"command","cmd":"get_status","request_id":"status-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}' | nc -w 3 192.168.71.51 9000
```

先使用只读请求确认连接，再发送任何上电或运动请求。

### 3.2 常用请求示例

以下示例均发送到 `192.168.71.51:9000`；生产环境请保留 `token` 字段。

#### 3.2.1 只读查询

```json
{"type":"command","cmd":"get_status","request_id":"status-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
{"type":"command","cmd":"get_state","kind":"all","request_id":"state-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
{"type":"command","cmd":"get_arm_status","request_id":"arm-status-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
{"type":"command","cmd":"get_battery_state","request_id":"battery-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
```

#### 3.2.2 机械臂/躯干安全准备

`reset_arm_estop` 会请求急停复位和报警清除；`prepare_arms` 会请求切换自动模式及电机上电。它们均可能改变设备状态，必须先确认现场安全。

```json
{"type":"command","cmd":"reset_arm_estop","request_id":"reset-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
{"type":"command","cmd":"prepare_arms","request_id":"prepare-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
```

需要对单台设备执行基础操作时，使用 `manual_arm_control`。`controller` 只能是 `right_arm`、`left_arm` 或 `torso`；`action` 支持 `prepare`、`switch_auto`、`motor_on`、`reset_arm`、`pptomain`、`clear_alarm`、`clear_task_command`、`estop_reset`、`set_speed`、`home`，右臂额外支持 `open_gripper`、`close_gripper`。

```json
{"type":"command","cmd":"manual_arm_control","controller":"right_arm","action":"motor_on","request_id":"motor-on-r-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
```

#### 3.2.3 运行客户定义的 RL 动作

任务号由客户在 xCore/RL 程序中定义。示例中的 `111` 仅为示例，不代表基础包内置动作：

```json
{"type":"command","cmd":"run_arm_action","controller":"right_arm","task_number":111,"timeout_sec":180,"request_id":"right-task-111","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
```

同一接口可将 `controller` 改为 `left_arm` 或 `torso`。基础包一次只执行一个明确请求，不会自动推断或编排多设备动作。

默认 `AMR_ARM_MODBUS_COMMAND_MODE=task_number` 下，`run_arm_action` 的含义是写入任务号 `40100`，**不是**替客户上传、编译或任意启动一段 RL 源码。客户需使 xCore 的已部署程序按该任务号执行对应动作。若项目采用基础包的 `rl_program` 命令模式，则必须按该模式的 xCore 程序启动/停止寄存器约定完成现场配置，并在交付前单独验证。

#### 3.2.4 底盘按站点导航

`station_id` 是 StandardRobots 底盘中已配置的站点号，不是坐标，也不是持续速度指令：

```json
{"type":"command","cmd":"move_to_station","station_id":2,"request_id":"move-station-2","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
{"type":"command","cmd":"cancel_move","request_id":"cancel-1","timestamp":1787300000.0,"token":"YOUR_TOKEN"}
```

桥接服务在开始底盘移动前会执行状态安全检查；机械臂/躯干未满足回零等要求时，底盘请求会被拒绝。当前基础包 TCP 协议不提供任意 `cmd_vel` 速度遥控接口。

### 3.3 客户验收顺序

1. 确认 xCore IP、网线、端口 `502`、Unit ID 和寄存器读写均正确。
2. 在 xCore 本地验证每个 RL 任务号不会产生意外运动，并确认 `40100/40101` 握手空闲和完成行为。
3. 启动 TCP 模式后，先发送 `get_status`、`get_state`、`get_arm_status`。
4. 现场清空后，单独测试 `prepare_arms` 与一个低风险、低速的任务号。
5. 所有机械臂/躯干回到满足底盘安全条件的姿态后，最后测试 `move_to_station`。

### 3.4 常见问题

| 现象 | 优先检查 |
| --- | --- |
| TCP 只能本机连接 | `AMR_TCP_HOST` 是否仍为 `127.0.0.1`；局域网访问需改为 `0.0.0.0` 并配置令牌/防火墙。 |
| `unauthorized` | 请求缺少或使用了错误的 `token`。 |
| `arm_gateway_unavailable` | `amr-modbus-bridge.service` 未正常启动，或 Modbus 控制器配置组合不完整。 |
| Modbus 超时/离线 | 检查 xCore 上电、IP、网段、端口 502、Unit ID 和 Modbus TCP 服务。 |
| 任务请求成功但机械臂不动 | 检查 xCore 的 RL 程序是否监听该任务号、寄存器地址是否一致、任务完成握手是否按约定复位。 |
| 底盘请求被拒绝 | 检查 `amr-control.service`、底盘站点号、机器人状态以及机械臂/躯干是否满足底盘安全检查。 |
