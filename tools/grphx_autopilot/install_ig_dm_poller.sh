#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY_BIN="$(command -v python3)"
LOG_DIR="${ROOT}/scratch/autopilot/logs"
mkdir -p "${LOG_DIR}" "${HOME}/Library/LaunchAgents"

PLIST="${HOME}/Library/LaunchAgents/in.grphx.autopilot.ig_dm_poller.plist"

cat > "${PLIST}" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>in.grphx.autopilot.ig_dm_poller</string>
  <key>ProgramArguments</key>
  <array>
    <string>${PY_BIN}</string>
    <string>${ROOT}/tools/grphx_autopilot/ig_dm_inbox_poller.py</string>
    <string>--live</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${ROOT}</string>
  <key>StartInterval</key>
  <integer>60</integer>
  <key>RunAtLoad</key>
  <true/>
  <key>StandardOutPath</key>
  <string>${LOG_DIR}/ig_dm_poller.out.log</string>
  <key>StandardErrorPath</key>
  <string>${LOG_DIR}/ig_dm_poller.err.log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/in.grphx.autopilot.ig_dm_poller" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "${PLIST}"
launchctl kickstart -k "gui/$(id -u)/in.grphx.autopilot.ig_dm_poller"
echo "INSTALLED_AND_STARTED: ${PLIST}"
