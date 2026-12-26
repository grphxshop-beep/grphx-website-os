---
name: grphx-ig-dm-closer-agent
description: >-
  GRPHX Autonomous Instagram DM & Reel Comment Auto-Closer Agent (Official Meta Instagram
  Graph & Messaging API + Real-Time Webhook + Height/Weight Size Calculator + Direct PDP
  Checkout Closer + Zero-Load Cloud Qwen 3.8 Concierge + SQLite Lead Ledger). Use whenever
  the user asks to close Instagram DMs, automate Reel comment keyword triggers (RESET, LINK,
  PRICE, SIZE, DENIM, BOMBER), inspect IG DM conversion leads, or configure Meta IG webhooks.
---

# GRPHX — Autonomous Instagram DM & Comment Auto-Closer Agent

Converts high-intent Instagram DMs (`₹4–₹14/DM` from Click-to-IG-DM ads & organic Reels) and Reel comments (`"RESET"`, `"LINK"`, `"PRICE"`, `"SIZE"`) into prepaid `www.grphx.in` orders 24/7 without ManyChat fees.

## Key Capabilities
1. **Instant Keyword & Product Routing:** Detects exact GRPHX silhouettes (`Double-Waist Stripe Denim`, `Cropped Bomber Shrug`, `Contrast Stitch Trackpant 330 GSM`, `Zip-Hem Trackpant`, `Balloon Cargo`, `Sculptural Barrel Jeans`, `4-Pocket Utility Shirt`, `Asymmetric Zip Tank`, `Signature/Artisan Tees`) and attaches the exact direct `www.grphx.in/products/...` link + 3% OFF Prepaid >₹1,499 reward.
2. **Height/Weight → Exact Size Calculator:** Extracts customer height (`5'9`, `176 cm`, etc.) and weight (`68 kg`) to lock exact S / M / L / XL sizing in seconds.
3. **Zero-Load Cloud AI Fallback (`groq · qwen/qwen3.8-27b`):** Handles nuanced style/shipping/exchange questions in GRPHX's restrained monochrome luxury tone.
4. **Live Webhook + Hybrid Workbench:**
   - Webhook endpoint: `POST /webhook/instagram` on `:8791` (via live Cloudflare HTTPS tunnel)
   - Manual/Hybrid workbench: Tab `15 / IG DM Auto-Closer` inside GRPHX™ OS (`http://127.0.0.1:8790`)

## Run / Test Commands
```bash
python3 .agents/skills/grphx-ig-dm-closer-agent/scripts/ig_dm_closer_agent.py --sync
python3 .agents/skills/grphx-ig-dm-closer-agent/scripts/ig_dm_closer_agent.py --simulate
```
