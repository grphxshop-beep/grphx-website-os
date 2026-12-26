---
name: grphx-drop-launch-agent
description: >-
  GRPHX Autonomous 01.01.2027 Drop-Day Launch, Instant IG-to-WhatsApp Waitlist Welcome,
  Approved Meta Template Manager & Live Drop-Night War Room Agent. Use whenever the user
  asks to check 01.01.2027 launch readiness, submit or check WhatsApp waitlist/drop templates,
  send instant WhatsApp waitlist welcomes, test or run the 7:00 PM IST VIP Early Access (5% OFF)
  or 8:00 PM IST Public Drop blast, or monitor live Drop-Night orders, stockouts, and carts.
---

# GRPHX — Autonomous 01.01.2027 Drop-Day Launch & Instant WhatsApp Welcome Agent

Turns every Instagram DM & website waitlist signup into a warm WhatsApp VIP instantly, manages approved Meta WhatsApp templates on Production WABA (`1359544169389342` / `+91 95992 22877`), executes the **1 Jan 7:00 PM IST VIP Early Access (5% OFF code)** and **8:00 PM IST Public Drop** blasts safely, and runs a real-time **Drop-Night War Room**.

## Key Capabilities
1. **Approved Meta WhatsApp Templates (`1359544169389342`):**
   - `grphx_waitlist_welcome_v1` (`UTILITY`) — Instant welcome confirmation sent within seconds when a lead shares their phone number on IG DM.
   - `grphx_reset_vip_early_v1` (`MARKETING`) — 1 Jan 7:00 PM IST VIP Early Access blast with personalized piece/combo link + 5% OFF code.
   - `grphx_reset_public_live_v1` (`MARKETING`) — 1 Jan 8:00 PM IST Public Drop live blast (3% OFF Prepaid, ₹1,599 COD rule, dispatch from 3rd Jan 2027).
2. **Real-Time IG DM → WhatsApp Welcome Handshake:**
   - Automatically called by `ig_dm_closer_agent.py` the moment a customer shares a 10-digit Indian mobile number on Instagram DM.
   - Deduplicated in SQLite (`scratch/drop_launch/drop_launch_ledger.db`) and strictly honors `STOP` opt-outs across all ledgers.
3. **Pre-Flight Launch Readiness Audit (`--readiness`):**
   - Checks Meta template approval status, all 16 Shopify pre-order products, unified VIP waitlist count, live webhook server health, and pending welcomes.
4. **Live Drop-Night War Room (`--war-room`):**
   - Real-time orders, revenue, prepaid vs COD mix, top silhouettes, size stockouts (`<2` units), and live abandoned checkouts.

## Commands
```bash
# 1. Pre-flight launch readiness audit
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --readiness

# 2. Submit / check the 3 official WhatsApp templates on Meta WABA
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --submit-templates
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --check-templates

# 3. Send safe self-test to founder phone first
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --test-welcome 91XXXXXXXXXX
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --test-vip 91XXXXXXXXXX --code RESETVIP5

# 4. Flush queued instant welcomes (once template approved)
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --flush-welcomes --execute

# 5. Dry-run & Execute 1 Jan 7:00 PM IST VIP Early Access / 8:00 PM IST Public Drop
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --blast-vip --code RESETVIP5
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --blast-vip --code RESETVIP5 --execute
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --blast-public --execute

# 6. Live Drop-Night War Room telemetry
python3 .agents/skills/grphx-drop-launch-agent/scripts/drop_launch_agent.py --war-room
```
