import rclpy
from rclpy.node import Node
from rclpy.publisher import Publisher
from sros_sdk_py import SrpClient
from sros_sdk_py.main_pb2 import (
  HardwareState as HardwareStateProtocol,
)
from sros_sdk_py.main_pb2 import (
  MovementTask as MovementTaskProtocol,
)
from sros_sdk_py.main_pb2 import (
  SystemState as SystemStateProtocol,
)
from tf2_ros import PoseStamped, TransformBroadcaster, TransformStamped

from sr_amr_interfaces.msg import (
  BatteryState as BatteryStateMsg,
)
from sr_amr_interfaces.msg import (
  SystemState as SystemStateMsg,
)

from .estop_srv import EStopStateChecker
from .remote_control import RemoteControlStateChecker
from .utils.ros_bridge import srp_to_ros_unit, to_ros_pose


class MovementTaskStateCtrl:
  @staticmethod
  def is_moving(task: MovementTaskProtocol) -> bool:
    return task.state not in [
      MovementTaskProtocol.MT_NA,
      MovementTaskProtocol.MT_FINISHED,
    ]


class StatePublisher:
  _node: Node
  _srp_client: SrpClient
  _sys_state_publisher: Publisher
  _battery_state_publisher: Publisher
  _frame_id: str
  _parent_frame_id: str
  _remote_control_state_checker: RemoteControlStateChecker
  _tf_broadcaster: TransformBroadcaster

  def __init__(
    self, node: Node, client: SrpClient, frame_id: str, parent_frame_id: str
  ):
    self._node = node
    self._srp_client = client
    self._frame_id = frame_id
    self._parent_frame_id = parent_frame_id
    self._remote_control_state_checker = RemoteControlStateChecker(client)
    self._tf_broadcaster = TransformBroadcaster(node)

    self._sys_state_publisher = self._node.create_publisher(
      SystemStateMsg, 'system_state', 10
    )
    self._battery_state_publisher = self._node.create_publisher(
      BatteryStateMsg, 'battery_state', 10
    )

    self._srp_client.add_system_state_callback(self.publish_sys_state)
    self._srp_client.add_hardware_state_callback(self.publish_battery_state)

  def _srp_location_state_to_msg_location_state(
    self, location_state: SystemStateProtocol.LocationState
  ) -> int:
    State = SystemStateProtocol.LocationState

    match location_state:
      case State.LOCATION_STATE_ZERO:
        return SystemStateMsg.LOCATION_STATE_ZERO
      case State.LOCATION_STATE_NONE:
        return SystemStateMsg.LOCATION_STATE_NONE
      case State.LOCATION_STATE_INITIALING:
        return SystemStateMsg.LOCATION_STATE_INITIALING
      case State.LOCATION_STATE_RUNNING:
        return SystemStateMsg.LOCATION_STATE_RUNNING
      case State.LOCATION_STATE_RELOCATING:
        return SystemStateMsg.LOCATION_STATE_RELOCATING
      case State.LOCATION_STATE_ERROR:
        return SystemStateMsg.LOCATION_STATE_ERROR

    return SystemStateMsg.LOCATION_STATE_UNKNOWN

  def publish_sys_state(self, system_state: SystemStateProtocol):
    if system_state is None:
      return

    current_pose = to_ros_pose(system_state.location_pose)

    msg = SystemStateMsg()
    msg.header.stamp = self._node.get_clock().now().to_msg()
    msg.header.frame_id = self._frame_id

    msg.current_pose = current_pose
    msg.current_pose.header = msg.header

    msg.remote_control_active = (
      self._remote_control_state_checker.get_remote_control_status()
    )
    msg.remote_control_oba_active = (
      self._remote_control_state_checker.get_remote_control_oba_status()
    )
    msg.estop_active = EStopStateChecker.is_emergency_stopped(system_state)

    msg.current_map_name = system_state.map_name
    msg.current_station_id = system_state.station_no

    msg.location_confidence_score = system_state.location_pose.confidence
    msg.location_state = self._srp_location_state_to_msg_location_state(
      system_state.location_state
    )

    mc_state = system_state.mc_state
    msg.linear_velocity_x = srp_to_ros_unit(mc_state.v_x)
    msg.linear_velocity_y = srp_to_ros_unit(mc_state.v_y)
    msg.angular_velocity = srp_to_ros_unit(mc_state.w)

    msg.executing_movement_task = MovementTaskStateCtrl.is_moving(
      system_state.movement_state
    )
    msg.movement_task_manual_paused = (
      system_state.sys_state == SystemStateProtocol.SYS_STATE_TASK_MANUAL_PAUSED
    )
    msg.movement_task_obstacle_paused = (
      system_state.sys_state == SystemStateProtocol.SYS_STATE_TASK_NAV_PAUSED
    )

    if rclpy.ok():
      try:
        self._sys_state_publisher.publish(msg)
        self._publish_tf(current_pose)
      except Exception as e:
        self._node.get_logger().error(f'Publish failed: {e}')
    else:
      self._node.get_logger().debug(
        'Skipping publish: ROS2 context is invalid (shutting down)'
      )

  def _battery_state_to_msg_battery_state(
    self, battery_state: HardwareStateProtocol.BatteryState
  ) -> int:
    State = HardwareStateProtocol.BatteryState

    match battery_state:
      case State.BATTERY_NA:
        return BatteryStateMsg.STATE_NA
      case State.BATTERY_CHARGING:
        return BatteryStateMsg.STATE_CHARING
      case State.BATTERY_NO_CHARGING:
        return BatteryStateMsg.STATE_NO_CHARING

    return BatteryStateMsg.STATE_UNKNOWN

  def publish_battery_state(self, hardware_state: HardwareStateProtocol):
    if hardware_state is None:
      return

    msg = BatteryStateMsg()

    msg.remaining_percentage = hardware_state.battery_percentage
    msg.remaining_capacity = hardware_state.battery_remain_capacity
    msg.remaining_time = hardware_state.battery_remain_time

    msg.state = self._battery_state_to_msg_battery_state(hardware_state.battery_state)

    msg.voltage = hardware_state.battery_voltage
    msg.current = hardware_state.battery_current
    msg.temperature = hardware_state.battery_temperature

    msg.nominal_capacity = hardware_state.battery_nominal_capacity
    msg.use_cycles = hardware_state.battery_use_cycles

    msg.sn = hardware_state.battery_sn

    if rclpy.ok():
      try:
        self._battery_state_publisher.publish(msg)
      except Exception as e:
        self._node.get_logger().error(f'Publish failed: {e}')
    else:
      self._node.get_logger().debug(
        'Skipping publish: ROS2 context is invalid (shutting down)'
      )

  def _publish_tf(self, pose: PoseStamped):
    if pose is None:
      return

    position = pose.pose.position
    orientation = pose.pose.orientation

    t = TransformStamped()
    t.header.stamp = self._node.get_clock().now().to_msg()
    t.header.frame_id = self._parent_frame_id
    t.child_frame_id = self._frame_id

    t.transform.translation.x = position.x
    t.transform.translation.y = position.y
    t.transform.translation.z = position.z
    t.transform.rotation.x = orientation.x
    t.transform.rotation.y = orientation.y
    t.transform.rotation.z = orientation.z
    t.transform.rotation.w = orientation.w

    self._tf_broadcaster.sendTransform(t)
