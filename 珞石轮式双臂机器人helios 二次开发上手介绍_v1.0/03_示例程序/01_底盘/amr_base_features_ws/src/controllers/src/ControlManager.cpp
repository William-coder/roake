#include "controllers/ControlManager.hpp"

#include <iostream>
#include <cmath>
#include <algorithm>
#include <chrono>
#include <thread>
#include <iomanip>

using std::placeholders::_1;

// ================= 构造函数 =================
ControllerManager::ControllerManager(rclcpp::Node::SharedPtr node) : node_(node)
{
    traj_pub_ = node_->create_publisher<trajectory_msgs::msg::JointTrajectory>("/whole_body_controller/joint_trajectory", 10);
    status_pub_ = node_->create_publisher<std_msgs::msg::String>("/robotcontrol/control/status", 10);
    chassis_cmd_pub_ = node_->create_publisher<geometry_msgs::msg::Twist>(
        "/sr_amr_control/remote_control_cmd_vel", 10);
    remote_enable_client_ = node_->create_client<std_srvs::srv::SetBool>(
        "/sr_amr_control/remote_control_enabled");
    oba_enable_client_ = node_->create_client<std_srvs::srv::SetBool>(
        "/sr_amr_control/remote_control_oba_enabled");
    joint_state_sub_ = node_->create_subscription<sensor_msgs::msg::JointState>(
        "/joint_states", 10, std::bind(&ControllerManager::jointStateCallback, this, _1));

   
    joint_names_ = {
        "Calf_joint","Thigh_joint","Waist_joint","Chest_joint","Neck_joint","Head_joint",
        "AR5-5_07L_joint_1","AR5-5_07L_joint_2","AR5-5_07L_joint_3",
        "AR5-5_07L_joint_4","AR5-5_07L_joint_5","AR5-5_07L_joint_6","AR5-5_07L_joint_7",
        "AR5-5_07R_joint_1","AR5-5_07R_joint_2","AR5-5_07R_joint_3",
        "AR5-5_07R_joint_4","AR5-5_07R_joint_5","AR5-5_07R_joint_6","AR5-5_07R_joint_7",
    };

    current_positions_.assign(joint_names_.size(), 0.0);
    joint_real_positions_.assign(joint_names_.size(), 0.0);
    for (size_t i = 0; i < joint_names_.size(); ++i)
        joint_index_[joint_names_[i]] = i;

    left_offset_  = 6;
    right_offset_ = 13;
    torso_offset_ = 0;

    loadHardcodedData();
    RCLCPP_INFO(node_->get_logger(), "ControllerManager 初始化完成");
}

ControllerManager::~ControllerManager()
{
    RCLCPP_WARN(node_->get_logger(), "ControllerManager shutdown");

    stopAllMotion();
    if(chassis_connected_)
    {
        enableRemoteOba(true);
        enableRemoteControl(false);
        chassis_connected_=false;
        RCLCPP_WARN(node_->get_logger(), "底盘遥控已自动关闭");
    }
}

void ControllerManager::stopChassis()
{
    geometry_msgs::msg::Twist stop_cmd;
    stop_cmd.linear.x = 0.0;
    stop_cmd.linear.y = 0.0;
    stop_cmd.angular.z = 0.0;
    for(int i=0; i<3; i++)
    {
        chassis_cmd_pub_->publish(stop_cmd);
        rclcpp::sleep_for(std::chrono::milliseconds(20));
    }
    if(chassis_connected_)
    {
        enableRemoteControl(false);
        enableRemoteOba(true);
        chassis_connected_ = false;
        //wait_stick_center_ = false;
        RCLCPP_WARN(node_->get_logger(),"底盘遥控已关闭");
    }
    RCLCPP_WARN(node_->get_logger(),"底盘停止指令已发送");
}

void ControllerManager::stopAllMotion()
{
    stopChassis();

    if(!joint_state_received_) return;
    trajectory_msgs::msg::JointTrajectory traj;
    traj.joint_names = joint_names_;
    trajectory_msgs::msg::JointTrajectoryPoint pt;
    pt.positions = current_positions_;
    
    pt.time_from_start = rclcpp::Duration::from_seconds(0.1);
    traj.points.push_back(pt);
    traj_pub_->publish(traj);
    RCLCPP_WARN(node_->get_logger(),"机械臂停止轨迹已发送");
}

void ControllerManager::enterSafeStop()
{
    if(safe_stop_active_) return;

    safe_stop_active_ = true;
    manual_enable_ = false;
    state_ = ControlState::SAFE_STOP;
    RCLCPP_ERROR(node_->get_logger(),"SAFE STOP");
    stopAllMotion();
}

