#pragma once

#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>
#include <geometry_msgs/msg/twist.hpp>
#include <trajectory_msgs/msg/joint_trajectory.hpp>
#include <sensor_msgs/msg/joint_state.hpp>
#include <std_srvs/srv/set_bool.hpp>

#include <vector>
#include <string>
#include <unordered_map>
#include <map>
#include <cmath>
#include "common/joy_state.hpp"


enum class ControlMode
{
    NONE,
    LEFT_ARM,
    RIGHT_ARM,
    CHASSIS,
    TRUNK,
    WHOLE_BODY
};

enum class ControlState
{
    MODE_SELECT,
    JOINT_SELECT,
    PRESET_SELECT,
    CONTROL,
    SAFE_STOP
};

struct Preset
{
    std::vector<double> left_arm;
    std::vector<double> right_arm;
    std::vector<double> trunk;
};

class ControllerManager
{
public:
    ControllerManager(rclcpp::Node::SharedPtr node);
    ~ControllerManager();
    void update(const JoyState &state);

    void stopAllMotion();
    void stopChassis();
    void enterSafeStop();
    void exitSafeStop();
private:
    void applyPreset(const std::string &name);
    void handleModeSelect(const JoyState &state);
    void handleJointSelect(const JoyState &state);
    void handleControl(const JoyState &state);
    bool handleBack(const JoyState &state);
    void handlePresetSelect(const JoyState &state);
    
    void jointStateCallback(const sensor_msgs::msg::JointState::SharedPtr msg);
    void publishTrajectory();
    void publishChassis(const JoyState &state);
    void printAllJointPositions();
    void publishStatus();

    bool enableRemoteControl(bool enable);
    bool enableRemoteOba(bool enable);

private:
    rclcpp::Node::SharedPtr node_;
    rclcpp::Publisher<std_msgs::msg::String>::SharedPtr status_pub_;
    rclcpp::Publisher<trajectory_msgs::msg::JointTrajectory>::SharedPtr traj_pub_;
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr cmd_pub_;
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr chassis_cmd_pub_;
    rclcpp::Subscription<sensor_msgs::msg::JointState>::SharedPtr joint_state_sub_;
    bool joint_state_received_{false};

    ControlState state_ = ControlState::MODE_SELECT;
    ControlMode mode_ = ControlMode::NONE;
    ControlMode pending_mode_ = ControlMode::NONE;

    bool safe_stop_active_{false};
    bool manual_enable_{false};

    int joint_candidate_ = 0;
    int selected_joint_ = 0;

    std::vector<std::string> joint_names_;
    std::vector<double> current_positions_;
    std::unordered_map<std::string, int> joint_index_;
    std::map<std::string, std::pair<double, double>> joint_limits_;
    std::map<std::string, Preset> presets_;
    std::vector<double> joint_real_positions_;
    
    int left_offset_;
    int right_offset_;
    int torso_offset_;
    int left_hand_offset_;
    int right_hand_offset_;

    bool last_start_ = false;
    bool last_back_ = false;
    bool last_home_ = false;
    bool last_a_ = false;
    bool last_x_ = false;
    bool last_y_ = false;
    bool last_b_ = false;
    
    bool preset_running_ = false;
    bool last_stick_active_ = false;
    std::string selected_pose_ = "";  

    bool chassis_connected_ = false;
    const double MAX_LINEAR = 0.2;
    const double MAX_ANGULAR = 0.2;
    
    bool wait_stick_center_ = false;   // 是否等待右摇杆回中


    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr remote_enable_client_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr oba_enable_client_;

    void loadHardcodedData()
    {
        // 关节限位
        joint_limits_["Calf_joint"] = {-1.18, 0.05};
        joint_limits_["Thigh_joint"] = {-3.05, 0.85};
        joint_limits_["Waist_joint"] = {-2.23, 1.53};
        joint_limits_["Chest_joint"] = {-3.14, 1.57};
        joint_limits_["Neck_joint"] = {-3.14, 1.57};
        joint_limits_["Head_joint"] = {-0.78, 0.45};

        joint_limits_["AR5-5_07L_joint_1"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07L_joint_2"] = {-2.00, 2.00};
        joint_limits_["AR5-5_07L_joint_3"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07L_joint_4"] = {-2.00, 2.00};
        joint_limits_["AR5-5_07L_joint_5"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07L_joint_6"] = {-0.95, 0.95};
        joint_limits_["AR5-5_07L_joint_7"] = {-0.95, 0.95};

        joint_limits_["AR5-5_07R_joint_1"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07R_joint_2"] = {-2.00, 2.00};
        joint_limits_["AR5-5_07R_joint_3"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07R_joint_4"] = {-2.00, 2.00};
        joint_limits_["AR5-5_07R_joint_5"] = {-2.87, 2.87};
        joint_limits_["AR5-5_07R_joint_6"] = {-0.95, 0.95};
        joint_limits_["AR5-5_07R_joint_7"] = {-0.95, 0.95};

        // 预设 home
        Preset home;
        home.trunk     = {0.0, -90.0, 0.0, 0.0, 0.0, 0.0};
        home.left_arm  = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
        home.right_arm = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
        presets_["home"] = home;

        // 预设 pack
        Preset pack;
        pack.trunk     = {-65.0, 45.0, -120.0, 0.0, 0.0, 0.0};
        pack.left_arm  = {0.0, 90.0, -90.0, 115.0, 0.0, 0.0, 0.0};
        pack.right_arm = {0.0, 90.0, 90.0, 115.0, 0.0, 0.0, 0.0};
        presets_["pack"] = pack;

        // 预设 wave
        Preset wave;
        wave.trunk     = {0.0, -90.0, 0.0, 0.0, 0.0, 0.0};
        wave.left_arm  = {0.0, 30.0, 0.0, 60.0, 0.0, 0.0, 0.0};
        wave.right_arm  = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
        presets_["wave"] = wave;

        // 预设 photo
        Preset photo;
        photo.trunk     = {0.0, -90.0, 0.0, 0.0, 0.0, 0.0};
        photo.left_arm  = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
        photo.right_arm  = {0.0, 30.0, 0.0, 60.0, 0.0, 0.0, 0.0};
        presets_["photo"] = photo;
    }
};