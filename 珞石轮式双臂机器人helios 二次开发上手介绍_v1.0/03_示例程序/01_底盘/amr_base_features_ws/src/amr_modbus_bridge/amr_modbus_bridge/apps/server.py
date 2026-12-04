import asyncio
import logging
import threading
from typing import Any, Optional

import rclpy
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor

from ..core.config_loader import build_arm_from_node
from ..devices.arm_gateway import ArmGateway
from ..ros.ros_bridge import AmrRosBridge
from ..tcp.simple_tcp_server import run_simple_tcp_server
from ..tcp.tcp_server import run_tcp_server


LOGGER = logging.getLogger(__name__)


def run_async_servers(
    bridge: AmrRosBridge,
    arm_gateway: ArmGateway,
) -> None:
    """Run asyncio TCP servers away from the ROS executor's main thread."""
    try:
        asyncio.run(run_servers(bridge, arm_gateway))
    except Exception:  # noqa: BLE001 - preserve the TCP error path for diagnosis
        LOGGER.exception("AMR TCP server loop stopped unexpectedly")


async def run_servers(
    bridge: AmrRosBridge,
    arm_gateway: ArmGateway,
) -> None:
    async def initialize_arms() -> None:
        try:
            result = await arm_gateway.arm.initialize_startup()
            bridge.get_logger().info("Mechanical-arm startup initialized: %s" % result)
        except Exception as exc:  # noqa: BLE001 - keep bridge diagnostics available
            bridge.get_logger().error(
                "Mechanical-arm automatic startup failed; motion remains blocked: %s"
                % exc
            )

    async def monitor_arm_reconnects() -> None:
        """Re-run automatic mode/power-on after an xCore controller reboot."""

        arm = arm_gateway.arm
        managed_arms = [
            candidate
            for candidate in (
                getattr(arm, "right_arm", None),
                getattr(arm, "left_arm", None),
                getattr(arm, "torso", None),
            )
            if candidate is not None
        ]
        if not managed_arms:
            managed_arms = [arm]

        offline_samples = {candidate: 0 for candidate in managed_arms}
        reconnect_armed = {candidate: False for candidate in managed_arms}
        recovery_tasks: dict[Any, asyncio.Task[Any]] = {}

        while True:
            for candidate in managed_arms:
                recovery = recovery_tasks.get(candidate)
                if recovery is not None:
                    if not recovery.done():
                        continue
                    recovery_tasks.pop(candidate, None)
                    try:
                        result = recovery.result()
                        bridge.get_logger().info(
                            "Mechanical-arm reconnect startup initialized: %s" % result
                        )
                    except Exception as exc:  # noqa: BLE001 - keep monitoring
                        bridge.get_logger().error(
                            "Mechanical-arm reconnect startup failed; motion remains blocked: %s"
                            % exc
                        )

                try:
                    status = await candidate.get_status()
                    connected = bool(status.get("connected", False))
                except Exception:  # noqa: BLE001 - an unreadable arm is offline
                    connected = False

                if not connected:
                    offline_samples[candidate] += 1
                    # Require two consecutive misses so one transient Modbus
                    # timeout cannot unexpectedly switch mode or power motors.
                    if offline_samples[candidate] >= 2:
                        reconnect_armed[candidate] = True
                    continue

                offline_samples[candidate] = 0
                if reconnect_armed[candidate]:
                    reconnect_armed[candidate] = False
                    bridge.get_logger().warning(
                        "%s xCore reconnected after an offline period; "
                        "requesting automatic mode and motor power-on"
                        % getattr(candidate, "label", "Mechanical arm")
                    )
                    recovery_tasks[candidate] = asyncio.create_task(
                        candidate.initialize_startup()
                    )

            await asyncio.sleep(2.0)

    tasks = [asyncio.create_task(run_tcp_server(bridge, arm_gateway))]
    if bridge.simple_protocol_enabled:
        tasks.append(asyncio.create_task(run_simple_tcp_server(bridge)))
    tasks.append(asyncio.create_task(initialize_arms()))
    tasks.append(asyncio.create_task(monitor_arm_reconnects()))
    await asyncio.gather(*tasks)


def main(args: Optional[Any] = None) -> None:
    rclpy.init(args=args)
    bridge = AmrRosBridge()
    arm = build_arm_from_node(bridge)
    if arm.__class__.__name__ == "MockArmClient":
        bridge.get_logger().warning(
            "SAFETY WARNING: mock arm mode is active; no physical arm motion will occur"
        )
    arm_gateway = ArmGateway(bridge, arm)

    executor = SingleThreadedExecutor()
    executor.add_node(bridge)
    server_thread = threading.Thread(
        target=run_async_servers,
        args=(bridge, arm_gateway),
        name="amr-tcp-servers",
        daemon=True,
    )
    server_thread.start()
    bridge.get_logger().info("ROS telemetry executor started on main thread")

    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        executor.shutdown()
        close_arm = getattr(arm, "close", None)
        if callable(close_arm):
            close_arm()
        bridge.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
