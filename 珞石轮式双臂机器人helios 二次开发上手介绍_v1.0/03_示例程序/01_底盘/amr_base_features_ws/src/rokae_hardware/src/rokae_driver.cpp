#include "rokae_hardware/rokae_driver.hpp"
#include <iostream>
#include <thread>
#include <chrono>
#include <stdexcept>
#include <cstdlib>
#include <algorithm>
#include <cmath>
#include <rclcpp/rclcpp.hpp>

using namespace rokae;

namespace
{
std::string env_or_default(const char *name, const char *fallback)
{
  const char *value = std::getenv(name);
  return value != nullptr && value[0] != '\0' ? value : fallback;
}

bool env_enabled(const char *name, bool fallback)
{
  const char *value = std::getenv(name);
  if (value == nullptr || value[0] == '\0') return fallback;
  const std::string setting(value);
  return setting == "1" || setting == "true" || setting == "TRUE" ||
         setting == "yes" || setting == "YES" || setting == "on" ||
         setting == "ON";
}
}

RokaeDriver::RokaeDriver()
  : run_trunk_thread_(false){}
RokaeDriver::~RokaeDriver() {disconnect();}

bool RokaeDriver::connect()
{
  const std::string local_ip = env_or_default(
    "AMR_ROBOT_LOCAL_IP", "192.168.71.51");
  const std::string left_ip = env_or_default(
    "AMR_LEFT_ARM_MODBUS_HOST", "192.168.71.161");
  const std::string right_ip = env_or_default(
    "AMR_ARM_MODBUS_HOST", "192.168.71.160");
  const std::string trunk_ip = env_or_default(
    "AMR_TORSO_MODBUS_HOST", "192.168.71.254");
  const bool enable_left_arm = env_enabled("AMR_ENABLE_LEFT_ARM", true);

  RCLCPP_INFO(
    rclcpp::get_logger("RokaeDriver"),
    "Connecting full-body control: local=%s left=%s right=%s trunk=%s",
    local_ip.c_str(), left_ip.c_str(), right_ip.c_str(), trunk_ip.c_str());

  if (enable_left_arm) try {
    robot_L_.connectToRobot(left_ip, local_ip);
    ec_l_.clear();
    const auto left_state = robot_L_.operationState(ec_l_);
    if (ec_l_) throw std::runtime_error("read left operation state: " + ec_l_.message());
    RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"),
      "[RokaeDriver] 左臂连接前状态=%d", static_cast<int>(left_state));
    if (left_state == OperationState::rtControlling) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 左臂残留在实时控制状态，执行 stopMove");
      ec_l_.clear();
      robot_L_.setMotionControlMode(MotionControlMode::RtCommand, ec_l_);
      if (ec_l_) throw std::runtime_error("restore left real-time mode: " + ec_l_.message());
      auto stale_rt = robot_L_.getRtMotionController().lock();
      if (!stale_rt) throw std::runtime_error("left residual real-time controller unavailable");
      stale_rt->stopMove();
      std::this_thread::sleep_for(std::chrono::milliseconds(500));
      ec_l_.clear();
      robot_L_.setMotionControlMode(MotionControlMode::Idle, ec_l_);
      if (ec_l_) throw std::runtime_error("set left idle after recovery: " + ec_l_.message());
    } else if (left_state == OperationState::moving || left_state == OperationState::jogging) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 左臂仍处于 moving，先请求规划停止");
      ec_l_.clear();
      robot_L_.stop(ec_l_);
      if (ec_l_) throw std::runtime_error("stop residual left motion: " + ec_l_.message());
      std::this_thread::sleep_for(std::chrono::milliseconds(500));
      ec_l_.clear();
      if (robot_L_.operationState(ec_l_) == OperationState::moving)
        throw std::runtime_error("left arm remains moving after stop request");
    }
    ec_l_.clear();
    robot_L_.setOperateMode(OperateMode::automatic, ec_l_);
    if (ec_l_) throw std::runtime_error("set automatic mode: " + ec_l_.message());
    ec_l_.clear();
    // SDK requires network tolerance to be configured before entering RtCommand.
    robot_L_.setRtNetworkTolerance(20,ec_l_);
    if (ec_l_) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 左臂不支持当前网络容差设置，继续使用控制器默认值: %s",
        ec_l_.message().c_str());
    }
    ec_l_.clear();
    robot_L_.setMotionControlMode(MotionControlMode::RtCommand, ec_l_);
    if (ec_l_) throw std::runtime_error("set real-time mode: " + ec_l_.message());
    ec_l_.clear();
    robot_L_.setPowerState(true, ec_l_);
    if (ec_l_) throw std::runtime_error("power on: " + ec_l_.message());
    robot_L_.startReceiveRobotState(std::chrono::milliseconds(1), {RtSupportedFields::jointPos_m});
    auto base_L = robot_L_.getRtMotionController().lock();
    rtCon_L = std::dynamic_pointer_cast<RtMotionControlCobot<7>>(base_L);
    if (!rtCon_L) throw std::runtime_error("left real-time controller unavailable");
    left_connected_ = true;
    RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 左臂连接成功: %s", left_ip.c_str());
  } catch (const std::exception &e) {
    left_connected_ = false;
    rtCon_L.reset();
    std::error_code cleanup_ec;
    robot_L_.disconnectFromRobot(cleanup_ec);
    RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 左臂连接失败: %s", e.what());
  } else {
    left_connected_ = false;
    RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
      "[RokaeDriver] AMR_ENABLE_LEFT_ARM=false，跳过左臂，不向 %s 建立任何连接",
      left_ip.c_str());
  }

  try {
    robot_R_.connectToRobot(right_ip, local_ip);
    ec_r_.clear();
    const auto right_state = robot_R_.operationState(ec_r_);
    if (ec_r_) throw std::runtime_error("read right operation state: " + ec_r_.message());
    RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"),
      "[RokaeDriver] 右臂连接前状态=%d", static_cast<int>(right_state));
    if (right_state == OperationState::rtControlling) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 右臂残留在实时控制状态，执行 stopMove");
      ec_r_.clear();
      robot_R_.setMotionControlMode(MotionControlMode::RtCommand, ec_r_);
      if (ec_r_) throw std::runtime_error("restore right real-time mode: " + ec_r_.message());
      auto stale_rt = robot_R_.getRtMotionController().lock();
      if (!stale_rt) throw std::runtime_error("right residual real-time controller unavailable");
      stale_rt->stopMove();
      std::this_thread::sleep_for(std::chrono::milliseconds(500));
      ec_r_.clear();
      robot_R_.setMotionControlMode(MotionControlMode::Idle, ec_r_);
      if (ec_r_) throw std::runtime_error("set right idle after recovery: " + ec_r_.message());
    } else if (right_state == OperationState::moving || right_state == OperationState::jogging) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 右臂仍处于 moving，先请求规划停止");
      ec_r_.clear();
      robot_R_.stop(ec_r_);
      if (ec_r_) throw std::runtime_error("stop residual right motion: " + ec_r_.message());
      std::this_thread::sleep_for(std::chrono::milliseconds(500));
      ec_r_.clear();
      if (robot_R_.operationState(ec_r_) == OperationState::moving)
        throw std::runtime_error("right arm remains moving after stop request");
    }
    ec_r_.clear();
    robot_R_.setOperateMode(OperateMode::automatic, ec_r_);
    if (ec_r_) throw std::runtime_error("set automatic mode: " + ec_r_.message());
    ec_r_.clear();
    // SDK requires network tolerance to be configured before entering RtCommand.
    robot_R_.setRtNetworkTolerance(20,ec_r_);
    if (ec_r_) {
      RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
        "[RokaeDriver] 右臂不支持当前网络容差设置，继续使用控制器默认值: %s",
        ec_r_.message().c_str());
    }
    ec_r_.clear();
    robot_R_.setMotionControlMode(MotionControlMode::RtCommand, ec_r_);
    if (ec_r_) throw std::runtime_error("set real-time mode: " + ec_r_.message());
    ec_r_.clear();
    robot_R_.setPowerState(true, ec_r_);
    if (ec_r_) throw std::runtime_error("power on: " + ec_r_.message());
    robot_R_.startReceiveRobotState(std::chrono::milliseconds(1), {RtSupportedFields::jointPos_m});
    auto base_R = robot_R_.getRtMotionController().lock();
    rtCon_R = std::dynamic_pointer_cast<RtMotionControlCobot<7>>(base_R);
    if (!rtCon_R) throw std::runtime_error("right real-time controller unavailable");
    right_connected_ = true;
    RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 右臂连接成功: %s", right_ip.c_str());
  } catch (const std::exception &e) {
    right_connected_ = false;
    rtCon_R.reset();
    std::error_code cleanup_ec;
    robot_R_.disconnectFromRobot(cleanup_ec);
    RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 右臂连接失败: %s", e.what());
  }

  try {
    robot_trunk_ = std::make_unique<PCB4Robot>(trunk_ip);
    robot_trunk_->setOperateMode(OperateMode::automatic, ec_t_);
    robot_trunk_->setMotionControlMode(MotionControlMode::NrtCommand, ec_t_);
    robot_trunk_->setPowerState(true, ec_t_);
    trunk_connected_ = true;
    run_trunk_thread_ = true;
    trunk_thread_ = std::thread(&RokaeDriver::trunk_thread_loop, this);
    RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 躯干连接成功: %s", trunk_ip.c_str());
  } catch (const std::exception &e) {
    trunk_connected_ = false;
    run_trunk_thread_ = false;
    robot_trunk_.reset();
    RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 躯干离线，继续运行手臂控制: %s", e.what());
  }

  const bool any_connected = left_connected_ || right_connected_ || trunk_connected_;
  if ((left_connected_ || right_connected_) && !start_arm_control()) {
    RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"),
      "[RokaeDriver] 无法启动安全实时控制循环");
    disconnect();
    return false;
  }
  if (!any_connected)
    RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[RokaeDriver] 没有可用的机器人设备");
  return any_connected;
}

