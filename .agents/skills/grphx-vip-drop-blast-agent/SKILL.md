---
name: grphx-vip-drop-blast-agent
description: >-
  GRPHX Autonomous 01.01.2027 VIP Waitlist & Drop-Day Broadcast Agent (Shopify Waitlist
  & Customer GraphQL Sync + WhatsApp/Order Lead Unification + STOP Opt-Out Guard + 4-Wave
  Monochrome Luxury Email & WhatsApp Launch Sequence + Per-Wave SQLite Deduplication). Use
  whenever the user asks to view waitlist signups, test or send 01.01.2027 launch emails or
  WhatsApp drop alerts, add VIP contacts, or check drop broadcast delivery metrics.
---

# GRPHX — Autonomous VIP Waitlist & Drop-Day Broadcast Agent

Unifies every `01.01.2027 THE RESET` waitlist signup (`launch-notify-jan1`, `drop-notify`), past Shopify buyer, and warm WhatsApp/IG lead into a single deduplicated VIP broadcast engine powered by `grphx.shop@gmail.com` SMTP + WhatsApp Cloud API (`+91 95992 22877`).

## Safety Guardrails
- **Strict Opt-Out Respect:** Automatically skips any phone present in `STOP` opt-outs across WhatsApp Concierge / Cart / Order ledgers.
- **Per-Wave Deduplication:** Each `(contact_key, wave_id, channel)` is permanently logged in SQLite (`scratch/vip_drop_blast/vip_drop_ledger.db`) so nobody is ever double-messaged.
- **Explicit Founder Trigger:** Never auto-blasts customers on sync; supports 1-click **Self-Test Email** (`grphx.shop@gmail.com`) and explicit **Live Wave Dispatch**.

## Commands
```bash
python3 .agents/skills/grphx-vip-drop-blast-agent/scripts/vip_drop_blast_agent.py --sync
python3 .agents/skills/grphx-vip-drop-blast-agent/scripts/vip_drop_blast_agent.py --test-email W1_T24H
```
