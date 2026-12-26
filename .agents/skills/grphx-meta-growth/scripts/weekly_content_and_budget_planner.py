#!/usr/bin/env python3
"""
GRPHX Weekly Content, Collab & Andromeda Budget Planner.

Synthesizes:
  - Live Shopify catalog (16 THE RESET SKUs: In-Stock vs 1st Jan Pre-Order)
  - Latest Meta Ads performance (if available)
  - Live IG Organic Insights (if available)
  - Competitor Outlier Radar

Outputs TWO executable weekly plans:
  1. scratch/meta_reports/WEEKLY_CONTENT_AND_COLLAB_PLAN.md
  2. scratch/meta_reports/AD_BUDGET_AND_ANDROMEDA_PLAN.md
"""
import argparse
import datetime as dt
import json
import os


def read_json(path):
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def compute_breakeven_roas(aov, cogs_pct=35.0, cod_pct=25.0, rto_pct=15.0, gst_pct=12.0, ship_fwd=110.0, ship_rev=90.0):
    net_rev = aov / (1.0 + gst_pct / 100.0)
    cogs = aov * (cogs_pct / 100.0)
    gw_fee = aov * 0.02 * (1.0 - cod_pct / 100.0)
    rto_rate = (cod_pct / 100.0) * (rto_pct / 100.0)
    delivered_frac = max(0.5, 1.0 - rto_rate)
    # Expected contribution per placed order
    expected_margin = delivered_frac * (net_rev - cogs - gw_fee - ship_fwd) - rto_rate * (ship_fwd + ship_rev)
    margin_pct = max(0.05, expected_margin / aov)
    be_roas = round(1.0 / margin_pct, 2)
    target_cpa = int(expected_margin * 0.72)  # leaves ~28% net contribution buffer
    return be_roas, round(margin_pct * 100.0, 1), target_cpa


