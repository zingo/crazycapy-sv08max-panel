#!/usr/bin/env bash
# Run the development panel client temporarily, then restore the UI that was running.
# Run on the printer with: sudo tools/test-panel.sh
# Root is required for systemctl/serial access; cleanup uses pkill as a
# last-resort fail-safe.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${REPO_DIR:-$(cd "$SCRIPT_DIR/.." && pwd)}"
CONFIG="${CONFIG:-$REPO_DIR/crazycapy-sv08max-panel.toml}"
PYTHON="${PYTHON:-$REPO_DIR/venv/bin/python}"
PANEL_SERVICE="crazycapy-sv08max-panel.service"
STOCK_SERVICE="makerbase-client.service"
DEV_PATTERN="[c]razycapy_sv08max_panel --config"

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi
if [[ ! -x "$PYTHON" ]]; then
  echo "Missing $PYTHON" >&2
  echo "Run ./install.sh in $REPO_DIR first." >&2
  exit 1
fi
if [[ ! -f "$CONFIG" ]]; then
  echo "Missing $CONFIG" >&2
  echo "Copy crazycapy-sv08max-panel.toml.example to crazycapy-sv08max-panel.toml (edit only if needed)." >&2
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

stop_all_ui() {
  systemctl stop "$PANEL_SERVICE" 2>/dev/null || true
  systemctl stop "$STOCK_SERVICE" 2>/dev/null || true
  stop_dev_processes
}

restore_ui() {
  if [[ -n "$RESTORE_SERVICE" ]]; then
    systemctl start "$RESTORE_SERVICE" || true
  fi
}

RESTORE_SERVICE="$(restore_target)"
LOG="${LOG:-/tmp/crazycapy-sv08max-panel_dev.log}"
LOG_LEVEL="${LOG_LEVEL:-DEBUG}"
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1
echo "Logging to $LOG (level $LOG_LEVEL)"
echo "Will restore $RESTORE_SERVICE after the development run."

child=""
restored=0
done_file="/tmp/crazycapy-sv08max-panel-test.$$.restored"
app_pid_file="/tmp/crazycapy-sv08max-panel-test.$$.app.pid"
rm -f "$done_file" "$app_pid_file"

setsid bash -c '
  parent=$1; log=$2; done_file=$3; app_pid_file=$4; restore_service=$5
  while kill -0 "$parent" 2>/dev/null; do
    if [[ -f "$app_pid_file" ]]; then
      app=$(cat "$app_pid_file" 2>/dev/null || true)
      if [[ -n "$app" ]] && ! kill -0 "$app" 2>/dev/null; then
        break
      fi
    fi
    sleep 1
  done
  sleep 2
  if [[ -e "$done_file" ]]; then
    rm -f "$done_file" "$app_pid_file"
    exit 0
  fi
  {
    echo "$(date "+%F %T") test-panel parent/app gone without cleanup; forcing restore"
    if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
      pkill -INT -f "[c]razycapy_sv08max_panel --config" 2>/dev/null || true
      sleep 1
    fi
    if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
      pkill -TERM -f "[c]razycapy_sv08max_panel --config" 2>/dev/null || true
      sleep 1
    fi
    if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
      pkill -KILL -f "[c]razycapy_sv08max_panel --config" 2>/dev/null || true
    fi
    if [[ -n "$restore_service" ]]; then
      systemctl start "$restore_service" || true
    fi
  } >>"$log" 2>&1
  rm -f "$done_file" "$app_pid_file"
' _ "$$" "$LOG" "$done_file" "$app_pid_file" "$RESTORE_SERVICE" >/dev/null 2>&1 &

restore_previous_ui() {
  trap - EXIT INT TERM HUP
  if [[ $restored -ne 0 ]]; then
    return
  fi
  restored=1

  if [[ -n "$child" ]] && kill -0 "$child" 2>/dev/null; then
    echo
    echo "Stopping crazycapy-sv08max-panel..."
    kill -INT "$child" 2>/dev/null || true
    sleep 1
    if kill -0 "$child" 2>/dev/null; then
      kill -TERM "$child" 2>/dev/null || true
      sleep 1
    fi
    if kill -0 "$child" 2>/dev/null; then
      kill -KILL "$child" 2>/dev/null || true
    fi
  fi

  if pgrep -f "$DEV_PATTERN" >/dev/null 2>&1; then
    echo "Force-killing leftover crazycapy-sv08max-panel..."
    pkill -KILL -f "$DEV_PATTERN" 2>/dev/null || true
  fi

  echo "Restoring UI ($RESTORE_SERVICE)..."
  restore_ui
  touch "$done_file"
  rm -f "$app_pid_file"
}
trap restore_previous_ui EXIT
trap 'restore_previous_ui; exit 130' INT TERM HUP

stop_all_ui

cd "$REPO_DIR"

echo "Starting crazycapy-sv08max-panel development client. Press Ctrl+C to stop and restore $RESTORE_SERVICE."
status=0
args=(--config "$CONFIG" --log-level "$LOG_LEVEL")
if [[ ${FAKE_PRINT:-0} == 1 ]]; then
  args+=(--fake-print)
fi
if [[ ${DRY_RUN:-0} == 1 || ${FAKE_PRINTER:-0} == 1 ]]; then
  args+=(--dry-run)
fi
if [[ ${REAL_GCODE:-0} == 1 ]]; then
  args+=(--real-gcode)
fi
if [[ -n ${START_PAGE:-} ]]; then
  args+=(--start-page "$START_PAGE")
fi
"$PYTHON" -m crazycapy_sv08max_panel "${args[@]}" &
child=$!
printf "%s\n" "$child" >"$app_pid_file"
wait "$child" || status=$?

echo "crazycapy-sv08max-panel exited with status $status"
exit "$status"
