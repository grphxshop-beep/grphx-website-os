#!/bin/zsh
set -euo pipefail

ROOT="/Users/abhiknandy/Documents/GRPHX-Website"
LAUNCH_DIR="$HOME/Library/LaunchAgents"
LOG_DIR="$ROOT/scratch/autopilot/logs"
PY_BIN="$(command -v python3)"
CF_BIN="$(command -v cloudflared)"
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

# Clear old tunnel log so we read the exact fresh URL
rm -f "$LOG_DIR/launchd_wa_tunnel.err.log" "$LOG_DIR/launchd_wa_tunnel.out.log"

# 1. Always-on 2-Way WhatsApp Concierge Webhook Server (:8791, live-reply enabled)
write_plist "in.grphx.autopilot.wa_concierge" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.wa_concierge</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY_BIN</string>
    <string>$ROOT/.agents/skills/grphx-whatsapp-concierge-agent/scripts/wa_concierge_server.py</string>
    <string>--port</string>
    <string>8791</string>
    <string>--live-reply</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_wa_concierge.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_wa_concierge.err.log</string>
</dict>
</plist>"

# 2. Cloudflare HTTPS Tunnel -> http://127.0.0.1:8791
write_plist "in.grphx.autopilot.wa_tunnel" "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>in.grphx.autopilot.wa_tunnel</string>
  <key>ProgramArguments</key>
  <array>
    <string>$CF_BIN</string>
    <string>tunnel</string>
    <string>--no-autoupdate</string>
    <string>--url</string>
    <string>http://127.0.0.1:8791</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/launchd_wa_tunnel.out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/launchd_wa_tunnel.err.log</string>
</dict>
</plist>"

# Wait up to 15s for Cloudflare Tunnel URL to appear in logs
URL=""
for i in {1..15}; do
  URL="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG_DIR/launchd_wa_tunnel.err.log" 2>/dev/null | tail -n 1 || true)"
  if [ -n "$URL" ]; then
    break
  fi
  sleep 1
done

echo "$URL" > "$ROOT/scratch/wa_concierge/public_tunnel_url.txt"
echo "TUNNEL_URL=$URL"
echo "WEBHOOK_CALLBACK=${URL}/webhook"
echo "VERIFY_TOKEN=grphx_wa_concierge_2027"