void RokaeDriver::disconnect()
{
  stop_arm_control();
  run_trunk_thread_ = false;
  if(trunk_thread_.joinable()) trunk_thread_.join();

  if (left_connected_) {
    ec_l_.clear();
    robot_L_.setMotionControlMode(MotionControlMode::Idle, ec_l_);
    if (ec_l_) RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
      "[左臂] 切换 Idle 失败: %s", ec_l_.message().c_str());
    ec_l_.clear();
    robot_L_.setPowerState(false, ec_l_);
    robot_L_.disconnectFromRobot(ec_l_);
  }
  if (right_connected_) {
    ec_r_.clear();
    robot_R_.setMotionControlMode(MotionControlMode::Idle, ec_r_);
    if (ec_r_) RCLCPP_WARN(rclcpp::get_logger("RokaeDriver"),
      "[右臂] 切换 Idle 失败: %s", ec_r_.message().c_str());
    ec_r_.clear();
    robot_R_.setPowerState(false, ec_r_);
    robot_R_.disconnectFromRobot(ec_r_);
  }
  if (trunk_connected_ && robot_trunk_) {
    robot_trunk_->setPowerState(false, ec_t_);
    robot_trunk_->disconnectFromRobot(ec_t_);
  }
  left_connected_ = false;
  right_connected_ = false;
  trunk_connected_ = false;
  rtCon_L.reset();
  rtCon_R.reset();
  robot_trunk_.reset();
  RCLCPP_INFO(rclcpp::get_logger("RokaeDriver"),"[RokaeDriver] 断开连接");
}

