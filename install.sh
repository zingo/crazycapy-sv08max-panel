#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 -m venv "$DIR/venv"
"$DIR/venv/bin/pip" install --upgrade pip
"$DIR/venv/bin/pip" install -r "$DIR/requirements.txt"

if [ ! -f "$DIR/crazycapy-sv08max-panel.toml" ]; then
    cp "$DIR/crazycapy-sv08max-panel.toml.example" "$DIR/crazycapy-sv08max-panel.toml"
    echo "Created $DIR/crazycapy-sv08max-panel.toml — edit it before starting."
fi

echo "Python environment ready: $DIR/venv"
echo "Install the systemd unit from $DIR/systemd/crazycapy-sv08max-panel.service if needed."
