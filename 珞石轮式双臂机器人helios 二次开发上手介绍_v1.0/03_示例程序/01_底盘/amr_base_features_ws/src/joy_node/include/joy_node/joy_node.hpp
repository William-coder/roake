#pragma once

#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/joy.hpp>

#include <array>

#include "joy_mapper.hpp"
#include "controllers/ControlManager.hpp"


class JoyNode : public rclcpp::Node
{
public:
    JoyNode();

    void init();
private:
    void callback(const sensor_msgs::msg::Joy::SharedPtr msg);
    void watchdogTimer();
    void triggerSafeStop();

private:
    rclcpp::Subscription<sensor_msgs::msg::Joy>::SharedPtr sub_;
    rclcpp::TimerBase::SharedPtr watchdog_timer_;

    JoyMapper mapper_;
    std::shared_ptr<ControllerManager> control_;

    bool joystick_connected_{false};
    bool device_exist_{false};
    bool safe_stop_triggered_{false};
    bool input_ready_{false};
    int centered_samples_{0};
    std::array<float, 4> stick_neutral_{{0.0F, 0.0F, 0.0F, 0.0F}};
    rclcpp::Time last_joy_time_;

    std::string joystick_device_{"/dev/input/js0"};

};
