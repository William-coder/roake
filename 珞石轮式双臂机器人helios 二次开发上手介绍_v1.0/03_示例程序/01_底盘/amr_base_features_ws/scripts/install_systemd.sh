#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
SERVICE_USER="${AMR_SERVICE_USER:-${SUDO_USER:-$(id -un)}}"
SYSTEMD_DIR="/etc/systemd/system"
ENV_FILE="/etc/amr_base_features.env"

if [[ ! -f "${WORKSPACE_DIR}/install/setup.bash" ]]; then
  echo "Workspace has not been built; run ${WORKSPACE_DIR}/scripts/build.sh first." >&2
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  sudo install -m 0644 "${WORKSPACE_DIR}/config/amr.env.example" "${ENV_FILE}"
  echo "Created ${ENV_FILE}; review network addresses before starting services."
fi

for template in "${WORKSPACE_DIR}"/systemd/*.in; do
  unit_name="$(basename "${template}" .in)"
  sed \
    -e "s|@WORKSPACE@|${WORKSPACE_DIR}|g" \
    -e "s|@SERVICE_USER@|${SERVICE_USER}|g" \
    "${template}" | sudo tee "${SYSTEMD_DIR}/${unit_name}" >/dev/null
done

sudo chmod +x "${WORKSPACE_DIR}"/scripts/*.sh
sudo systemctl daemon-reload
sudo systemctl enable amr-base.target

echo "Installed AMR services for user ${SERVICE_USER}."
echo "Edit ${ENV_FILE}, then run: ${WORKSPACE_DIR}/scripts/start.sh"
