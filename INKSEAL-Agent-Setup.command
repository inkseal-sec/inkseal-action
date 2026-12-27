#!/usr/bin/env bash
set -euo pipefail
echo "============================================================"
echo "  INKSEAL Agent Setup v2.1 (macOS 1-Click Web Scanner)"
echo "============================================================"
INSTALL_DIR="$HOME/.local/share/inkseal"
mkdir -p "$INSTALL_DIR"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/inkseal_bridge.py" ]; then
  cp "$SCRIPT_DIR/inkseal_bridge.py" "$INSTALL_DIR/inkseal_bridge.py"
else
  curl -fsSL "https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/inkseal_bridge.py" -o "$INSTALL_DIR/inkseal_bridge.py"
fi
python3 "$INSTALL_DIR/inkseal_bridge.py" --install
launchctl unload "$HOME/Library/LaunchAgents/com.inkseal.agent.plist" 2>/dev/null || true
launchctl load "$HOME/Library/LaunchAgents/com.inkseal.agent.plist" 2>/dev/null || (nohup python3 "$INSTALL_DIR/inkseal_bridge.py" --no-browser >/dev/null 2>&1 &)
echo ""
echo "INSTALLED SUCCESSFULLY! Return to https://tensofttech.com/inkseal/"
echo "The webpage will detect this Mac and start scanning automatically."
sleep 3
