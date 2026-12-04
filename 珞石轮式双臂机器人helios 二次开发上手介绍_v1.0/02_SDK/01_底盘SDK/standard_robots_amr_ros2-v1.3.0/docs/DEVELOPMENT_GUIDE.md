# Standard-Robots AMR ROS2 开发手册

整体结构：

![design](./design.png)

ROS2 的包是封装了 sros_sdk_py，以标准 ROS2 的 msg、srv、action 定义的接口，以及一些 ROS2 节点的功能包。

ROS2 的包之间通过 ROS2 的 topic、service、action 进行通信。

## 代码架构

分为两个包：

- [sr_amr_interfaces](./src/sr_amr_interfaces/README.md): 定义了自定义消息、服务和动作接口。
- [sr_amr_control](./src/sr_amr_control/README.md): 实现了控制 AMR 底盘的 ROS2 节点。

## 代码规范

- 遵循 ROS2 和 Python 的编码规范。
- 尽可能复用 ROS2 的内置消息信息，只有在必要时才定义自定义消息。
- 自定义的消息、服务和动作接口应该放在 `sr_amr_interfaces` 包中，并且应该有清晰的命名和文档说明。
- 尽量使用英文文档，以便后续的国际化需求。

---

参考文档：

- [ROS2 内置消息类型](https://github.com/ros2/common_interfaces/tree/humble)