void ControllerManager::exitSafeStop()
{
    safe_stop_active_ = false;
    state_ = ControlState::MODE_SELECT;
    mode_ = ControlMode::NONE;
    manual_enable_ = true;
    RCLCPP_INFO(node_->get_logger(),"SAFE STOP 已解除");
}

//  joint_states 回调 
void ControllerManager::jointStateCallback(const sensor_msgs::msg::JointState::SharedPtr msg)
{
    for (size_t i = 0; i < msg->name.size(); ++i)
    {
        if (joint_index_.count(msg->name[i]))
        {
            int idx = joint_index_[msg->name[i]];
            if (!joint_state_received_) 
                current_positions_[idx] = msg->position[i];
            joint_real_positions_[idx] = msg->position[i]; // 实时更新
        }
    }
    if (!joint_state_received_) 
    {
        joint_real_positions_ = current_positions_;
        joint_state_received_ = true;
        RCLCPP_INFO(node_->get_logger(), "已同步真实关节角度");
    }
}

// 打印所有关节：目标角度 ↔ 实际角度
void ControllerManager::printAllJointPositions()
{
    RCLCPP_INFO(node_->get_logger(), "======================================");
    RCLCPP_INFO(node_->get_logger(), "         【关节控制指令反馈】");
    RCLCPP_INFO(node_->get_logger(), "   关节名称            目标(°)    实际(°)");
    RCLCPP_INFO(node_->get_logger(), "--------------------------------------");

    for (size_t i = 0; i < joint_names_.size(); ++i)
    {
        double target_deg = current_positions_[i] * 180.0 / M_PI;
        double real_deg = joint_real_positions_[i] * 180.0 / M_PI;
        RCLCPP_INFO(node_->get_logger(), "%-20s %8.1f   %8.1f",joint_names_[i].c_str(), target_deg, real_deg);
    }
    RCLCPP_INFO(node_->get_logger(), "======================================\n");
}

//  主循环 
void ControllerManager::update(const JoyState &state)
{
    if(safe_stop_active_)
    {
        if(state.home && !last_home_) exitSafeStop();
        last_home_ = state.home;
        return; 
    }
    handleBack(state);
    switch (state_)
    {
        case ControlState::MODE_SELECT:
            handleModeSelect(state);
            break;
        case ControlState::JOINT_SELECT:
            handleJointSelect(state);
            break;
        case ControlState::PRESET_SELECT:
            handlePresetSelect(state);
            break;
        case ControlState::CONTROL:
            handleControl(state);
            break;
    }
    publishStatus();

    last_start_ = state.start;
    last_back_  = state.back;
    last_home_  = state.home;
    last_a_     = state.A;
    last_x_     = state.X;
    last_y_     = state.Y;
    last_b_     = state.B;
}

// 模式选择
void ControllerManager::handleModeSelect(const JoyState &state)
{
    if (state.LR > 0.7)
        pending_mode_ = ControlMode::LEFT_ARM;
    else if (state.LR < -0.7)
        pending_mode_ = ControlMode::RIGHT_ARM;
    else if (state.UD < -0.7)
        pending_mode_ = ControlMode::CHASSIS;
    else if (state.UD > 0.7)
        pending_mode_ = ControlMode::TRUNK;
    else if (state.LB && state.RB)
        pending_mode_ = ControlMode::WHOLE_BODY;

    if (state.start && !last_start_)
    {
        mode_ = pending_mode_;
        if (mode_ == ControlMode::CHASSIS)
            state_ = ControlState::CONTROL;
        else if(mode_ == ControlMode::WHOLE_BODY)
        {
            state_ = ControlState::PRESET_SELECT;
            selected_pose_.clear();
            RCLCPP_INFO(node_->get_logger(), "进入 PRESET_SELECT");
            RCLCPP_INFO(node_->get_logger(), "B=HOME X=PACK Y=WAVE A=PHOTO");
        }
        else
            state_ = ControlState::JOINT_SELECT;

        joint_candidate_ = 0;
        selected_joint_  = 0;
        RCLCPP_INFO(node_->get_logger(), "模式已确认 mode = %d", static_cast<int>(mode_));
    }
}

void ControllerManager::handlePresetSelect(const JoyState &state)
{
   // 选择预设
    if(state.B && !last_b_) selected_pose_ = "home";
    else if(state.X && !last_x_) selected_pose_ = "pack";
    else if(state.Y && !last_y_) selected_pose_ = "wave";
    else if(state.A && !last_a_) selected_pose_ = "photo";
    // start开始运动
    if(state.start && !last_start_)
    {
        if(selected_pose_.empty())
        {
            RCLCPP_WARN(node_->get_logger(),"未选择预设");
            return;
        }
        applyPreset(selected_pose_);
        publishTrajectory();
        preset_running_ = true;
        state_ = ControlState::CONTROL;
        RCLCPP_INFO(node_->get_logger(), "开始执行预设: %s", selected_pose_.c_str());
    }
}

