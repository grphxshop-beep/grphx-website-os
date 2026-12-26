---
name: grphx-trend-intelligence-agent
description: GRPHX Autonomous Garment Industry Future Trends & Viral Reel Intelligence Agent (Live Streetwear RSS/Fashion Feeds + Apify Competitor Viral Outlier Reels + Shopify Catalog Mapping + Cloud Qwen 3.8 27B Forecast). Use whenever the user asks about upcoming garment/streetwear trends, future silhouettes/fabrics/colors for GRPHX drops, or what Reel formats are trending right now to bring high organic views.
---

# GRPHX Autonomous Garment Future Trends & Viral Reel Intelligence Agent

## What This Agent Does
1. **Live Industry Signal Harvesting (₹0 Cost):**
   - Pulls live headlines & editorial feeds from global & Indian streetwear sources (Hypebeast, Highsnobiety, Vogue Business / fashion RSS, Reddit `r/streetwear` & `r/streetwearstartup` hot discussions) + your own live **Apify Competitor Outlier Radar** (`scratch/meta_reports/competitor_outlier_radar.json`) + your live **GRPHX Shopify catalog** (`inventory_latest.json`).
2. **Future Garment Industry Forecast (Next 30–180 Days · India + Global):**
   - Silhouettes & Proportions, Fabrics/GSM/Washes, Color Palettes, and **Next-Drop GRPHX Capsule Recommendations**.
3. **High-View Viral Reel Formats & Shot-by-Shot Blueprints:**
   - Identifies the exact Reel archetypes getting massive non-follower reach & DM shares right now — with **0–3s hook, shot list, audio vibe, and exact GRPHX SKU mapping**.
4. **History & Studio OS Integration:**
   - Saves weekly snapshots to SQLite (`scratch/trend_reports/trend_history.db`), renders `TREND_AND_REEL_INTELLIGENCE_REPORT.md` + `trend_latest.json`, and displays live in **`14 / Trend & Reel Radar`** on `http://127.0.0.1:8790`.

## Usage
```bash
python3 .agents/skills/grphx-trend-intelligence-agent/scripts/trend_intel_agent.py
```
