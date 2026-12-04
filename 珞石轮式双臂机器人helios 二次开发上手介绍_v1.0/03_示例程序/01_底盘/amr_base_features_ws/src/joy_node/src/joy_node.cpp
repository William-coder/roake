#include "joy_node/joy_node.hpp"
#include <algorithm>
#include <cmath>
#include <unistd.h>

using namespace std::chrono_literals;

JoyNode::JoyNode() : Node("joy_node"), mapper_(0.1)
{
    // axes map
    std::unordered_map<std::string, int> axes_map = {
        {"left_stick_LR", 0},
        {"left_stick_UD", 1},
        {"right_stick_LR", 2},
        {"right_stick_UD", 3},
        {"RT", 4},
        {"LT", 5},
        {"LR", 6},
        {"UD", 7}
    };

    std::unordered_map<std::string, int> buttons_map = {
        {"A", 0},
        {"B", 1},
        {"X", 3},
        {"Y", 4},
        {"LB", 6},
        {"RB", 7},
        {"start", 11},
        {"back", 10},
        {"home", 12},
        {"left_stick", 13},
        {"right_stick", 14}
    };

    mapper_.setAxesMap(axes_map);
    mapper_.setButtonsMap(buttons_map);

    control_ = nullptr;
    sub_ = this->create_subscription<sensor_msgs::msg::Joy>("/joy", 10,
        std::bind(&JoyNode::callback, this, std::placeholders::_1));

    watchdog_timer_ = this->create_wall_timer(500ms, std::bind(&JoyNode::watchdogTimer, this));
    RCLCPP_INFO(this->get_logger(), "JoyNode started");
}

void JoyNode::init()
{
    control_ = std::make_shared<ControllerManager>(shared_from_this());
    JoyState zero_state;
    control_->update(zero_state);
    last_joy_time_ = this->now();
}


void JoyNode::callback(const sensor_msgs::msg::Joy::SharedPtr msg)
{
    last_joy_time_ = this->now();

    // This controller is usable only in its BFM layout: 8 axes including
    // Hat0X/Hat0Y and at least 15 mapped buttons.  During mode switches it
    // briefly reports a 6-axis layout; never interpret that transient layout
    // as commands.
    if(msg->axes.size() < 8 || msg->buttons.size() < 15)
    {
        RCLCPP_ERROR_THROTTLE(
            this->get_logger(), *this->get_clock(), 2000,
            "Unsupported joystick layout: axes=%zu buttons=%zu; expected at least 8/15",
            msg->axes.size(), msg->buttons.size());
        joystick_connected_ = false;
        input_ready_ = false;
        centered_samples_ = 0;
        stick_neutral_.fill(0.0F);
        triggerSafeStop();
        return;
    }

    if(!joystick_connected_)
    {
        joystick_connected_ = true;
        RCLCPP_WARN(this->get_logger(), "JoyStick connected");
        safe_stop_triggered_ = false;
        input_ready_ = false;
        centered_samples_ = 0;
        stick_neutral_.fill(0.0F);
        if(control_) control_->enterSafeStop();
    }

    // A BFM receiver can report a stable +/-1 neutral value for the right
    // stick after reconnecting.  Learn the neutral value only while the left
    // stick is centered and the right-stick axes are either centered or at a
    // stable endpoint.  This keeps the normal (zero-neutral) behavior while
    // preventing a false "stick not centered" lockout.
    const auto is_neutral_candidate = [](float value)
    {
        return std::fabs(value) < 0.20 || std::fabs(std::fabs(value) - 1.0F) < 0.20;
    };
    const bool sticks_centered =
        std::fabs(msg->axes[0]) < 0.20 && std::fabs(msg->axes[1]) < 0.20 &&
        is_neutral_candidate(msg->axes[2]) && is_neutral_candidate(msg->axes[3]);
    if(!input_ready_)
    {
        centered_samples_ = sticks_centered ? centered_samples_ + 1 : 0;
        if(centered_samples_ < 5) return;
        for(size_t i = 0; i < stick_neutral_.size(); ++i)
            stick_neutral_[i] = msg->axes[i];
        input_ready_ = true;
        if(control_) control_->exitSafeStop();
        RCLCPP_INFO(this->get_logger(),
            "Joystick layout valid; neutral calibrated [%.2f, %.2f, %.2f, %.2f]; control enabled",
            stick_neutral_[0], stick_neutral_[1], stick_neutral_[2], stick_neutral_[3]);
    }

    auto safe_axis_stick = [](float v)
    {
        if(!std::isfinite(v)) return 0.0f;
        if(std::fabs(v) < 0.15) return 0.0f;
        return v;
    };

    auto safe_axis_normal = [](float v)
    {
        if(std::isnan(v)) return 0.0f;
        if(std::fabs(v) < 0.15) return 0.0f;
        return v;
    };
   
    sensor_msgs::msg::Joy safe_msg = *msg;
    // axis[0~3]：左右摇杆。将启动时校准出的中性值转换为 0；对于
    // endpoint-neutral BFM 轴，偏离中性值的输入限制在标准 [-1, 1] 区间。
    const auto normalize_stick = [](float value, float neutral)
    {
        if(std::fabs(value - neutral) < 0.15F) return 0.0F;
        if(std::fabs(neutral) > 0.85F)
            return std::clamp(value - neutral, -1.0F, 1.0F);
        return value;
    };
    for(size_t i = 0; i < safe_msg.axes.size(); ++i)
    {
        if(i <= 3)
            safe_msg.axes[i] = safe_axis_stick(normalize_stick(safe_msg.axes[i], stick_neutral_[i]));
        else
            safe_msg.axes[i] = safe_axis_normal(safe_msg.axes[i]);
    }
    JoyState state = mapper_.map(safe_msg);
    if(control_) control_->update(state);
}

void JoyNode::watchdogTimer() 
{
    // 检查设备是否存在 
    bool exist = (access(joystick_device_.c_str(), F_OK) == 0);
    // 设备插入
    if(exist && !device_exist_) 
    { 
        device_exist_ = true; 
        RCLCPP_INFO( this->get_logger(), "Joystick device detected: %s", joystick_device_.c_str()); 
    } 
    // 设备丢失 
    if(!exist && device_exist_) 
    { 
        device_exist_ = false; 
        joystick_connected_ = false; 
        input_ready_ = false;
        centered_samples_ = 0;
        stick_neutral_.fill(0.0F);
        RCLCPP_ERROR( this->get_logger(), "Joystick device lost!"); 
        triggerSafeStop(); return; 
    } 
    // topic timeout 
    auto now = this->now(); 
    double dt = (now - last_joy_time_).seconds(); 
    if(dt > 1.0) 
    { 
        if(joystick_connected_) 
        { 
            joystick_connected_ = false; 
            input_ready_ = false;
            centered_samples_ = 0;
            stick_neutral_.fill(0.0F);
            RCLCPP_ERROR( this->get_logger(), "Joystick communication timeout"); 
            triggerSafeStop(); 
        }
    }
} 

void JoyNode::triggerSafeStop() 
{ 
    // 防止重复触发 
    if(safe_stop_triggered_) 
    { 
        return; 
    } 
    safe_stop_triggered_ = true; 
    RCLCPP_ERROR( this->get_logger(), "===== SAFE STOP ====="); 
    // 发布零控制 
    JoyState zero_state; 
    if(control_) 
    { 
        control_->update(zero_state);
        control_->enterSafeStop(); 
    } 
}
