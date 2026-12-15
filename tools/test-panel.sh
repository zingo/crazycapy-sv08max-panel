#!/usr/bin/env bash
# Run the new panel client temporarily, then restore the stock UI.
# Run on the printer with: sudo tools/test-panel.sh
# Root is required for systemctl/serial access; cleanup uses pkill as a
# last-resort fail-safe.
set -euo pipefail

REPO_DIR="${REPO_DIR:-/home/sovol/crazycapy-sv08max-panel}"
CONFIG="${CONFIG:-$REPO_DIR/crazycapy-sv08max-panel.toml}"
PYTHON="${PYTHON:-$REPO_DIR/venv/bin/python}"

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
  echo "Copy crazycapy-sv08max-panel.toml.example to crazycapy-sv08max-panel.toml and edit it." >&2
  exit 1
fi

if systemctl is-active --quiet crazycapy-sv08max-panel; then
  echo "crazycapy-sv08max-panel.service is running; stop it first:" >&2
  echo "  sudo systemctl stop crazycapy_sv08max_panel" >&2
  exit 1
fi

if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
  echo "Another crazycapy-sv08max-panel process is already running; stop it first." >&2
  exit 1
fi

LOG="${LOG:-/tmp/crazycapy-sv08max-panel.log}"
LOG_LEVEL="${LOG_LEVEL:-DEBUG}"
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1
echo "Logging to $LOG (level $LOG_LEVEL)"

child=""
restored=0
done_file="/tmp/crazycapy-sv08max-panel-test.$$.restored"
app_pid_file="/tmp/crazycapy-sv08max-panel-test.$$.app.pid"
rm -f "$done_file" "$app_pid_file"
setsid bash -c '
  parent=$1; log=$2; done_file=$3; app_pid_file=$4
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
    pkill -KILL -f "[c]razycapy_sv08max_panel --config" 2>/dev/null || true
    systemctl start makerbase-client || true
  } >>"$log" 2>&1
  rm -f "$done_file" "$app_pid_file"
' _ "$$" "$LOG" "$done_file" "$app_pid_file" >/dev/null 2>&1 &
restore_stock() {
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

  # Fail-safe: catch a stuck/extra instance even if the PID was lost.
  if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
    echo "Force-killing leftover crazycapy-sv08max-panel..."
    pkill -KILL -f "[c]razycapy_sv08max_panel --config" 2>/dev/null || true
  fi

  echo "Restoring stock UI (makerbase-client)..."
  systemctl start makerbase-client || true
  touch "$done_file"
  rm -f "$app_pid_file"
}
trap restore_stock EXIT
trap 'restore_stock; exit 130' INT TERM HUP

cd "$REPO_DIR"

echo "Stopping stock UI (makerbase-client)..."
systemctl stop makerbase-client

echo "Starting crazycapy-sv08max-panel. Press Ctrl+C to stop and restore the stock UI."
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
