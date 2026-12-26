---
name: grphx-ndr-rto-shield-agent
description: GRPHX Autonomous 1st Delivery Failure (NDR) Verification & Fake-Attempt Courier Escalation Shield Agent (Shopify Fulfillment Events + Shiprocket NDR API + 2-Way WhatsApp Verification + Auto Courier Complaint). Use whenever the user asks to monitor failed deliveries, check NDR/RTO orders, verify whether a courier actually attempted delivery, or raise fake-attempt complaints with Delhivery/Bluedart/Xpressbees/Shiprocket.
---

# GRPHX Autonomous 1st Delivery Failure (NDR) & Fake-Attempt Escalation Agent

## How the 2-Way Loop Works
1. **Detect 1st Delivery Failure (Every 30 mins via Autopilot):**
   - Polls **Shopify Fulfillments** (`shipmentStatus` / `displayStatus`: `ATTEMPTED_DELIVERY`, `FAILURE`) AND **Shiprocket NDR API** (auto-enabled when `.env.shiprocket` is configured).
2. **Instant Customer WhatsApp Check (`+91 95992 22877`):**
   - Sends a polite verification ping on 1st delivery failure asking: *"Did the delivery partner actually call or visit you? Reply YES (reschedule) or NO (fake attempt — we will raise an immediate complaint)."*
3. **2-Way Customer Reply Handling (inside `wa_concierge_server.py`):**
   - **Customer replies `NO` / `NAHI AAYA` / `FAKE` / `DIDN'T CALL`:**
     - Automatically logs a **FAKE_ATTEMPT_COMPLAINT** in `scratch/ndr_shield/ndr_shield_ledger.db`.
     - If Shiprocket credentials exist → calls **Shiprocket NDR Action API** (`re-attempt` + fake-attempt escalation remark).
     - If SMTP credentials exist → sends formal **Courier Escalation Email** to Delhivery / Bluedart / Xpressbees / Shadowfax / Shiprocket support automatically; otherwise builds a **1-click `mailto:` escalation ticket** + pops a **macOS High-Priority Founder Notification**.
     - Reassures the customer immediately on WhatsApp.
   - **Customer replies `YES` / `MISSED` / `RESCHEDULE`:**
     - Marks `attempt_verified = YES`, triggers Shiprocket priority re-attempt for next day, and confirms with the customer.

## Commands
```bash
# Safe simulation (creates a sample 1st-failure NDR & tests full YES/NO escalation flow)
python3 .agents/skills/grphx-ndr-rto-shield-agent/scripts/ndr_rto_shield_agent.py --simulate

# Live dry-run check against Shopify + Shiprocket
python3 .agents/skills/grphx-ndr-rto-shield-agent/scripts/ndr_rto_shield_agent.py

# Live autopilot execute (sends WhatsApp check on new 1st-failure NDRs)
python3 .agents/skills/grphx-ndr-rto-shield-agent/scripts/ndr_rto_shield_agent.py --execute

# Manually submit Meta WhatsApp UTILITY template `grphx_ndr_delivery_check_v1`
python3 .agents/skills/grphx-ndr-rto-shield-agent/scripts/ndr_rto_shield_agent.py --submit-wa-template
```
