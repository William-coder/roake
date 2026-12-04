#ifndef ROKAE_DRIVER_HPP
#define ROKAE_DRIVER_HPP

#include <vector>
#include <array>
#include <queue>
#include <mutex>
#include <thread>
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
  PCB4Robot robot_trunk_;
  std::error_code ec_l_, ec_r_, ec_t_;

  // 左臂线程
  std::thread left_thread_;
  std::mutex left_mutex_;
  std::array<double,7> left_target_{};
  // 右臂线程
  std::thread right_thread_;
  std::mutex right_mutex_;
  std::array<double,7> right_target_{};
  // 躯干线程
  std::thread trunk_thread_;
  std::mutex trunk_mutex_;
  std::vector<double> trunk_target_{std::vector<double>(6,0.0)};
  bool run_threads_{false};

  void left_thread_loop();
  void right_thread_loop();
  void trunk_thread_loop();

  void execute_left(const std::array<double,7>& cmd);
  void execute_right(const std::array<double,7>& cmd);
  void execute_trunk(const std::vector<double>& cmd);
  void waitForFinish(BaseRobot& robot, const std::string& traj_id);
  void waitRobot(BaseRobot &robot);
};

#endif