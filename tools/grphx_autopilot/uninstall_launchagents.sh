#!/bin/zsh
set -euo pipefail

LAUNCH_DIR="$HOME/Library/LaunchAgents"
UID_NUM="$(id -u)"

for label in \
  in.grphx.autopilot.orders \
  in.grphx.autopilot.carts \
  in.grphx.autopilot.ndr_shield \
  in.grphx.autopilot.morning_brief \
  in.grphx.autopilot.command_center \
  in.grphx.autopilot.wa_concierge \
  in.grphx.autopilot.wa_tunnel \
  in.grphx.autopilot.backup \
  in.grphx.autopilot.trends
do
  launchctl bootout "gui/$UID_NUM/$label" 2>/dev/null || true
  rm -f "$LAUNCH_DIR/$label.plist"
  echo "Removed: $label"
done
echo "All GRPHX Autopilot LaunchAgents uninstalled."