bool RokaeDriver::start_arm_control()
{
  // Always seed the command from measured joints before starting the SDK loop.
  // This prevents a controller activation from commanding stale zero positions.
  try {
    std::lock_guard<std::mutex> lock(arm_command_mutex_);
    if (left_connected_ && rtCon_L) {
      left_target_ = robot_L_.jointPos(ec_l_);
      if (ec_l_) throw std::runtime_error("read left initial joint state: " + ec_l_.message());
      left_sent_ = left_target_;
      rtCon_L->setControlLoop<JointPosition>([this]() {
        std::array<double, 7> next;
        {
          std::lock_guard<std::mutex> callback_lock(arm_command_mutex_);
          // At 1 kHz, limit target motion to 1 rad/s as a conservative guard.
          constexpr double kMaxStepRad = 0.001;
          for (size_t i = 0; i < next.size(); ++i) {
            const double delta = std::clamp(left_target_[i] - left_sent_[i],
                                            -kMaxStepRad, kMaxStepRad);
            left_sent_[i] += delta;
            next[i] = left_sent_[i];
          }
        }
        return JointPosition(std::vector<double>(next.begin(), next.end()));
      });
      rtCon_L->startMove(RtControllerMode::jointPosition);
      rtCon_L->startLoop(false);
      left_loop_running_ = true;
    }
    if (right_connected_ && rtCon_R) {
      right_target_ = robot_R_.jointPos(ec_r_);
      if (ec_r_) throw std::runtime_error("read right initial joint state: " + ec_r_.message());
      right_sent_ = right_target_;
      rtCon_R->setControlLoop<JointPosition>([this]() {
        std::array<double, 7> next;
        {
          std::lock_guard<std::mutex> callback_lock(arm_command_mutex_);
          constexpr double kMaxStepRad = 0.001;
          for (size_t i = 0; i < next.size(); ++i) {
            const double delta = std::clamp(right_target_[i] - right_sent_[i],
                                            -kMaxStepRad, kMaxStepRad);
            right_sent_[i] += delta;
            next[i] = right_sent_[i];
          }
        }
        return JointPosition(std::vector<double>(next.begin(), next.end()));
      });
      rtCon_R->startMove(RtControllerMode::jointPosition);
      rtCon_R->startLoop(false);
      right_loop_running_ = true;
    }
    return true;
  } catch (const std::exception &e) {
    RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"),
      "[RokaeDriver] 启动实时控制失败: %s", e.what());
    stop_arm_control();
    return false;
  }
}

