---
name: grphx-whatsapp-concierge-agent
description: GRPHX Autonomous 2-Way WhatsApp Business Cloud API Inbound Concierge, Auto-COD Confirmation, Sizing Assistant, Order Tracker & STOP Opt-Out Webhook Agent. Use whenever the user asks to run or test the 2-way WhatsApp webhook server, inspect inbound customer WhatsApp replies, auto-confirm COD replies, or connect Meta Webhooks via tunnel.
---

# GRPHX Autonomous 2-Way WhatsApp Inbound Concierge & Auto-COD Shield

## What This Agent Does
Listens to incoming customer replies on `+91 95992 22877` via Meta WhatsApp Cloud API Webhooks (`http://127.0.0.1:8791/webhook`) and handles 5 core studio workflows automatically:
1. **Auto-COD Confirmation (`YES` / `CONFIRM` / `OK`):** Matches customer phone in `scratch/order_concierge/order_lifecycle_ledger.db`, marks `cod_confirmed=1, needs_studio_call=0` (clearing the 2-hour Studio Call escalation automatically!), and replies with confirmation.
2. **Sizing & Fit Concierge (`size`, `height`, `weight`, `fit`, `chest`, `waist`):** Responds immediately with GRPHX 330 GSM oversized fit recommendations + height/weight guidance.
3. **Order & Tracking Lookup (`track`, `order`, `delivery`, `#10xx`):** Looks up the customer's latest order status and tracking link from `order_lifecycle_ledger.db`.
4. **01.01.2027 THE RESET Drop & Pre-Order Concierge (`reset`, `denim`, `bomber`, `pre-order`, `discount`):** Replies with direct Drop 01 reservation details + 5% off prepaid checkout link.
5. **100% Compliant `STOP` / Opt-Out:** Immediately sets `opted_out = 1` across BOTH `order_lifecycle_ledger.db` and `recovery_ledger.db` so no future automated message is ever sent to that number.

## Usage
```bash
# Test all 5 intents locally (zero live WhatsApp sends)
python3 .agents/skills/grphx-whatsapp-concierge-agent/scripts/wa_concierge_server.py --simulate

# Run live webhook server (connect via cloudflared/ngrok to Meta App Webhooks)
python3 .agents/skills/grphx-whatsapp-concierge-agent/scripts/wa_concierge_server.py --port 8791 --live-reply
```