def main():
    ap = argparse.ArgumentParser(description="Generate GRPHX Weekly Content, Collab & Andromeda Budget Plans")
    ap.add_argument("--catalog", default="scratch/meta_reports/shopify_catalog.json")
    ap.add_argument("--insights", default="scratch/meta_reports/latest_insights.json")
    ap.add_argument("--ig", default="scratch/meta_reports/ig_organic_latest.json")
    ap.add_argument("--out-content", default="scratch/meta_reports/WEEKLY_CONTENT_AND_COLLAB_PLAN.md")
    ap.add_argument("--out-budget", default="scratch/meta_reports/AD_BUDGET_AND_ANDROMEDA_PLAN.md")
    args = ap.parse_args()

    today = dt.date.today()
    # Calculate days to upcoming 1st Jan
    jan1 = dt.date(today.year + 1, 1, 1) if today.month >= 11 else dt.date(today.year, 1, 1)
    days_to_jan1 = (jan1 - today).days

    cat = read_json(args.catalog)
    products = cat.get("products", [])
    in_stock = [p for p in products if not p.get("is_preorder") and p.get("avail_variants", 0) > 0]
    pre_order = [p for p in products if p.get("is_preorder")]

    ins = read_json(args.insights)
    meta_rows = ins.get("ads") or ins.get("rows") or []
    total_spend = sum(float(r.get("spend", 0) or 0) for r in meta_rows)
    total_purchases = sum(int(r.get("purchases", 0) or 0) for r in meta_rows)

    ig = read_json(args.ig)
    ig_connected = (ig.get("mode") == "live_ig_graph_api")
    ig_winners = [m for m in ig.get("media", []) if m.get("promote_to_paid")]

    # Determine growth stage automatically
    if total_purchases >= 20:
        stage = "STAGE 1 — CONTROLLED PROFITABLE SCALE"
        rec_daily_inr = "₹2,500 – ₹4,500 / day"
        rec_monthly_inr = "₹75,000 – ₹1,35,000 / mo"
    elif days_to_jan1 > 7 and total_purchases < 5:
        stage = f"STAGE 0A — PRE-1ST-JAN ORGANIC & WAITLIST BUILD ({days_to_jan1} days to 1st Jan)"
        rec_daily_inr = "₹0 (Organic Trial Reels) OR ₹800–₹1,200/day strictly on In-Stock Hero SKUs when ready"
        rec_monthly_inr = "₹0 – ₹30,000 / mo (strict validation cap)"
    else:
        stage = "STAGE 0B — FIRST 20 SALES VALIDATION"
        rec_daily_inr = "₹1,000 – ₹1,500 / day"
        rec_monthly_inr = "₹30,000 – ₹45,000 / mo"

    # Break-even ROAS math for In-Stock (₹1,799 AOV) vs Blended Drop (₹2,800 AOV)
    be_instock, m_instock, cpa_instock = compute_breakeven_roas(1799, cogs_pct=35, cod_pct=30, rto_pct=15)
    be_preorder, m_preorder, cpa_preorder = compute_breakeven_roas(2800, cogs_pct=35, cod_pct=0, rto_pct=0)

    os.makedirs(os.path.dirname(args.out_content), exist_ok=True)

    # 1. WEEKLY CONTENT, POSTING & COLLAB PLAN
    content_lines = [
        f"# GRPHX — Weekly IG & FB Content, Posting & Collab Plan ({today.isoformat()})",
        "",
        f"> **Active Catalog:** `{len(in_stock)}` In-Stock SKUs · `{len(pre_order)}` Pre-Order SKUs (**Launching 1st Jan** — `{days_to_jan1} days` away)  ",
        f"> **IG Organic Feed:** `{'Live @grphx.in data connected' if ig_connected else '2026 Luxury Streetwear Calibrated Windows (connect IG Graph API to auto-tune)'}`",
        "",
        "## 1. Exact 7-Day Posting Calendar (Instagram + Native Facebook Reels Cross-Post)",
        "",
        "| Day | Best Time (IST) | Surface & Format | Featured GRPHX Piece | 0–3s Visual Hook (Designed for Watch Time & DM Shares) | Primary Goal & CTA |",
        "| :--- | :---: | :--- | :--- | :--- | :--- |",
        "| **Mon** | `19:00 IST` | **IG Trial Reel** *(cold test)* + FB Reel | **Contrast Stitch Trackpant** *(Black & Off-White — In Stock)* | Tight ankle-to-knee walk on concrete showing 330 GSM drape + black↔off-white match cut at 1.5s. Text: `330 GSM. TWO MONOCHROMES.` | **Sends/Reach** (Share to friend). CTA: *In stock — ships in 48 hrs.* |",
        "| **Tue** | `19:30 IST` | **Main Grid Reel** + Stories (4 frames) | **Sculptural Barrel Jeans** *(1st Jan Pre-Order)* | Camera tilts slowly up crescent mid-thigh seam & pooling hem (`~800g` rigid denim). Text: `ARCHITECTURE IN DENIM. 01.01.` | **Waitlist Leads.** CTA: *Pre-order 5% off or join 1st Jan WhatsApp Notify list.* |",
        "| **Wed** | `18:45 IST` | **Editorial Carousel (6 slides)** | **Human Hardware — Distressed Cotton Cap** *(1 Black, 1 White)* | Slide 1: High-contrast KAI/NYRA frayed visor close-up (`OBJECT 01`). Slides 2–5: Both colourways + fit specs (`54–60 cm`). Slide 6: `2 PIECES LEFT.` | **Save Rate + Scarcity Sales.** CTA: *Shop Human Hardware in bio.* |",
        "| **Thu** | `19:30 IST` | **IG Trial Reel** *(cold test)* + FB Reel | **4-Pocket Utility Shirt** *(White & Black — 1st Jan)* | Snap-button ASMR close-up on 3D bellows pockets → boxy drop-shoulder silhouette reveal. Text: `ZERO LOGOS. PURE STRUCTURE.` | **Watch-Time Completion (`>=45%`).** CTA: *Launching 1st Jan — Notify Me link in bio.* |",
        "| **Fri** | `19:00 IST` | **Collab Reel (Co-Authored)** + FB Reel | **Front-Zip Sports Bra + Cropped Bomber Shrug + Sculptural Trackpant** | Full 3-piece studio look styling sequence (layering shrug over front-zip bra + triple-stripe wide pant). | **Non-Follower Reach (2x–5x via Collab).** CTA: *Complete the Reset look — 1st Jan.* |",
        "| **Sat** | `12:00 IST` | **Main Grid Reel** + Story Fit Poll | **Double-Waist Stripe Cutout Jeans** *(Ice Blue — 1st Jan)* | Reveal double elasticated waistband → raw frayed outer-leg stripe cutout in natural daylight. Text: `BUILT FOR MOVEMENT.` | **DM Shares + Pre-Orders.** CTA: *5% off prepaid pre-orders open.* |",
        "| **Sun** | `12:30 IST` | **Editorial Carousel (5 slides)** + Weekly Waitlist Story | **The Reset — Full Lookbook Pairings** *(Signature Tee + Zip-Hem Trackpant + Cap)* | Slide 1: `THE RESET / CHAPTER 001`. Slides 2–4: 3 complete monochrome fits (`Pair It With`). Slide 5: `1ST JAN DROP — JOIN WHATSAPP EARLY ACCESS.` | **Saves + WhatsApp Waitlist Capture.** |",
        "",
        "## 2. How to Maximize Organic Reach in 2026 (Zero Ad Spend)",
        "1. **Use Instagram Trial Reels 2–3×/week:** Test bold 7–11s visual hooks with *cold non-followers first*. Only push a Trial Reel to your main grid if it beats **1.5% Sends/Reach** or **45% Watch-Time Completion**.",
        "2. **Engineer Every Caption for DM Shares (`Sends/Reach`):** End styling Reels with quiet luxury share triggers (e.g., *\"Send this to someone who refuses basic fits.\"* or *\"Which colourway — Black or Off-White?\"*) — never spammy engagement bait.",
        "3. **Mandatory Facebook Reels Cross-Posting:** Toggle *Recommend on Facebook* / cross-post every Reel natively to your GRPHX Facebook Page — captures free incremental reach across Indian Tier-1/2 buyers.",
        "4. **Stories Conversion Loop (Daily 3–5 Frames):** Frame 1 = raw fit/detail video; Frame 2 = quick poll (`BLACK` vs `OFF-WHITE`); Frame 3 = exact GSM/fabric spec; Frame 4 = clean link sticker to PDP (`www.grphx.in`).",
        "5. **Comment-to-DM Keyword Automation (Phase 2 — Interakt):** Once Reels cross 5K+ organic views, switch on Interakt (`₹999/mo`) so commenting `JAN1` or `RESET` auto-DMs the exact product + 1st Jan Notify link (boosts both comments & DM signals!).",
        "",
        "## 3. Weekly Creator & Collaboration Seeding Engine",
        "- **Target Tier:** Micro-creators (`5K – 35K` followers) in **Mumbai, Delhi NCR, Bangalore, Pune, Hyderabad** — specifically: indie fashion stylists, sneaker reviewers, contemporary dancers, underground musicians, and editorial photographers.",
        "- **Deal Structure (Zero Upfront Cash Burn):** Gift 1 In-Stock hero piece (*Contrast Stitch Trackpant* or *Signature Tee*) + unique **10% affiliate code** + **mandatory Instagram Collab Post** (appears on both grids simultaneously).",
        "- **Weekly Outreach Quota:** DM **10 curated creators every Monday** (aim for 2–3 accepted collabs/month).",
        "",
        "### Copy-Paste Luxury Collab Outreach DM",
        "> *\"Hey [Name] — love the proportion and tone in your recent [specific post]. We're building GRPHX (www.grphx.in), an architectural streetwear house out of India (330 GSM wide-leg trackpants, sculptural barrel denim, zero-logo heavy basics). Would love to send you a piece from THE RESET to style your way and co-author a clean editorial Reel together. Which size do you wear?\"*",
        "",
    ]
    if ig_winners:
        content_lines.extend([
            "## 4. Live `@grphx.in` Organic Winners Ready to Promote into Paid Ads",
            "| Date | Format | Views | Outlier | Sends/Reach | Save Rate | Link |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
        ])
        for w in ig_winners[:5]:
            content_lines.append(
                f"| {w['timestamp_ist']} | {w['type']} | {w['views']:,} | {w['outlier_score']}x | "
                f"{w['sends_per_reach_pct']}% | {w['save_rate_pct']}% | [View]({w['permalink']}) |"
            )
        content_lines.append("")

    with open(args.out_content, "w", encoding="utf-8") as f:
        f.write("\n".join(content_lines))

    # 2. AD BUDGET & META ANDROMEDA PLAN
    budget_lines = [
        f"# GRPHX — Ad Budget & Meta Andromeda Creative Plan ({today.isoformat()})",
        "",
        f"> **Detected Stage:** **`{stage}`**  ",
        f"> **Recommended Spend:** **`{rec_daily_inr}`** (`{rec_monthly_inr}`)  ",
        f"> **Last Pulled Meta Spend / Purchases:** `₹{total_spend:,.0f}` spend / `{total_purchases}` purchases",
        "",
        "## 1. True Unit Economics & Break-Even Guardrails (After 12% GST + Shipping + RTO)",
        "",
        "| Product Tier | Example Hero SKUs | Avg AOV | COD / RTO | True Margin % | Break-Even ROAS | Max Target CPA |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
        f"| **In-Stock Core (Ready in 48 hrs)** | Contrast Stitch Trackpant (`₹1,799`), Zip-Hem Trackpant (`₹1,799`), Distressed Cap (`₹1,699`) | ₹1,799 | 30% COD / 15% RTO | **{m_instock}%** | **{be_instock}x** | **₹{cpa_instock}** |",
        f"| **Pre-Order 1st Jan (Prepaid Only, 0% RTO)** | Barrel Jeans (`₹4,799`), Stripe Cutout Jeans (`₹4,999`), Utility Shirt (`₹2,499`), Bomber Shrug (`₹2,499`) | ₹2,800 | **0% COD / 0% RTO** | **{m_preorder}%** | **{be_preorder}x** | **₹{cpa_preorder}** |",
        "",
        "> **Why Prepaid-Only Pre-Orders Are a Superpower:** Eliminating COD drops your break-even ROAS from **`"
        f"{be_instock}x`** down to **`{be_preorder}x`** and gives you **`₹{cpa_preorder}`** of profitable CPA headroom per order.",
        "",
        "## 2. Exact Budget Split When You Turn Ads Back On (Meta Andromeda Architecture)",
        "",
        "Under Meta's 2026 **Andromeda** retrieval engine, **creative diversity IS your audience targeting**. Never split ₹1,000–₹1,500/day across 5 tiny ad sets or minor headline tweaks.",
        "",
        "- **Campaign 1 (`80%` of budget — e.g., ₹1,000–₹1,200/day):** `Sales — Conversions (Purchase)` · **CBO** · **1 Broad Ad Set** (`India — Tier-1 Metros + Top 15 Cities`, Age `18–34`, Advantage+ Placements, zero narrow interest stacking).",
        "- **Campaign 2 (`20%` of budget — e.g., ₹250–₹300/day, once traffic builds):** `Retargeting — Warm Engagers + ViewContent + ATC (30d)` featuring *1st Jan Launch Reminder*, *Size/Fit Confidence*, and *Prepaid 5% Off*.",
        "",
        "### Required 5 Distinct Andromeda Creative Concepts (Launch Together in Campaign 1)",
        "| Slot | Distinct Creative Format | Target Buyer Psychology | Exact GRPHX Asset to Use |",
        "| :---: | :--- | :--- | :--- |",
        "| **01** | **Editorial Studio Lookbook Film (4:5)** | Luxury aesthetic buyers (Represent/Bluorng crowd) | Ready now: `assets/grphx-pdp-contrast-black.mp4` or `grphx-pdp-barrel-jeans.mp4` |",
        "| **02** | **Raw Handheld Fit-Check / Sneaker Stack (9:16)** | Skeptical Indian D2C buyers needing real-life proof | 10s iPhone natural-daylight walk clip (Kai / founder / creator) |",
        "| **03** | **Macro Craft & Fabric Proof (ASMR + Spec Overlay)** | Quality/GSM obsessives | Close-up on `330 GSM` overlock seams, `~800g` barrel denim, or `3D` utility pockets |",
        "| **04** | **High-Contrast Static Editorial Card + Offer** | Fast scrollers & skimmers | White-BG editorial hero + crisp micro-type: `CONTRAST STITCH TRACKPANT · 330 GSM · ₹1,799 · SHIPS 48 HRS` |",
        "| **05** | **Split-Screen / 2-Colourway Showcase** | Choice & repeat-look buyers | Black vs. Off-White Contrast Stitch Trackpant side-by-side (`2 COLOURS. 1 SILHOUETTE.`) |",
        "",
        "## 3. Non-Negotiable Kill / Hold / Scale Rules (Automated Weekly Check)",
        "- **KILL (Pause Immediately):** Any ad spending **`>= 1.5x Target CPA`** (e.g., `₹850+` on in-stock or `₹1,600+` on pre-order) with **`0` purchases** AND **Add-to-Cart cost > ₹250**; OR Link CTR `< 1.0%` after 2,000 impressions.",
        "- **FIX LANDING PAGE (Don't Kill Creative Yet):** High CTR (`>= 1.8%`) and strong Hook Rate (`>= 28%`) with cheap CPC, but `< 4%` Add-to-Cart rate → inspect sizing clarity, pricing framing, or mobile speed on that exact PDP.",
        "- **HOLD (Let Andromeda Learn):** Spend `< 1.0x Target CPA` and `< 72 hours` live — never panic-edit inside the first 3 days.",
        "- **SCALE (+15% to +20% every 48–72 hrs):** Proven ROAS **`>= Break-Even ROAS + 0.5x`** across 5+ purchases with stable frequency `< 2.5`.",
        "",
    ]
    with open(args.out_budget, "w", encoding="utf-8") as f:
        f.write("\n".join(budget_lines))

    print(f"WEEKLY CONTENT PLAN READY: {args.out_content}")
    print(f"AD BUDGET PLAN READY: {args.out_budget}")


if __name__ == "__main__":
    main()
