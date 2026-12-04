#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/env.sh"

# There are only two supported profiles:
# - full_joystick: RobotControl owns the complete joystick path.
# - tcp: TCP owns chassis commands through the StandardRobots SDK.
# A standalone chassis joystick would create a second motion source, so it is
# deliberately disabled in both profiles.
echo "Standalone chassis joystick is disabled; profile=${AMR_CONTROL_PROFILE}"
exit 0
