#!/usr/bin/env bash
# Copy this project to the printer. Run from your PC.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

REMOTE="${REMOTE:-sovol@192.168.0.5}"
DEST="${DEST:-/home/sovol/crazycapy-sv08max-panel_dev}"

EXCLUDES=(
  --exclude='.git/'
  --exclude='venv/'
  --exclude='.venv/'
  --exclude='__pycache__/'
  --exclude='*.pyc'
  --exclude='crazycapy-sv08max-panel.toml'
  --exclude='dist/'
  --exclude='build/'
)

if ssh "$REMOTE" "test -d '$DEST/.git'"; then
  echo "Refusing to deploy into a git checkout: $DEST" >&2
  echo "Update installed checkouts with Mainsail/Moonraker Update Manager or git pull." >&2
  echo "Use tools/deploy.sh only for a non-git development copy such as _dev." >&2
  exit 1
fi

echo "Copying $REPO_ROOT -> $REMOTE:$DEST"
ssh "$REMOTE" "mkdir -p '$DEST'"

if command -v rsync >/dev/null 2>&1 \
  && ssh "$REMOTE" 'command -v rsync >/dev/null 2>&1'; then
  echo "Using rsync"
  rsync -av --delete "${EXCLUDES[@]}" "$REPO_ROOT/" "$REMOTE:$DEST/"
else
  echo "rsync not available on both ends; using tar over ssh"
  echo "(removed files are not deleted in this mode)"
  tar -C "$REPO_ROOT" "${EXCLUDES[@]}" -czf - . \
    | ssh "$REMOTE" "tar -xzf - -C '$DEST'"
fi
ssh "$REMOTE" "sync"

cat <<EOF

Transferred to $REMOTE:$DEST

On the printer:
  cd $DEST
  ./install.sh
  sudo tools/test-panel.sh
EOF
