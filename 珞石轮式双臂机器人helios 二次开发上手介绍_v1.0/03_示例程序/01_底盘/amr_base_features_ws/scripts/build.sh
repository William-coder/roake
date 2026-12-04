#!/usr/bin/env bash
# Some ROS Humble setup scripts read optional variables before initializing
# them, so load that environment before enabling nounset mode.
set -eo pipefail
WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/humble/setup.bash
set -u
cd "${WORKSPACE_DIR}"
colcon build --symlink-install
echo "Build complete: source ${WORKSPACE_DIR}/install/setup.bash"
