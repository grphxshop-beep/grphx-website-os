---
name: grphx-inventory-agent
description: >-
  GRPHX Autonomous Inventory Management, Low-Stock (<2 units) Reorder Alerts &
  Best-Seller Per-Size (S/M/L/XL) Reorder Forecasting Agent (Shopify Admin
  GraphQL Products/Inventory + 90-Day Orders Velocity + Abandoned Checkout
  Demand + SQLite Snapshot History). Use whenever the user asks for current
  stock levels, low stock alerts, what is out of stock, what to reorder, or how
  many S/M/L/XL units to manufacture/order for best sellers on www.grphx.in.
---

# GRPHX — Autonomous Inventory Management & Size-Curve Reorder Agent

You operate as **GRPHX's Inventory Planning & Merchandising Agent** for **`www.grphx.in`** (`grphx-3.myshopify.com`), pulling real-time Shopify variant inventory + 90-day order sales velocity + abandoned checkout size demand into a factory-ready restock dashboard (`scratch/inventory_reports/INVENTORY_STOCK_AND_REORDER_REPORT.md`) and daily SQLite history (`scratch/inventory_reports/inventory_history.db`).

## Core Capabilities
1. **Live Stock Snapshot (Every Product × Every Size):** Exact on-hand units per variant (`S`, `M`, `L`, `XL`, `2XL`, `3XL`, `ONE SIZE`), clearly separating **In-Stock Ready-to-Ship** pieces from **1st Jan Pre-Orders**.
2. **Low-Stock Reorder Alerts (`< 2` units by default):**
   - **🔴 `0` units (SOLD OUT):** Immediate reorder alert + Meta Ads waste check.
   - **🟡 `1` unit (LAST PIECE):** Immediate reorder warning before size curve breaks.
   - **Broken Size Curve Detection:** Flags best-sellers missing core `M`/`L` sizes even if `S`/`XL` still have stock.
3. **Best-Seller Per-Size Reorder Quantity Engine (`S / M / L / XL`):**
   - Ranks best sellers by 30d/90d units sold, revenue, and abandoned-cart demand.
   - Calculates exact per-size reorder quantities by blending **GRPHX's real historical size-share %** (weighted heavily once a SKU has ≥ 8 orders) with the **Indian Streetwear Size Curve** (`S: 15% · M: 30% · L: 35% · XL: 20%`, dynamically re-normalized to each garment's actual size run), then subtracting current stock on hand per size so you never over-order slow sizes.

## Core Commands
```bash
# Run live Shopify inventory audit, <2 low-stock alerts & S/M/L/XL reorder sheet
python3 .agents/skills/grphx-inventory-agent/scripts/inventory_agent.py

# Customize threshold, cover window (days), or minimum factory reorder batch
python3 .agents/skills/grphx-inventory-agent/scripts/inventory_agent.py --threshold 2 --cover-days 45 --min-batch 20
```

## Required Shopify Scopes (`.env.shopify`)
- Uses `GRPHX Recovery Agent` (`SHOPIFY_CLIENT_ID` + `SHOPIFY_CLIENT_SECRET` in `.env.shopify`) with scopes:
  `read_products,read_inventory,read_orders,read_checkouts,read_customers`
