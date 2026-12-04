import threading
import unittest

from sr_amr_control.utils.internal_state import InternalState


class TestInternalState(unittest.TestCase):
  def test_only_one_movement_channel_can_be_reserved(self):
    state = InternalState()
    results = []
    barrier = threading.Barrier(8)

    def reserve():
      barrier.wait()
      results.append(state.try_reserve_movement())

    threads = [threading.Thread(target=reserve) for _ in range(8)]
    for thread in threads:
      thread.start()
    for thread in threads:
      thread.join()

    self.assertEqual(results.count(True), 1)
    self.assertEqual(results.count(False), 7)
    state.release_movement()
    self.assertTrue(state.try_reserve_movement())

  def test_movement_numbers_are_unique_across_threads(self):
    state = InternalState()
    numbers = []
    lock = threading.Lock()

    def generate():
      value = state.generate_movement_no()
      with lock:
        numbers.append(value)

    threads = [threading.Thread(target=generate) for _ in range(50)]
    for thread in threads:
      thread.start()
    for thread in threads:
      thread.join()

    self.assertEqual(sorted(numbers), list(range(1, 51)))


if __name__ == '__main__':
  unittest.main()
