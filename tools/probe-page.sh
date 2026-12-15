#!/usr/bin/env bash
# Stop the stock UI, probe a TJC page, then restore the stock UI.
set -euo pipefail

REPO_DIR="${REPO_DIR:-/home/sovol/crazycapy-sv08max-panel}"
PYTHON="${PYTHON:-$REPO_DIR/venv/bin/python}"

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0 <page> [options]" >&2
  exit 1
fi

if pgrep -f "[c]razycapy_sv08max_panel --config" >/dev/null 2>&1; then
  echo "crazycapy-sv08max-panel is running; stop the test first." >&2
  exit 1
fi

systemctl stop makerbase-client
trap 'systemctl start makerbase-client >/dev/null 2>&1 || true' EXIT INT TERM HUP

MAX_INDEX="${MAX_INDEX:-200}"
"$PYTHON" "$REPO_DIR/tools/probe-page.py" --max-index "$MAX_INDEX" "$@"
