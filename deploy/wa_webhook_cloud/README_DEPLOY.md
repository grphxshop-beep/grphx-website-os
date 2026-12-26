# GRPHX 24/7 Cloud Webhook Deployment (Render / Railway — ₹0/mo Free Tier)

Deploy your 2-Way WhatsApp Concierge (`+91 95992 22877`) + Delhivery One NDR Push Webhook so it stays **100% online 24/7 even when your MacBook lid is shut**.

## Option A — Render (Free Tier · 2 Minutes)
1. Push your private repo to GitHub (all `.env.*` secrets are git-ignored!).
2. Open https://dashboard.render.com → **New** → **Blueprint** → select your repo (auto-reads `deploy/wa_webhook_cloud/render.yaml`).
3. Paste your secret values (`META_ACCESS_TOKEN`, `GROQ_API_KEY`, `DELHIVERY_API_TOKEN`, `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`).
4. Once live at `https://grphx-wa-delhivery-webhook.onrender.com`:
   - Update Meta App Dashboard Webhook URL to `https://grphx-wa-delhivery-webhook.onrender.com/webhook` (Verify Token: `grphx_wa_concierge_2027`).
   - Add `https://grphx-wa-delhivery-webhook.onrender.com/webhook/delhivery` inside Delhivery One Webhooks.

## Option B — Permanent Zero-Cost Cloudflare Named Tunnel (When Mac is ON)
```zsh
cloudflared tunnel login
cloudflared tunnel create grphx-wa
cloudflared tunnel route dns grphx-wa wa.grphx.in
cloudflared tunnel run --url http://127.0.0.1:8791 grphx-wa
```
Then set Meta Webhook URL permanently to `https://wa.grphx.in/webhook`!
