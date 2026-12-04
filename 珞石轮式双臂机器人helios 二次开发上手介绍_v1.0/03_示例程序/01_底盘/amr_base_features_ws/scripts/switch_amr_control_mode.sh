#!/usr/bin/env bash
set -euo pipefail

# Switch the AMR control profile without changing boot-enable state.
# 1 = full joystick (xCore SDK arm/torso control)
# 2 = TCP (TCP controls chassis through the AMR SDK and arms through Modbus)

if [[ $# -ne 1 || ("$1" != "1" && "$1" != "2") ]]; then
  echo "用法: sudo $0 1|2" >&2
  echo "  1  full_joystick  手柄控制机械臂/躯干" >&2
  echo "  2  tcp            TCP 控制底盘，Modbus 控制机械臂/躯干" >&2
  exit 2
fi

CONFIG_FILE="/etc/amr_base_features.env"
if [[ ! -f "$CONFIG_FILE" ]]; then
  echo "找不到配置文件: $CONFIG_FILE" >&2
  exit 1
fi

if [[ "$1" == "1" ]]; then
  PROFILE="full_joystick"
  PROFILE_LABEL="手柄 full_joystick"
else
  PROFILE="tcp"
  PROFILE_LABEL="TCP/Modbus tcp"
fi

echo "即将切换到: $PROFILE_LABEL"
echo "先停止 AMR 控制服务，避免两种控制通道同时操作..."
sudo systemctl stop \
  amr-base.target \
  amr-robot-control.service \
  amr-modbus-bridge.service \
  amr-joy-control.service \
  amr-control.service \
  amr-battery-alert.service

BACKUP_FILE="${CONFIG_FILE}.before-mode-switch-$(date +%Y%m%d-%H%M%S)"
sudo cp -a "$CONFIG_FILE" "$BACKUP_FILE"

if sudo grep -q '^AMR_CONTROL_PROFILE=' "$CONFIG_FILE"; then
  sudo sed -i "s/^AMR_CONTROL_PROFILE=.*/AMR_CONTROL_PROFILE=${PROFILE}/" "$CONFIG_FILE"
else
  printf 'AMR_CONTROL_PROFILE=%s\n' "$PROFILE" | sudo tee -a "$CONFIG_FILE" >/dev/null
fi

echo "已写入 AMR_CONTROL_PROFILE=${PROFILE}"
echo "配置备份: ${BACKUP_FILE}"
echo "启动 AMR 服务..."
sudo systemctl start amr-base.target

sleep 2
echo
echo "当前服务状态:"
systemctl is-active \
  amr-base.target \
  amr-robot-control.service \
  amr-modbus-bridge.service \
  amr-joy-control.service \
  amr-control.service \
  amr-battery-alert.service || true

echo
echo "当前模式:"
sudo grep '^AMR_CONTROL_PROFILE=' "$CONFIG_FILE"
