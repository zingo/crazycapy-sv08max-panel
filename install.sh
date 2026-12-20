#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ ${EUID} -eq 0 ]]; then
    echo "Run as the printer user (for example sovol), not root." >&2
    exit 1
fi
if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "Python 3.9 or newer is required." >&2
    exit 1
fi

python3 -m venv "$DIR/venv"
"$DIR/venv/bin/pip" install --upgrade pip
"$DIR/venv/bin/pip" install -r "$DIR/requirements.txt"

if [ ! -f "$DIR/crazycapy-sv08max-panel.toml" ]; then
    cp "$DIR/crazycapy-sv08max-panel.toml.example" "$DIR/crazycapy-sv08max-panel.toml"
    echo "Created $DIR/crazycapy-sv08max-panel.toml — defaults match the stock SV08 Max; edit only if needed."
fi

sync
echo "Python environment ready: $DIR/venv"
echo "Next: sudo $DIR/tools/install-service.sh"
echo "Optional Mainsail updates: sudo $DIR/tools/enable-moonraker-update.sh --restart"
