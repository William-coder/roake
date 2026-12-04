#!/usr/bin/env bash
set -euo pipefail
systemctl --no-pager --full status \
  amr-control.service \
  amr-battery-alert.service \
  amr-joy-control.service \
  amr-robot-control.service \
  amr-modbus-bridge.service || true
