#include "rokae_hardware/rokae_system.hpp"
#include <pluginlib/class_list_macros.hpp>

namespace rokae_hardware
{

hardware_interface::CallbackReturn RokaeSystem::on_init(const hardware_interface::HardwareInfo & info)
{
    if (hardware_interface::SystemInterface::on_init(info) != hardware_interface::CallbackReturn::SUCCESS)
    {
        return hardware_interface::CallbackReturn::ERROR;
    }

    num_joints_ = info.joints.size();
    hw_cmd_.resize(num_joints_, 0.0);
    hw_pos_.resize(num_joints_, 0.0);

    for (const auto & joint : info.joints)
        joint_names_.push_back(joint.name);
    driver_ = std::make_shared<RokaeDriver>();

    RCLCPP_INFO(rclcpp::get_logger("RokaeSystem"), "Initialized with %ld joints", num_joints_);
    return hardware_interface::CallbackReturn::SUCCESS;
}

std::vector<hardware_interface::StateInterface> RokaeSystem::export_state_interfaces()
{
    std::vector<hardware_interface::StateInterface> state_interfaces;
    for (size_t i = 0; i < num_joints_; ++i)
        state_interfaces.emplace_back(joint_names_[i], "position", &hw_pos_[i]);
    return state_interfaces;
}

std::vector<hardware_interface::CommandInterface> RokaeSystem::export_command_interfaces()
{
    std::vector<hardware_interface::CommandInterface> command_interfaces;
    for (size_t i = 0; i < num_joints_; ++i)
        command_interfaces.emplace_back(joint_names_[i], "position", &hw_cmd_[i]);
    return command_interfaces;
}

hardware_interface::CallbackReturn RokaeSystem::on_activate(const rclcpp_lifecycle::State &)
{
  bool ok = driver_->connect();
  if (!ok) 
  {
    RCLCPP_ERROR(rclcpp::get_logger("RokaeSystem"), "机器人连接失败 ");
    return hardware_interface::CallbackReturn::ERROR;
  }
  driver_->read(hw_pos_);
  hw_cmd_ = hw_pos_;

  RCLCPP_INFO(rclcpp::get_logger("RokaeSystem"), "硬件已激活 ");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn RokaeSystem::on_deactivate(const rclcpp_lifecycle::State &)
{
  driver_->disconnect();
  RCLCPP_INFO(rclcpp::get_logger("RokaeSystem"), "硬件已关闭 ");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::return_type RokaeSystem::read(const rclcpp::Time &, const rclcpp::Duration &)
{
  driver_->read(hw_pos_);
  return hardware_interface::return_type::OK;
}

hardware_interface::return_type RokaeSystem::write(const rclcpp::Time &, const rclcpp::Duration &)
{
  driver_->write(hw_cmd_);
  return hardware_interface::return_type::OK;
}

} // namespace rokae_hardware

PLUGINLIB_EXPORT_CLASS(rokae_hardware::RokaeSystem, hardware_interface::SystemInterface)