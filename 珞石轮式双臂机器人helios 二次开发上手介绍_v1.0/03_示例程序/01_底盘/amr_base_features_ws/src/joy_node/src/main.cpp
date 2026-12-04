#include "rclcpp/rclcpp.hpp"
#include "joy_node/joy_node.hpp"

int main(int argc, char **argv)
{
    rclcpp::init(argc, argv);

    auto node = std::make_shared<JoyNode>();
    node->init();

    rclcpp::spin(node);

    rclcpp::shutdown();
    return 0;
}