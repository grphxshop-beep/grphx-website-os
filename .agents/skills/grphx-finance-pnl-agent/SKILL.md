---
name: grphx-finance-pnl-agent
description: GRPHX Autonomous Daily Finance, Unit Economics, Cashflow, Ad Runway & Contribution Margin (CM1/CM2/CM3) P&L Agent. Use whenever the user asks for GRPHX profit/loss, cashflow, MER, ROAS, ad balance runway, COD vs prepaid settlement exposure, inventory capital locked, or daily unit economics.
---

# GRPHX Autonomous Finance, Cashflow & Unit Economics P&L Agent

## What This Agent Does
1. **Live Revenue & Cashflow Split:** Pulls Shopify Orders (Today / 7d / 30d / All-Time), separating **Prepaid Net Cash** vs **COD Pending Cash** and applying a conservative **25% COD RTO Risk Reserve** on unfulfilled/unconfirmed COD.
2. **True Unit Economics (CM1 / CM2 / CM3):**
   - **COGS:** Mapped to real GRPHX SKU manufacturing costs (`₹390–₹650`).
   - **Fulfillment & Logistics:** `₹140/order` (shipping + numbered packaging + OBJECT 00).
   - **Payment Gateway:** `2%` on Prepaid orders.
   - **Marketing (Meta Ads):** Pulls live Today / 7d / 30d Meta Spend + Available Prepaid Ad Balance + calculates exact **Ad Balance Runway (days remaining)** at current daily burn.
   - **Blended MER & Click-to-DM CPL:** Tracks real website MER AND Click-to-IG-DM Cost per Lead (`₹/DM`).
3. **Inventory Capital Ledger:** Calculates exact **Ready-to-Ship Stock Value at Cost (₹)** and **Potential Retail Liquidation Value (₹)** (highlighting cash unlockable from the Men's Tees sell-out line).
4. **SQLite Daily P&L History:** Logs snapshots in `scratch/finance_reports/finance_pnl.db` and writes `FINANCE_PNL_REPORT.md` + `finance_latest.json`.

## Usage
```bash
python3 .agents/skills/grphx-finance-pnl-agent/scripts/finance_pnl_agent.py
```
