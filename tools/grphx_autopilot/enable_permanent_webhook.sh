#!/usr/bin/env bash
set -euo pipefail

# GRPHX™ Permanent Webhook Cutover Script (permanent_mode: false -> true)
# Usage: bash tools/grphx_autopilot/enable_permanent_webhook.sh https://wa.grphx.in
#   or:  bash tools/grphx_autopilot/enable_permanent_webhook.sh https://grphx-wa-delhivery-webhook.onrender.com

URL="${1:-}"
if [[ -z "$URL" ]]; then
  echo "Usage: $0 <PERMANENT_HTTPS_URL>"
  echo "Example: $0 https://grphx-wa-delhivery-webhook.onrender.com"
  exit 1
fi

URL="${URL%/}"
if [[ "$URL" != https://* ]]; then
  echo "ERROR: Permanent webhook URL must start with https://"
  exit 1
fi
if [[ "$URL" == *"trycloudflare.com"* ]]; then
  echo "ERROR: trycloudflare.com is ephemeral. Pass a permanent Render or Cloudflare Named Tunnel domain."
  exit 1
fi

echo "1) Independently verifying live health at ${URL}/health ..."
HEALTH_BODY="$(curl -fsSL --max-time 10 "${URL}/health")"
echo "   LIVE HEALTH RESPONSE: ${HEALTH_BODY}"
echo "$HEALTH_BODY" | grep -q '"status": "OK"' || { echo "ERROR: Unexpected /health payload"; exit 1; }

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "${ROOT}/scratch/wa_concierge"
printf "%s\n" "$URL" > "${ROOT}/scratch/wa_concierge/permanent_webhook_url.txt"
printf "%s\n" "$URL" > "${ROOT}/scratch/wa_concierge/public_tunnel_url.txt"

echo "2) Running watchdog verification ..."
python3 "${ROOT}/tools/grphx_autopilot/webhook_watchdog.py"

echo ""
echo "=== PERMANENT MODE VERIFIED ==="
echo "Update these 2 Callback URLs in Meta App Dashboard (Verify Token: grphx_wa_concierge_2027):"
echo "  - WhatsApp Webhook : ${URL}/webhook"
echo "  - Instagram Webhook: ${URL}/webhook/instagram"
echo "  - Delhivery NDR    : ${URL}/webhook/delhivery"