//  关节选择 
void ControllerManager::handleJointSelect(const JoyState &state)
{
    bool trigger = false;
    if (mode_ == ControlMode::LEFT_ARM  && state.X && !last_x_) trigger = true;
    if (mode_ == ControlMode::RIGHT_ARM && state.B && !last_b_) trigger = true;
    if (mode_ == ControlMode::TRUNK   && state.Y && !last_y_) trigger = true;

    if (trigger)
    {
        int max_joint = (mode_ == ControlMode::TRUNK) ? 6 : 7;
        joint_candidate_ = joint_candidate_ % max_joint;
        selected_joint_ = joint_candidate_;
        joint_candidate_ += 1;
        RCLCPP_INFO(node_->get_logger(), "已选择关节：%d", selected_joint_ + 1);
    }

    if (state.start && !last_start_)
    {
        state_ = ControlState::CONTROL;
        RCLCPP_INFO(node_->get_logger(), "进入控制模式");
    }
}

void ControllerManager::handleControl(const JoyState &state)
{
    // 防止未同步就控制
    if (!joint_state_received_)
    {
        RCLCPP_WARN_THROTTLE(node_->get_logger(), *node_->get_clock(), 2000, " 等待 joint_states...");
        return;
    }

    if (mode_ == ControlMode::CHASSIS)
    {
        RCLCPP_DEBUG(node_->get_logger(),"开始底盘模式控制");
        if(!chassis_connected_)
        {
            if (!enableRemoteControl(true)) 
            {
                RCLCPP_ERROR(node_->get_logger(), "开启遥控失败");
                mode_ = ControlMode::NONE;
                state_ = ControlState::MODE_SELECT;
                return; 
            }
            if (!enableRemoteOba(false)) 
            {
                RCLCPP_WARN(node_->get_logger(), "关闭避障失败");
                mode_ = ControlMode::NONE;
                state_ = ControlState::MODE_SELECT;
                return; 
            }
            chassis_connected_ = true;
            wait_stick_center_ = true;
            RCLCPP_INFO(node_->get_logger(), " 进入底盘控制模式（遥控开，避障关）");
        }   
        publishChassis(state);
        return;
    }
    else if(mode_ == ControlMode::WHOLE_BODY)
        return;

    else
    {
        double v = state.left_stick_UD;
        bool active = std::fabs(v) > 0.8;

        if (active && !last_stick_active_)
        {
            double step = 5.0 * M_PI / 180.0;
            int idx = 0;

            if (mode_ == ControlMode::LEFT_ARM)
                idx = left_offset_ + selected_joint_;
            else if (mode_ == ControlMode::RIGHT_ARM)
                idx = right_offset_ + selected_joint_;
            else if(mode_ == ControlMode::TRUNK)
                idx = torso_offset_ + selected_joint_;

            current_positions_[idx] += (v > 0 ? step : -step);

            std::string name = joint_names_[idx];
            if (joint_limits_.count(name))
            {
                auto lim = joint_limits_[name];
                current_positions_[idx] = std::max(lim.first, std::min(lim.second, current_positions_[idx]));
            }
            publishTrajectory();
            printAllJointPositions();
        }
        last_stick_active_ = active;
    }
}

// BACK
bool ControllerManager::handleBack(const JoyState &state)
{
    if(state.back && !last_back_)
    {
        if(state_ == ControlState::CONTROL)
        {
            if(mode_ == ControlMode::CHASSIS)
            {
                stopChassis();
                enableRemoteOba(true);
                enableRemoteControl(false);
                chassis_connected_ = false;
                wait_stick_center_ = false;
                state_ = ControlState::MODE_SELECT;
                mode_ = ControlMode::NONE;
                RCLCPP_INFO(node_->get_logger(),"退出底盘模式");
            }
            else if(mode_ == ControlMode::WHOLE_BODY)
            {
                preset_running_ = false;
                state_ = ControlState::PRESET_SELECT;
                RCLCPP_INFO(node_->get_logger(),"返回 PRESET_SELECT");
            }
            else
            {
                state_ = ControlState::JOINT_SELECT;
                joint_candidate_ = 0;
                selected_joint_ = 0;
                RCLCPP_INFO(node_->get_logger(),"返回 JOINT_SELECT");
            }
        }
        else if(state_ == ControlState::PRESET_SELECT)
        {
            state_ = ControlState::MODE_SELECT;
            mode_ = ControlMode::NONE;
            selected_pose_.clear();
            RCLCPP_INFO(node_->get_logger(),"退出 WHOLE_BODY 模式");
        }
        else if(state_ == ControlState::JOINT_SELECT)
        {
            state_ = ControlState::MODE_SELECT;
            mode_ = ControlMode::NONE;
            RCLCPP_INFO(node_->get_logger(),"返回 MODE_SELECT");
        }
        return true;
    }
    return false;
}

