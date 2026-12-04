import copy
import threading
from typing import Any, Dict, Optional

from sr_amr_interfaces.msg import BatteryState, SystemState

from .converters import battery_state_to_dict, system_state_to_dict
from .protocol import now_timestamp

VALID_STATE_KINDS = ("all", "battery", "battery_state", "system", "system_state")


class StateCache:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest_battery: Optional[Dict[str, Any]] = None
        self._latest_battery_received_at: Optional[float] = None
        self._latest_system: Optional[Dict[str, Any]] = None
        self._latest_system_received_at: Optional[float] = None

    def update_battery(self, msg: BatteryState) -> None:
        with self._lock:
            self._latest_battery = battery_state_to_dict(msg)
            self._latest_battery_received_at = now_timestamp()

    def update_system(self, msg: SystemState) -> None:
        with self._lock:
            self._latest_system = system_state_to_dict(msg)
            self._latest_system_received_at = now_timestamp()

    def snapshot(self, kind: str = "all", max_age_sec: float = 0.0) -> Dict[str, Any]:
        normalized = normalize_state_kind(kind)
        with self._lock:
            battery_data = copy.deepcopy(self._latest_battery)
            battery_received_at = self._latest_battery_received_at
            system_data = copy.deepcopy(self._latest_system)
            system_received_at = self._latest_system_received_at

        snapshot: Dict[str, Any] = {}
        if normalized in ("all", "battery", "battery_state"):
            snapshot["battery"] = state_wrapper(
                battery_data,
                battery_received_at,
                max_age_sec,
            )
        if normalized in ("all", "system", "system_state"):
            snapshot["system"] = state_wrapper(
                system_data,
                system_received_at,
                max_age_sec,
            )
        return snapshot

    def status(self, max_age_sec: float = 0.0) -> Dict[str, Any]:
        with self._lock:
            battery_age = state_age_sec(self._latest_battery_received_at)
            system_age = state_age_sec(self._latest_system_received_at)
            return {
                "battery_available": self._latest_battery is not None,
                "battery_received_at": self._latest_battery_received_at,
                "battery_age_sec": battery_age,
                "battery_stale": state_is_stale(
                    self._latest_battery_received_at,
                    max_age_sec,
                ),
                "system_available": self._latest_system is not None,
                "system_received_at": self._latest_system_received_at,
                "system_age_sec": system_age,
                "system_stale": state_is_stale(
                    self._latest_system_received_at,
                    max_age_sec,
                ),
            }


def normalize_state_kind(kind: str = "all") -> str:
    normalized = (kind or "all").strip().lower()
    if normalized not in VALID_STATE_KINDS:
        raise ValueError(
            "kind must be one of: %s" % ", ".join(sorted(VALID_STATE_KINDS))
        )
    return normalized


def state_age_sec(received_at: Optional[float]) -> Optional[float]:
    if received_at is None:
        return None
    return max(0.0, now_timestamp() - received_at)


def state_is_stale(received_at: Optional[float], max_age_sec: float) -> bool:
    age = state_age_sec(received_at)
    if age is None:
        return True
    if max_age_sec <= 0:
        return False
    return age > max_age_sec


def state_wrapper(
    data: Optional[Dict[str, Any]],
    received_at: Optional[float],
    max_age_sec: float,
) -> Dict[str, Any]:
    return {
        "available": data is not None,
        "received_at": received_at,
        "age_sec": state_age_sec(received_at),
        "stale": state_is_stale(received_at, max_age_sec),
        "data": data,
    }