void RokaeDriver::stop_arm_control() noexcept
{
  // stopLoop() first prevents another callback from issuing a command while
  // stopMove() terminates the controller-side real-time motion session.
  if (left_loop_running_.exchange(false) && rtCon_L) {
    try { rtCon_L->stopLoop(); } catch (const std::exception &e) {
      RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[左臂] 停止实时循环失败: %s", e.what());
    }
    try { rtCon_L->stopMove(); } catch (const std::exception &e) {
      RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[左臂] 停止实时运动失败: %s", e.what());
    }
  }
  if (right_loop_running_.exchange(false) && rtCon_R) {
    try { rtCon_R->stopLoop(); } catch (const std::exception &e) {
      RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[右臂] 停止实时循环失败: %s", e.what());
    }
    try { rtCon_R->stopMove(); } catch (const std::exception &e) {
      RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[右臂] 停止实时运动失败: %s", e.what());
    }
  }
}

void RokaeDriver::read(std::vector<double> &pos)
{
  if (pos.size() < 20) return; // 6+7+7

  if (trunk_connected_ && robot_trunk_) {
    auto trunk_joint = robot_trunk_->BaseRobot::jointPos(ec_t_);
    for (int i=0; i<6; ++i) pos[i] = trunk_joint[i];
  }
  if (left_connected_) {
    auto left_joint = robot_L_.jointPos(ec_l_);
    for (int i=0; i<7; ++i) pos[i+6] = left_joint[i];
  }
  if (right_connected_) {
    auto right_joint = robot_R_.jointPos(ec_r_);
    for (int i=0; i<7; ++i) pos[i+13] = right_joint[i];
  }
  

  //  每 2 秒打印一次
  static auto last_print_time = std::chrono::steady_clock::now();
  auto now = std::chrono::steady_clock::now();
  double elapsed = std::chrono::duration<double>(now - last_print_time).count();

  // if (elapsed >= 1.0) {  // 2秒输出一次
  //   std::cout << "==================== CURRENT JOINT POS ====================" << std::endl;
  //   for(int i=0; i<pos.size(); i++) 
  //     std::cout << pos[i] << " ";
  //   std::cout << std::endl;

  //   last_print_time = now; // 更新时间
  // }

}


