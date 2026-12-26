#!/bin/zsh
set -euo pipefail

ROOT="/Users/abhiknandy/Documents/GRPHX-Website"
LAUNCH_DIR="$HOME/Library/LaunchAgents"
LOG_DIR="$ROOT/scratch/autopilot/logs"
PY_BIN="$(command -v python3)"
UID_NUM="$(id -u)"

mkdir -p "$LAUNCH_DIR" "$LOG_DIR"

write_plist() {
  local label="$1"
  local content="$2"
  local plist_path="$LAUNCH_DIR/$label.plist"
  echo "$content" > "$plist_path"
  launchctl bootout "gui/$UID_NUM/$label" 2>/dev/null || true
  launchctl bootstrap "gui/$UID_NUM" "$plist_path"
  echo "Loaded: $label"
}

# 1. Self-Healing Webhook Watchdog (every 180s = 3 min)
write_plist "in.grphx.autopilot.webhook_watchdog" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.webhook_watchdog</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/webhook_watchdog.py</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>180</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_webhook_watchdog.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_webhook_watchdog.err.log</string>
</dict>
</plist>"

# 2. AC-Power Sleep Guard (prevents Mac idle sleep ONLY while plugged into power — zero battery drain)
write_plist "in.grphx.autopilot.awake_guard" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.awake_guard</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/caffeinate</string>
    <string>-s</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict>
</plist>"

echo "WATCHDOG_AND_AWAKE_GUARD_INSTALLED"
