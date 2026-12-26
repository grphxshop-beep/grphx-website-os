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
  echo "Loaded: $label -> $plist_path"
}

# 1. Order Concierge & COD Shield — every 30 mins (quiet hours enforced inside Python)
write_plist "in.grphx.autopilot.orders" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.orders</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/autopilot_runner.py</string>
    <string>orders</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_orders.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_orders.err.log</string>
</dict>
</plist>"

# 2. Abandoned Cart Recovery — every 60 mins (quiet hours enforced inside Python)
write_plist "in.grphx.autopilot.carts" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.carts</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/autopilot_runner.py</string>
    <string>carts</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_carts.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_carts.err.log</string>
</dict>
</plist>"

# 2B. 1st Delivery Failure (NDR) & Fake-Attempt Shield — every 30 mins (quiet hours enforced inside Python)
write_plist "in.grphx.autopilot.ndr_shield" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.ndr_shield</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/autopilot_runner.py</string>
    <string>ndr_shield</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_ndr_shield.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_ndr_shield.err.log</string>
</dict>
</plist>"

# 3. Daily 9:00 AM IST Founder Brief + Full Sync + Low-Stock Alert
write_plist "in.grphx.autopilot.morning_brief" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.morning_brief</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/autopilot_runner.py</string>
    <string>morning_brief</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>9</integer>
    <key>Minute</key><integer>0</integer>
  </dict>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_morning_brief.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_morning_brief.err.log</string>
</dict>
</plist>"

# 4. Persistent GRPHX Studio OS Command Center Server (http://127.0.0.1:8790)
write_plist "in.grphx.autopilot.command_center" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.command_center</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_command_center/grphx_command_center.py</string>
    <string>--port</string>
    <string>8790</string>
    <string>--auto-sync-hours</string>
    <string>2</string>
    <string>--skip-boot-sync</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_command_center.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_command_center.err.log</string>
</dict>
</plist>"

# 5. Nightly Database & Beancount Ledger Backup Shield (23:55 IST, 30d rolling retention)
write_plist "in.grphx.autopilot.backup" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.backup</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/tools/grphx_autopilot/backup_ledgers.py</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>23</integer>
    <key>Minute</key><integer>55</integer>
  </dict>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_backup.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_backup.err.log</string>
</dict>
</plist>"

# 6. Weekly Garment Future Trends & Viral Reel Intelligence Report (Mondays 09:30 IST)
write_plist "in.grphx.autopilot.trends" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.trends</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/.agents/skills/grphx-trend-intelligence-agent/scripts/trend_intel_agent.py</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key><integer>1</integer>
    <key>Hour</key><integer>9</integer>
    <key>Minute</key><integer>30</integer>
  </dict>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_trends.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_trends.err.log</string>
</dict>
</plist>"

echo ""
echo "All GRPHX Autopilot LaunchAgents installed and active!"
