#!/usr/bin/env bash
set -euo pipefail

sudo systemctl disable --now amr-base.target 2>/dev/null || true
for unit in \
  amr-base.target \
  amr-control.service \
  amr-battery-alert.service \
  amr-joy-control.service \
  amr-robot-control.service \
  amr-modbus-bridge.service
do
  sudo rm -f "/etc/systemd/system/${unit}"
done
sudo systemctl daemon-reload
echo "AMR systemd units removed. /etc/amr_base_features.env was preserved."
