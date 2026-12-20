#!/usr/bin/env bash
# Add this panel to Moonraker's update manager and allowed services.
# Run as root: sudo tools/enable-moonraker-update.sh [--restart]
set -euo pipefail

SERVICE_NAME="crazycapy-sv08max-panel"
REPO_DIR="${REPO_DIR:-/home/sovol/crazycapy-sv08max-panel}"
REPO_URL="${REPO_URL:-https://github.com/zingo/crazycapy-sv08max-panel.git}"
MOONRAKER_CONF="${MOONRAKER_CONF:-/home/sovol/printer_data/config/moonraker.conf}"
ASVC="${ASVC:-/home/sovol/printer_data/moonraker.asvc}"
CHANNEL="${CHANNEL:-dev}"

RESTART=0
case "${1:-}" in
  --restart)
    RESTART=1
    ;;
  --help|-h)
    echo "Usage: sudo $0 [--restart]" >&2
    echo "  --restart  restart moonraker after applying the configuration" >&2
    exit 0
    ;;
  "")
    ;;
  *)
    echo "Usage: sudo $0 [--restart]" >&2
    exit 2
    ;;
esac

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi
if [[ ! -f "$MOONRAKER_CONF" ]]; then
  echo "Missing Moonraker config: $MOONRAKER_CONF" >&2
  exit 1
fi

BACKUP="${MOONRAKER_CONF}.bak.$(date +%Y%m%d-%H%M%S)"
cp -p "$MOONRAKER_CONF" "$BACKUP"

if ! grep -Eq '^\[update_manager\][[:space:]]*$' "$MOONRAKER_CONF"; then
  cat >> "$MOONRAKER_CONF" <<EOF

[update_manager]
channel: $CHANNEL
refresh_interval: 168
EOF
fi

if ! grep -Fq "[update_manager $SERVICE_NAME]" "$MOONRAKER_CONF"; then
  cat >> "$MOONRAKER_CONF" <<EOF

[update_manager $SERVICE_NAME]
type: git_repo
channel: $CHANNEL
path: $REPO_DIR
origin: $REPO_URL
primary_branch: main
virtualenv: $REPO_DIR/venv
requirements: requirements.txt
managed_services: $SERVICE_NAME
EOF
  echo "Added [update_manager $SERVICE_NAME] to $MOONRAKER_CONF."
else
  echo "[update_manager $SERVICE_NAME] is already present."
fi

if [[ ! -f "$ASVC" ]]; then
  mkdir -p "$(dirname "$ASVC")"
  printf '%s\n' "$SERVICE_NAME" > "$ASVC"
  echo "Created $ASVC with $SERVICE_NAME."
elif ! grep -Fxq "$SERVICE_NAME" "$ASVC"; then
  printf '%s\n' "$SERVICE_NAME" >> "$ASVC"
  echo "Allowed $SERVICE_NAME in $ASVC."
else
  echo "$SERVICE_NAME is already allowed in $ASVC."
fi

sync

echo "Backup: $BACKUP"
if [[ $RESTART -eq 1 ]]; then
  systemctl restart moonraker
  echo "Restarted moonraker."
else
  echo "Restart Moonraker to load the update-manager entry: sudo systemctl restart moonraker"
fi
