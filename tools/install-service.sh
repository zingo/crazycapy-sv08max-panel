#!/usr/bin/env bash
# Install or rollback the CrazyCapy SV08 Max Panel systemd service.
# Run as root from the repository: sudo tools/install-service.sh [--rollback]
set -euo pipefail

SERVICE_NAME="crazycapy-sv08max-panel"
SERVICE_USER="${SERVICE_USER:-sovol}"
REPO_DIR="${REPO_DIR:-/home/sovol/crazycapy-sv08max-panel}"
UNIT_SRC="$REPO_DIR/systemd/$SERVICE_NAME.service"

usage() {
  echo "Usage: sudo $0 [--rollback]" >&2
  echo "  --rollback  disable this panel and re-enable makerbase-client" >&2
}

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi

case "${1:-}" in
  --rollback)
    systemctl disable "$SERVICE_NAME.service" 2>/dev/null || true
    systemctl stop "$SERVICE_NAME.service" 2>/dev/null || true
    if systemctl cat makerbase-client.service >/dev/null 2>&1; then
      systemctl enable makerbase-client.service
      systemctl restart makerbase-client.service
      sync
      if systemctl is-active --quiet makerbase-client.service; then
        echo "Rolled back to stock UI (makerbase-client is running)."
      else
        echo "Rollback failed: makerbase-client.service is not active." >&2
        exit 1
      fi
    else
      echo "This panel is disabled, but makerbase-client.service was not found." >&2
      exit 1
    fi
    exit 0
    ;;
  "")
    ;;
  --help|-h)
    usage
    exit 0
    ;;
  *)
    usage
    exit 2
    ;;
esac

if [[ ! -f "$UNIT_SRC" ]]; then
  echo "Missing unit file: $UNIT_SRC" >&2
  exit 1
fi
if [[ ! -x "$REPO_DIR/venv/bin/python" ]]; then
  echo "Missing $REPO_DIR/venv/bin/python; run ./install.sh first." >&2
  exit 1
fi
if [[ ! -f "$REPO_DIR/crazycapy-sv08max-panel.toml" ]]; then
  echo "Missing $REPO_DIR/crazycapy-sv08max-panel.toml; run ./install.sh first." >&2
  exit 1
fi
if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  echo "Unknown service user: $SERVICE_USER" >&2
  exit 1
fi

if getent group dialout >/dev/null 2>&1; then
  usermod -aG dialout "$SERVICE_USER"
fi

TMP_UNIT="$(mktemp)"
trap 'rm -f "$TMP_UNIT"' EXIT
sed \
  -e "s|/home/sovol/crazycapy-sv08max-panel|$REPO_DIR|g" \
  -e "s|^User=.*|User=$SERVICE_USER|" \
  "$UNIT_SRC" > "$TMP_UNIT"

install -m 0644 "$TMP_UNIT" "/etc/systemd/system/$SERVICE_NAME.service"
systemctl daemon-reload
sync

if systemctl cat makerbase-client.service >/dev/null 2>&1; then
  # Keep the stock files/service installed; only stop it from starting at boot.
  systemctl disable --now makerbase-client.service
fi

systemctl enable "$SERVICE_NAME.service"
systemctl restart "$SERVICE_NAME.service"
sync
if systemctl is-active --quiet "$SERVICE_NAME.service"; then
  echo "Installed and started $SERVICE_NAME.service."
  echo "Stock service remains installed but disabled; rollback: sudo $0 --rollback"
else
  echo "$SERVICE_NAME.service failed to start." >&2
  exit 1
fi
