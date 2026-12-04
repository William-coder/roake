#pragma once

#include <sensor_msgs/msg/joy.hpp>
#include <unordered_map>
#include "common/joy_state.hpp"

class JoyMapper
{
public:
    JoyMapper(double deadzone);
    JoyState map(const sensor_msgs::msg::Joy &msg);

private:
    double apply_deadzone(double v);
    double deadzone_;

    std::unordered_map<std::string, int> axes_map_;
    std::unordered_map<std::string, int> buttons_map_;

public:
    void setAxesMap(const std::unordered_map<std::string, int> &map);
    void setButtonsMap(const std::unordered_map<std::string, int> &map);
};