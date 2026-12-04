#ifndef ROKAE_DRIVER_HPP
#define ROKAE_DRIVER_HPP

#include <vector>
#include <array>
#include <queue>
#include <mutex>
#include <thread>
#include <memory>
#include <atomic>

#include <chrono>

#include <rokae/robot.h>
#include <rokae/model.h>
// #include "motion_control_rt.h"

using namespace rokae;

class RokaeDriver
{
public:
  RokaeDriver();
  ~RokaeDriver();

  bool connect();
  void disconnect();
  void read(std::vector<double>& pos);
  void write(const std::vector<double>& cmd);

private:
  xMateErProRobot robot_L_;
  xMateErProRobot robot_R_;
  std::unique_ptr<PCB4Robot> robot_trunk_;
  std::error_code ec_l_, ec_r_, ec_t_;

  bool left_connected_{false};
  bool right_connected_{false};
  bool trunk_connected_{false};

  std::shared_ptr<RtMotionControlCobot<7>> rtCon_L;
  std::shared_ptr<RtMotionControlCobot<7>> rtCon_R;

  // The SDK invokes the real-time callbacks at 1 kHz.  ROS write() only
  // updates these targets; it must never perform blocking network I/O.
  std::mutex arm_command_mutex_;
  std::array<double, 7> left_target_{};
  std::array<double, 7> right_target_{};
  std::array<double, 7> left_sent_{};
  std::array<double, 7> right_sent_{};
  std::atomic<bool> left_loop_running_{false};
  std::atomic<bool> right_loop_running_{false};

  // 躯干线程
  std::thread trunk_thread_;
  std::queue<std::vector<double>> trunk_queue_;
  std::mutex queue_mutex_;
  bool run_trunk_thread_;

  void trunk_thread_loop();
  void execute_trunk(const std::vector<double>& cmd);
  void waitForFinish(BaseRobot& robot, const std::string& traj_id);
  bool start_arm_control();
  void stop_arm_control() noexcept;
};

#endif
