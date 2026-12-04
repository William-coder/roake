#pragma once

struct JoyState
{
    double left_stick_LR{0.0};
    double left_stick_UD{0.0};
    double right_stick_LR{0.0};
    double right_stick_UD{0.0};
    double RT{0.0};
    double LT{0.0};
    double LR{0.0};
    double UD{0.0};

    bool A{false};
    bool B{false};
    bool X{false};
    bool Y{false};
    bool LB{false};
    bool RB{false};
    bool start{false};
    bool back{false};
    bool home{false};
    bool left_stick{false};
    bool right_stick{false};
};