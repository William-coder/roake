#include "joy_node/joy_mapper.hpp"
#include <cmath>
#include <rclcpp/rclcpp.hpp>
#include <iostream>

JoyMapper::JoyMapper(double deadzone) : deadzone_(deadzone)
{
    
}

void JoyMapper::setAxesMap(const std::unordered_map<std::string, int> &map)
{
    axes_map_ = map;
}

void JoyMapper::setButtonsMap(const std::unordered_map<std::string, int> &map)
{
    buttons_map_ = map;
}

double JoyMapper::apply_deadzone(double v)
{
    if(std::isnan(v))  
    {
        RCLCPP_ERROR(rclcpp::get_logger("JoyMapper"),"[JoyMapper] axis is nan");
        return 0.0;
    }
    if(std::isinf(v))  
    {
        RCLCPP_ERROR(rclcpp::get_logger("JoyMapper"),"[JoyMapper] axis is inf");
        return 0.0;
    }
    // if(std::fabs(v) > 0.85) return 0.0;
    if(std::fabs(v) < deadzone_) return 0.0;

    return v;
}

JoyState JoyMapper::map(const sensor_msgs::msg::Joy &msg)
{
    JoyState state;
    auto safe_axis = [&](const std::string &key)
    {
        auto it = axes_map_.find(key);
        if(it == axes_map_.end())
        {
            RCLCPP_ERROR(rclcpp::get_logger("JoyMapper"),"[JoyMapper] axis key not found");
            return 0.0;
        }
        int idx = it->second;
        if(idx < 0 || idx >= static_cast<int>(msg.axes.size()))
        {
            RCLCPP_WARN(rclcpp::get_logger("JoyMapper"), "[JoyMapper] axis index out of range: %s idx=%d size=%d", key.c_str(), idx, (int)msg.axes.size());
            return 0.0;
        }
        return apply_deadzone(msg.axes[idx]);
    };

    auto safe_btn = [&](const std::string &key)
    {
        auto it = buttons_map_.find(key);
        if(it == buttons_map_.end())
        {
            RCLCPP_ERROR(rclcpp::get_logger("JoyMapper"), "[JoyMapper] button key not found %s", key.c_str());
            return false;
        }
        int idx = it->second;
        if(idx < 0 || idx >= static_cast<int>(msg.buttons.size()))
        {
            RCLCPP_WARN(rclcpp::get_logger("JoyMapper"), "[JoyMapper] button index out of range: %s idx=%d size=%d", key.c_str(), idx, (int)msg.buttons.size());
            return false;
        }
        return msg.buttons[idx] == 1;
    };

    state.left_stick_LR = safe_axis("left_stick_LR");
    state.left_stick_UD = safe_axis("left_stick_UD");
    state.right_stick_LR = safe_axis("right_stick_LR");
    state.right_stick_UD = safe_axis("right_stick_UD");
    state.RT = safe_axis("RT");
    state.LT = safe_axis("LT");
    state.LR = safe_axis("LR");
    state.UD = safe_axis("UD");

    state.A = safe_btn("A");
    state.B = safe_btn("B");
    state.X = safe_btn("X");
    state.Y = safe_btn("Y");
    state.LB = safe_btn("LB");
    state.RB = safe_btn("RB");
    state.start = safe_btn("start");
    state.back = safe_btn("back");
    state.home = safe_btn("home");
    state.left_stick = safe_btn("left_stick");
    state.right_stick = safe_btn("right_stick");

    return state;
}
