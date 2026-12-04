#!/usr/bin/env bash
set -euo pipefail
sudo systemctl start amr-base.target
systemctl --no-pager --full status amr-base.target