void RokaeDriver::write(const std::vector<double> &cmd)
{
    if(cmd.size() < 20) return;
    // Do not call the robot SDK here.  ros2_control calls write() at 100 Hz;
    // the SDK-owned 1 kHz callbacks send the cached, rate-limited targets.
    {
      std::lock_guard<std::mutex> lock(arm_command_mutex_);
      if (left_loop_running_) {
        for (int i = 0; i < 7; ++i) {
          if (std::isfinite(cmd[i + 6])) left_target_[i] = cmd[i + 6];
        }
      }
      if (right_loop_running_) {
        for (int i = 0; i < 7; ++i) {
          if (std::isfinite(cmd[i + 13])) right_target_[i] = cmd[i + 13];
        }
      }
    }
    
    // ------------ 躯干 --------------
    if (!trunk_connected_ || !robot_trunk_) return;
    std::lock_guard<std::mutex> lock(queue_mutex_);
    std::vector<double> trunk_cmd(6);
    for(int i=0; i<6; i++) trunk_cmd[i] = cmd[i];
    if(!trunk_queue_.empty())
    {
        std::queue<std::vector<double>> empty;
        std::swap(trunk_queue_, empty);
    }
    trunk_queue_.push(trunk_cmd);

  // 每 2 秒打印一次
  // static auto last_print_time = std::chrono::steady_clock::now();
  // auto now = std::chrono::steady_clock::now();
  // double elapsed = std::chrono::duration<double>(now - last_print_time).count();

  // if (elapsed >= 1.0) {  // 2秒输出一次
  //   std::cout << "==================== WRITE WRITE WRITE ====================" << std::endl;
    
  //   last_print_time = now; // 更新时间
  // }

}

void RokaeDriver::trunk_thread_loop()
{
  while (run_trunk_thread_) 
  {
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    std::lock_guard<std::mutex> lock(queue_mutex_);
    if (trunk_queue_.empty()) continue;
    auto cmd = trunk_queue_.front();
    trunk_queue_.pop();
    execute_trunk(cmd);
  }
}


void RokaeDriver::execute_trunk(const std::vector<double>& cmd)
{
    if(cmd.size() < 6) return;

    try{
        MoveAbsJCommand move_cmd({cmd[0], cmd[1], cmd[2], cmd[3]});
        move_cmd.target.external.assign({cmd[4], cmd[5]});
        move_cmd.speed = 200;
        std::string traj_id;
        robot_trunk_->moveAppend({move_cmd}, traj_id, ec_t_);

        if(ec_t_)
        {
          RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"),"[躯干] 命令失效: %s", ec_t_.message().c_str());
          return;
        }
        robot_trunk_->moveStart(ec_t_);
        waitForFinish(*robot_trunk_, traj_id);
        // std::cout<< "[躯干] 执行完成" << std::endl;
    }catch (...){
      RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"),"[躯干] 执行异常");
    }
}


void RokaeDriver::waitForFinish(BaseRobot& robot, const std::string& traj_id) 
{
    using namespace rokae::EventInfoKey::MoveExecution;
    error_code ec;
    while (true) 
    {
        auto st = robot.operationState(ec);
        auto info = robot.queryEventInfo(Event::moveExecution, ec);
        auto id = std::any_cast<std::string>(info.at(ID));

        if (st == OperationState::idle || st == OperationState::unknown) 
        {
            if (info.count(Error)) 
            {
                if (auto move_ec = std::any_cast<error_code>(info.at(Error))) 
                {
                  RCLCPP_ERROR(rclcpp::get_logger("RokaeDriver"), "[error] 路径 %s 错误: %s", id.c_str(), move_ec.message().c_str());
                    return;
                }
            }
            if (id == traj_id) 
            {
                if (std::any_cast<bool>(info.at(ReachTarget))) 
                {
                    // std::cout << "[INFO] 路径 " << traj_id << " 已完成" << std::endl;
                }
                return;
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
    }
}
