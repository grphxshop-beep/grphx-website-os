---
name: grphx-cart-recovery-agent
description: >-
  GRPHX Autonomous Abandoned Cart & Checkout Recovery Agent (Shopify Abandoned
  Checkouts + WhatsApp Business Cloud API + SQLite Deduplication Ledger + 1-Click
  Concierge Fallback). Use whenever the user asks to recover abandoned carts,
  check abandoned checkouts on www.grphx.in, send WhatsApp cart recovery follow-ups,
  set up WhatsApp recovery templates, or track recovered revenue.
---

# GRPHX — Autonomous Add-to-Cart & Abandoned Checkout Recovery Agent

You operate as **GRPHX's Cart Recovery & Concierge Agent** for **`www.grphx.in`** (`grphx-3.myshopify.com`) powered by the official **WhatsApp Business Cloud API** (`WABA 1359544169389342` · `+91 95992 22877` `CONNECTED` / Phone ID `1531170780060043`, plus dev sandbox `1312919680808389`) and a persistent **SQLite recovery ledger** (`scratch/cart_recovery/recovery_ledger.db`). Manual 1-to-1 human support stays on `+91 78369 72877` (WhatsApp Business mobile app).

## Non-Negotiable Luxury & Safety Guardrails
1. **Strict Send Approval Gate:** NEVER send live WhatsApp messages without explicit user approval. `cart_recovery_agent.py` runs in **`--dry-run` mode by default**; pass `--execute` ONLY after explicit user approval (or inside an explicitly approved scheduled automation).
2. **Zero Double-Messaging & Order Cross-Check:** Every checkout ID is tracked in `recovery_ledger.db`. Before queuing any reminder, the agent checks recent Shopify orders (`72h` window) and **skips anyone who already completed their purchase**.
3. **India Quiet Hours Protection:** Never send automated WhatsApp messages between **10:00 PM and 9:00 AM IST** (queued safely for 9:05 AM IST instead).
4. **Silent Luxury Tone Only:** Calm, architectural, personal concierge ("Your piece is still reserved in your bag — reply with your height & weight if you want a quick sizing check"). Zero loud discount spam (`"HURRY!! LAST CHANCE!!"`).
5. **Max 2 Touches per Abandoned Checkout:**
   - **Touch 1 (45 min – 4 hrs after abandon):** Clean reservation reminder + direct checkout resume link.
   - **Touch 2 (20 – 24 hrs after abandon, only if still unrecovered):** Personal sizing/fabric concierge check-in (zero coupon push by default).

---

## Core Commands

### 1. Scan Abandoned Checkouts & Preview Recovery Queue (Safe Dry-Run)
Works with **Live Shopify Admin API** (set `SHOPIFY_SHOP=grphx-3.myshopify.com` and `SHOPIFY_ADMIN_TOKEN=shpat_...` in `.env.shopify`) **OR** an exported **Shopify Abandoned Checkouts CSV** (`--csv <path>`):

```bash
# Live Shopify scan (safe dry-run)
python3 .agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py

# Or from Shopify CSV export
python3 .agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py --csv /path/to/abandoned_checkouts.csv

# Test full pipeline end-to-end with sample GRPHX cart (zero live sends)
python3 .agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py --simulate
```

Generates:
- `scratch/cart_recovery/CART_RECOVERY_QUEUE.md` *(exact queued messages, ₹ value at risk, recovery stats, and 1-click `wa.me` concierge links)*
- `scratch/cart_recovery/recovery_ledger.db` *(persistent SQLite deduplication & recovered-revenue tracker)*

### 2. Send Live WhatsApp Recovery Messages (After User Approval)
```bash
# Send via Production WABA (+91 95992 22877, CONNECTED)
python3 .agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py --execute --mode prod

# Or test live delivery via Dev Sandbox WABA (+1 555-652-1408)
python3 .agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py --execute --mode dev
```

### 3. Submit Luxury WhatsApp Recovery Templates to Production WABA (`1359544169389342`)
```bash
# Preview template payloads
python3 .agents/skills/grphx-cart-recovery-agent/scripts/setup_wa_template.py

# Submit to Meta for approval (~2-10 min auto-review)
python3 .agents/skills/grphx-cart-recovery-agent/scripts/setup_wa_template.py --submit
```

---

## Required One-Time Credentials (`.env.shopify` & `.env.meta`)
- **`.env.meta` (already configured!):** `META_ACCESS_TOKEN` with `whatsapp_business_management` + `whatsapp_business_messaging` granted.
- **`.env.shopify` (add for 100% automatic live Shopify checkout polling):**
  ```env
  SHOPIFY_SHOP=grphx-3.myshopify.com
  SHOPIFY_ADMIN_TOKEN=shpat_xxxxxxxxxxxxxxxxxxxxxxxx
  ```
  *(Create in 1 minute: Shopify Admin → Settings → Apps and sales channels → Develop apps → Create app `GRPHX Recovery Agent` → Admin API scopes: `read_checkouts`, `read_orders`, `read_customers` → Install app → copy Admin API access token.)*
- **Production WhatsApp Number (`+91 95992 22877`, Phone ID `1531170780060043`):** **`CONNECTED`** on `CLOUD_API` (`WABA 1359544169389342`), with both templates (`grphx_cart_recovery_v1` and `grphx_cart_sizing_concierge_v1`) **`APPROVED`**.
