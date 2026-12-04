import threading
from dataclasses import dataclass, field


@dataclass
class InternalState:
  movement_no: int = 0
  _movement_active: bool = field(default=False, init=False, repr=False)
  _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

  def generate_movement_no(self) -> int:
    with self._lock:
      self.movement_no += 1
      return self.movement_no

  def try_reserve_movement(self) -> bool:
    """Atomically reserve the one SDK movement channel shared by all actions."""
    with self._lock:
      if self._movement_active:
        return False
      self._movement_active = True
      return True

  def release_movement(self) -> None:
    with self._lock:
      self._movement_active = False