// 轨迹发布
void ControllerManager::publishTrajectory()
{
    if (!joint_state_received_) return; 
    trajectory_msgs::msg::JointTrajectory traj;
    traj.joint_names = joint_names_;

    trajectory_msgs::msg::JointTrajectoryPoint pt;
    pt.positions = current_positions_;
    pt.time_from_start = rclcpp::Duration::from_seconds(0.5);

    traj.points.push_back(pt);
    traj_pub_->publish(traj);
    RCLCPP_DEBUG(node_->get_logger(), "轨迹已发布");
}

// 底盘
void ControllerManager::publishChassis(const JoyState &state)
{
    if (!chassis_connected_)
        return;

    // 等待右摇杆回中
    if (wait_stick_center_)
    {
        double ud = state.right_stick_UD;
        double lr = state.right_stick_LR;

        if (std::fabs(ud) < 0.1 && std::fabs(lr) < 0.1)
        {
            wait_stick_center_ = false;
            RCLCPP_INFO(node_->get_logger(), "右摇杆已回中，允许控制底盘");
        }
        else
        {
            // 等待期间持续发送停止指令
            geometry_msgs::msg::Twist stop_cmd;
            chassis_cmd_pub_->publish(stop_cmd);
            RCLCPP_WARN_THROTTLE(node_->get_logger(), *node_->get_clock(), 1000, "等待右摇杆回中... UD=%.2f LR=%.2f", ud, lr);
            return;
        }
    }

    // 正常控制
    double linear = state.right_stick_UD;
    double angular = state.right_stick_LR;

    // // 摇杆死区
    // if (std::fabs(linear) < 0.1)
    //     linear = 0.0;

    // if (std::fabs(angular) < 0.1)
    //     angular = 0.0;

    RCLCPP_DEBUG(node_->get_logger(), "摇杆输入 linear=%.3f angular=%.3f", linear, angular);

    geometry_msgs::msg::Twist cmd;
    cmd.linear.x = linear * MAX_LINEAR;
    cmd.linear.y = 0.0;
    cmd.angular.z = angular * MAX_ANGULAR;

    RCLCPP_DEBUG(node_->get_logger(), "底盘速度 linear=%.3f angular=%.3f", cmd.linear.x, cmd.angular.z);
    chassis_cmd_pub_->publish(cmd);
}


// 应用预设
void ControllerManager::applyPreset(const std::string &name)
{
    if (!presets_.count(name))
    {
        RCLCPP_ERROR(node_->get_logger(),"预设不存在： %s", name.c_str());
        return;
    }
    const auto &p = presets_[name];
    for (size_t i = 0; i < p.left_arm.size() && i < 7; i++)
    {
        int idx = left_offset_ + i;
        current_positions_[idx] = p.left_arm[i] * M_PI / 180.0;
    }
    for (size_t i = 0; i < p.right_arm.size() && i < 7; i++)
    {
        int idx = right_offset_ + i;
        current_positions_[idx] = p.right_arm[i] * M_PI / 180.0;
    }
    for (size_t i = 0; i < p.trunk.size() && i < 6; i++)
    {
        int idx = torso_offset_ + i;
        current_positions_[idx] = p.trunk[i] * M_PI / 180.0;
    }
    RCLCPP_INFO(node_->get_logger(),"应用预设动作：%s",name.c_str());
    printAllJointPositions();
}


bool ControllerManager::enableRemoteControl(bool enable)
{
    if (!remote_enable_client_->wait_for_service(std::chrono::seconds(2)))
    {
        RCLCPP_ERROR(node_->get_logger(), "遥控服务未上线");
        return false;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enable;
    remote_enable_client_->async_send_request(req);
    RCLCPP_INFO(node_->get_logger(), "遥控模式请求已发送: %s", enable ? "开启" : "关闭");
    return true;
}

bool ControllerManager::enableRemoteOba(bool enable)
{
    if (!oba_enable_client_->wait_for_service(std::chrono::seconds(2)))
    {
        RCLCPP_ERROR(node_->get_logger(), "避障服务未上线");
        return false;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enable;
    oba_enable_client_->async_send_request(req);
    RCLCPP_INFO(node_->get_logger(), "避障模式请求已发送: %s", enable ? "开启" : "关闭");
    return true;
}

void ControllerManager::publishStatus()
{
    std_msgs::msg::String msg;
    msg.data="Mode="+std::to_string((int)mode_)+" State="+std::to_string((int)state_)+" Joint="+std::to_string(selected_joint_);
    status_pub_->publish(msg);
}
