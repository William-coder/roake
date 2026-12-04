#!/usr/bin/env bash
set -euo pipefail
sudo systemctl stop amr-base.target
echo "AMR basic feature services stopped."
