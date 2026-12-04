#!/usr/bin/env bash
set -euo pipefail

SRC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_DIR="$HOME/.gemini/config/plugins/yt-doc-editor"

echo "[install] Installing yt-doc-editor v3.0.0 to $PLUGIN_DIR"
mkdir -p "$PLUGIN_DIR"

for item in plugin.json README.md assets rules skills engine; do
  if [ ! -e "$SRC_ROOT/$item" ]; then
    echo "[ERROR] Missing required plugin item: $SRC_ROOT/$item" >&2
    exit 1
  fi
  rm -rf "$PLUGIN_DIR/$item"
  cp -R "$SRC_ROOT/$item" "$PLUGIN_DIR/$item"
done

if [ ! -f "$PLUGIN_DIR/plugin.json" ]; then
  echo "[ERROR] Installation verification failed: missing $PLUGIN_DIR/plugin.json" >&2
  exit 1
fi

echo ""
echo "[OK] yt-doc-editor installed successfully at: $PLUGIN_DIR"
echo "Next steps:"
echo "  1. Restart Antigravity IDE (or open a new chat)."
echo "  2. Ask Antigravity: 'Kiem tra may moi bang yt-doc-editor'"
