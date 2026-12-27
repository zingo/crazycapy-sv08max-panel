#!/usr/bin/env bash
# Stop the active UI, probe a TJC page, then restore the UI that was running.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${REPO_DIR:-$(cd "$SCRIPT_DIR/.." && pwd)}"
PYTHON="${PYTHON:-$REPO_DIR/venv/bin/python}"
PANEL_SERVICE="crazycapy-sv08max-panel.service"
STOCK_SERVICE="makerbase-client.service"
DEV_PATTERN="[c]razycapy_sv08max_panel --config"

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0 <page> [options]" >&2
  exit 1
fi

restore_target() {
  if systemctl is-enabled --quiet "$PANEL_SERVICE" 2>/dev/null; then
    printf '%s\n' "$PANEL_SERVICE"
  elif systemctl is-enabled --quiet "$STOCK_SERVICE" 2>/dev/null; then
    printf '%s\n' "$STOCK_SERVICE"
  elif systemctl is-active --quiet "$PANEL_SERVICE"; then
    printf '%s\n' "$PANEL_SERVICE"
  else
    printf '%s\n' "$STOCK_SERVICE"
  fi
}

stop_dev_processes() {
  if pgrep -f "$DEV_PATTERN" >/dev/null 2>&1; then
    pkill -INT -f "$DEV_PATTERN" 2>/dev/null || true
    sleep 1
    if pgrep -f "$DEV_PATTERN" >/dev/null 2>&1; then
      pkill -TERM -f "$DEV_PATTERN" 2>/dev/null || true
      sleep 1
    fi
    if pgrep -f "$DEV_PATTERN" >/dev/null 2>&1; then
      pkill -KILL -f "$DEV_PATTERN" 2>/dev/null || true
    fi
  fi
}

RESTORE_SERVICE="$(restore_target)"
restore_ui() {
  if [[ -n "$RESTORE_SERVICE" ]]; then
    echo "Restoring UI ($RESTORE_SERVICE)..." >&2
    systemctl start "$RESTORE_SERVICE" >/dev/null 2>&1 || true
  fi
}
trap restore_ui EXIT INT TERM HUP

systemctl stop "$PANEL_SERVICE" 2>/dev/null || true
systemctl stop "$STOCK_SERVICE" 2>/dev/null || true
stop_dev_processes

MAX_INDEX="${MAX_INDEX:-200}"
"$PYTHON" "$REPO_DIR/tools/probe-page.py" --max-index "$MAX_INDEX" "$@"
