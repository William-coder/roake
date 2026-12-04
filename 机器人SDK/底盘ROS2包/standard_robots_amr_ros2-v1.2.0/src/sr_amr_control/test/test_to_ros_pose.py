import unittest

from sr_amr_control.utils.ros_bridge import to_ros_pose


class TestToROSPose(unittest.TestCase):
  def test_to_ros_pose(self):
    # Create a mock protobuf pose
    protobuf_pose = type(
      'Pose',
      (object,),
      {'x': 1000, 'y': 2000, 'z': 3000, 'yaw': 1571, 'pitch': 0, 'roll': 0},
    )()

    # Call the function
    ros_pose = to_ros_pose(protobuf_pose)

    # Assert the values
    self.assertEqual(ros_pose.pose.position.x, 1.0)
    self.assertEqual(ros_pose.pose.position.y, 2.0)
    self.assertEqual(ros_pose.pose.position.z, 3.0)
    self.assertAlmostEqual(ros_pose.pose.orientation.x, 0.0)
    self.assertAlmostEqual(ros_pose.pose.orientation.y, 0.0)
    self.assertAlmostEqual(ros_pose.pose.orientation.z, 0.707, places=3)
    self.assertAlmostEqual(ros_pose.pose.orientation.w, 0.707, places=3)


if __name__ == '__main__':
  unittest.main()
