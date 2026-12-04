from typing import Any, Dict

from sr_amr_interfaces.msg import BatteryState, SystemState


def ros_time_to_dict(stamp: Any) -> Dict[str, Any]:
    sec = int(stamp.sec)
    nanosec = int(stamp.nanosec)
    return {
        "sec": sec,
        "nanosec": nanosec,
        "time_sec": sec + nanosec / 1_000_000_000.0,
    }


def header_to_dict(header: Any) -> Dict[str, Any]:
    return {
        "stamp": ros_time_to_dict(header.stamp),
        "frame_id": str(header.frame_id),
    }


def pose_stamped_to_dict(pose_stamped: Any) -> Dict[str, Any]:
    pose = pose_stamped.pose
    return {
        "header": header_to_dict(pose_stamped.header),
        "position": {
            "x": float(pose.position.x),
            "y": float(pose.position.y),
            "z": float(pose.position.z),
        },
        "orientation": {
            "x": float(pose.orientation.x),
            "y": float(pose.orientation.y),
            "z": float(pose.orientation.z),
            "w": float(pose.orientation.w),
        },
    }


def battery_state_to_dict(msg: BatteryState) -> Dict[str, Any]:
    return {
        "remaining_percentage": int(msg.remaining_percentage),
        "remaining_capacity": int(msg.remaining_capacity),
        "remaining_time": int(msg.remaining_time),
        "state": int(msg.state),
        "voltage": int(msg.voltage),
        "current": int(msg.current),
        "temperature": int(msg.temperature),
        "nominal_capacity": int(msg.nominal_capacity),
        "use_cycles": int(msg.use_cycles),
        "sn": [str(item) for item in msg.sn],
    }


def system_state_to_dict(msg: SystemState) -> Dict[str, Any]:
    return {
        "header": header_to_dict(msg.header),
        "location_state": int(msg.location_state),
        "location_confidence_score": int(msg.location_confidence_score),
        "current_pose": pose_stamped_to_dict(msg.current_pose),
        "estop_active": bool(msg.estop_active),
        "remote_control_active": bool(msg.remote_control_active),
        "remote_control_oba_active": bool(msg.remote_control_oba_active),
        "linear_velocity_x": float(msg.linear_velocity_x),
        "linear_velocity_y": float(msg.linear_velocity_y),
        "angular_velocity": float(msg.angular_velocity),
        "current_map_name": str(msg.current_map_name),
        "current_station_id": int(msg.current_station_id),
        "executing_movement_task": bool(msg.executing_movement_task),
        "movement_task_manual_paused": bool(msg.movement_task_manual_paused),
        "movement_task_obstacle_paused": bool(msg.movement_task_obstacle_paused),
    }
