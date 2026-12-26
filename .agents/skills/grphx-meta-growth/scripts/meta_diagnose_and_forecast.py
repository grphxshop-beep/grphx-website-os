#!/usr/bin/env python3
"""
GRPHX Meta Growth Agent — Diagnostics Engine & 30/60/90-Day Profit Forecaster.

Evaluates what is working vs. not working per ad using international luxury-streetwear
India + global D2C funnel benchmarks, calculates true RTO-adjusted Break-Even ROAS,
and outputs a clean Markdown executive report + 30/60/90-day forecast.

Usage:
  1. Diagnose real pulled insights:
     python3 .agents/skills/grphx-meta-growth/scripts/meta_diagnose_and_forecast.py \
       --input scratch/meta_reports/latest_insights.json \
       --aov 3200 --cogs-pct 35 --cod-pct 35 --rto-pct 15 --ship-cost 140

  2. Run a baseline forecast simulation before connecting Meta API:
     python3 .agents/skills/grphx-meta-growth/scripts/meta_diagnose_and_forecast.py \
       --simulate --monthly-budget 100000 --aov 3200 --cogs-pct 35 --cod-pct 35 --rto-pct 15
"""
import argparse
import datetime as dt
import json
import os
import sys


# International luxury streetwear India benchmarks (adjustable via flags)
BENCH = {
    "thumbstop_good": 28.0,   # % 3s video views / impressions
    "hold_good": 20.0,        # % ThruPlays / 3s views
    "ctr_good": 1.20,         # % Outbound CTR
    "lpv_ratio_good": 70.0,   # % Landing Page Views / Outbound Clicks
    "atc_rate_good": 5.5,     # % Add to Cart / LPV
    "freq_fatigue": 3.2,      # Ad frequency fatigue threshold
}


def pct(num, den):
    return (100.0 * num / den) if den > 0 else 0.0


def calc_unit_economics(aov, cogs_pct, cod_pct, rto_pct, ship_cost, pg_pct=2.2, gst_included=True):
    """
    Computes true Indian D2C delivered contribution margin per gross order,
    accounting for COD RTO leakage and forward+reverse shipping on RTO orders.
    """
    cod_frac = cod_pct / 100.0
    rto_frac = rto_pct / 100.0
    effective_rto = cod_frac * rto_frac          # % of ALL orders that return undelivered
    delivered_frac = 1.0 - effective_rto

    # Net revenue realized per gross order (after RTO; GST excluded for net margin check if gst_included)
    gross_delivered_rev = aov * delivered_frac
    # Assume blended 12% GST embedded in MRP for apparel >= 1000 INR
    gst_rate = 0.12 if gst_included else 0.0
    net_ex_gst_rev = gross_delivered_rev / (1.0 + gst_rate)

    cogs = aov * (cogs_pct / 100.0) * delivered_frac
    forward_ship = ship_cost
    reverse_rto_ship = ship_cost * 0.85 * effective_rto
    pg_fee = aov * (1.0 - cod_frac) * (pg_pct / 100.0)
    cod_fee = 45.0 * cod_frac * delivered_frac

    contribution_before_ads = net_ex_gst_rev - cogs - forward_ship - reverse_rto_ship - pg_fee - cod_fee
    cm_pct_of_gross = (contribution_before_ads / aov) if aov > 0 else 0.0
    breakeven_roas = (aov / contribution_before_ads) if contribution_before_ads > 0 else 99.0
    max_cpa = max(0.0, contribution_before_ads)

    return {
        "aov": aov,
        "effective_rto_pct": round(effective_rto * 100, 1),
        "delivered_pct": round(delivered_frac * 100, 1),
        "contribution_before_ads": round(contribution_before_ads, 0),
        "cm_pct_of_gross": round(cm_pct_of_gross * 100, 1),
        "breakeven_roas": round(breakeven_roas, 2),
        "target_scale_roas": round(breakeven_roas * 1.35, 2),
        "max_cpa": round(max_cpa, 0),
        "target_cpa": round(max_cpa / 1.35, 0),
    }


def diagnose_ad(ad, ue):
    spend = ad["spend"]
    impr = ad["impressions"]
    clicks = ad["outbound_clicks"]
    lpv = ad["landing_page_views"]
    atc = ad["add_to_cart"]
    ic = ad["initiate_checkout"]
    purch = ad["purchases"]
    rev = ad["purchase_value"]
    freq = ad["frequency"]

    cpm = (spend / impr * 1000.0) if impr else 0.0
    ctr = pct(clicks, impr)
    thumbstop = pct(ad["video_3s_views"], impr)
    hold = pct(ad["video_thruplays"], ad["video_3s_views"])
    lpv_ratio = pct(lpv, clicks)
    atc_rate = pct(atc, lpv if lpv else clicks)
    roas = (rev / spend) if spend > 0 else 0.0
    cpa = (spend / purch) if purch > 0 else 0.0

    # Verdict logic
    reasons = []
    if impr < 600 and spend < ue["target_cpa"] * 0.6:
        verdict = "HOLD (LEARNING)"
        reasons.append("Insufficient data — let reach >= 1,000 impressions before judging.")
    elif roas >= ue["target_scale_roas"] and purch >= 2:
        if freq >= BENCH["freq_fatigue"]:
            verdict = "REFRESH CREATIVE"
            reasons.append(f"Profitable ({roas:.2f}x ROAS) but Frequency {freq:.1f} signals fatigue — duplicate with new hook/first 3s.")
        else:
            verdict = "SCALE (+15-20%)"
            reasons.append(f"Strong profitable winner ({roas:.2f}x ROAS vs {ue['breakeven_roas']:.2f}x break-even, {purch} orders).")
    elif roas >= ue["breakeven_roas"] and purch >= 1:
        verdict = "HOLD & OPTIMIZE"
        reasons.append(f"Above break-even ({roas:.2f}x ROAS) — monitor 48h or test stronger PDP/prepaid hook to push past {ue['target_scale_roas']:.2f}x.")
    elif spend >= ue["max_cpa"] * 1.4 and purch == 0 and atc <= 1:
        verdict = "KILL"
        reasons.append(f"Spent {ad['currency']} {spend:,.0f} (>1.4x max CPA) with 0 purchases and minimal ATC intent.")
    elif ctr >= BENCH["ctr_good"] and ((lpv > 0 and lpv_ratio < BENCH["lpv_ratio_good"]) or atc_rate < BENCH["atc_rate_good"]):
        verdict = "FIX LANDING PAGE"
        if lpv > 0 and lpv_ratio < BENCH["lpv_ratio_good"]:
            reasons.append(f"Good CTR ({ctr:.2f}%) but weak LPV/Click ({lpv_ratio:.0f}%) — check page load speed & Pixel firing.")
        else:
            reasons.append(f"Strong ad click intent (CTR {ctr:.2f}%) but weak ATC rate ({atc_rate:.1f}%) — tighten PDP offer/size chart/trust.")
    elif ctr < 0.85 and spend >= ue["target_cpa"]:
        verdict = "KILL / RE-HOOK"
        reasons.append(f"Low Outbound CTR ({ctr:.2f}%) — creative hook isn't stopping scroll.")
    else:
        verdict = "WATCH (48H)"
        reasons.append(f"Early signal: ROAS {roas:.2f}x, CTR {ctr:.2f}%, {atc} ATC, {ic} IC.")

    if ad["video_3s_views"] > 0 and thumbstop < BENCH["thumbstop_good"]:
        reasons.append(f"Hook rate {thumbstop:.1f}% (<{BENCH['thumbstop_good']:.0f}% target): tighten first 2s visual contrast.")

    return {
        "name": ad["ad_name"] or ad["adset_name"] or ad["campaign_name"] or "Unnamed Ad",
        "campaign": ad["campaign_name"],
        "spend": spend,
        "cpm": cpm,
        "ctr": ctr,
        "thumbstop": thumbstop,
        "hold": hold,
        "lpv_ratio": lpv_ratio,
        "atc": atc,
        "purchases": purch,
        "rev": rev,
        "roas": roas,
        "cpa": cpa,
        "freq": freq,
        "verdict": verdict,
        "reason": " ".join(reasons),
    }


def build_forecast(monthly_budget, ue, base_roas=None, currency="INR", repeat_rev_pct=20.0):
    """
    30 / 60 / 90-day Conservative / Base / Scale full-funnel forecast.
    Models Paid Meta Ads revenue PLUS Organic IG + WhatsApp/Email retention revenue
    to output true Blended MER and total net contribution profit.
    """
    b_roas = base_roas if (base_roas and base_roas >= 1.2) else round(max(ue["breakeven_roas"] * 1.25, 2.8), 2)
    ret_share = max(0.0, min(0.60, repeat_rev_pct / 100.0))
    # Total revenue = paid_rev / (1 - ret_share)
    total_mult = 1.0 / (1.0 - ret_share) if ret_share < 0.95 else 1.0
    scenarios = [
        ("Conservative (Protect Margin)", 0.75, max(1.6, b_roas * 0.85), [1.0, 1.05, 1.10]),
        ("Base (Steady Editorial Growth)", 1.00, b_roas, [1.0, 1.25, 1.50]),
        ("Scale (Hero SKU Push + UAE/UK Test)", 1.50, max(1.8, b_roas * 0.92), [1.0, 1.35, 1.75]),
    ]
    rows = []
    for label, mult, roas, growth in scenarios:
        m1_spend = monthly_budget * mult * growth[0]
        m2_spend = monthly_budget * mult * growth[1]
        m3_spend = monthly_budget * mult * growth[2]
        tot_spend_90 = m1_spend + m2_spend + m3_spend

        # 30d Paid + Retention/Organic
        m1_paid_rev = m1_spend * roas
        m1_tot_rev = m1_paid_rev * total_mult
        m1_ret_rev = m1_tot_rev - m1_paid_rev
        m1_mer = (m1_tot_rev / m1_spend) if m1_spend else 0.0
        m1_orders = int(round(m1_tot_rev / ue["aov"])) if ue["aov"] else 0
        m1_profit = (m1_orders * ue["contribution_before_ads"]) - m1_spend

        # 90d Paid + Retention/Organic
        q_paid_rev = tot_spend_90 * roas
        q_tot_rev = q_paid_rev * total_mult
        q_orders = int(round(q_tot_rev / ue["aov"])) if ue["aov"] else 0
        q_profit = (q_orders * ue["contribution_before_ads"]) - tot_spend_90

        rows.append({
            "scenario": label,
            "roas": round(roas, 2),
            "mer": round(m1_mer, 2),
            "m1_spend": round(m1_spend),
            "m1_orders": m1_orders,
            "m1_paid_rev": round(m1_paid_rev),
            "m1_ret_rev": round(m1_ret_rev),
            "m1_tot_rev": round(m1_tot_rev),
            "m1_profit": round(m1_profit),
            "q_spend": round(tot_spend_90),
            "q_orders": q_orders,
            "q_tot_rev": round(q_tot_rev),
            "q_profit": round(q_profit),
            "currency": currency,
        })
    return rows


def render_markdown(payload, diagnosed, ue, forecast_rows, monthly_budget):
    cur = payload.get("currency", "INR")
    sym = "₹" if cur == "INR" else f"{cur} "
    lines = []
    lines.append(f"# GRPHX Meta Growth & Forecast Report ({dt.date.today().isoformat()})")
    lines.append("")
    lines.append(f"- **Data Source:** `{payload.get('source', 'simulation')}`")
    lines.append(f"- **Positioning:** International luxury streetwear operating from India (`www.grphx.in`)")
    lines.append("")
    lines.append("## 1. Unit Economics & True Break-Even Guardrails")
    lines.append("| Metric | Value | Notes |")
    lines.append("|---|---|---|")
    lines.append(f"| Average Order Value (AOV) | {sym}{ue['aov']:,.0f} | Blended cart value |")
    lines.append(f"| Effective RTO Rate | {ue['effective_rto_pct']}% | Delivered rate: **{ue['delivered_pct']}%** |")
    lines.append(f"| Contribution Before Ads | {sym}{ue['contribution_before_ads']:,.0f} / order | {ue['cm_pct_of_gross']}% net margin after GST, COGS, shipping, PG & RTO |")
    lines.append(f"| **True Break-Even ROAS** | **{ue['breakeven_roas']:.2f}x** | Max allowable CPA: **{sym}{ue['max_cpa']:,.0f}** |")
    lines.append(f"| **Target Scaling ROAS** | **{ue['target_scale_roas']:.2f}x** | Target CPA for profitable scale: **{sym}{ue['target_cpa']:,.0f}** |")
    lines.append("")

    if diagnosed:
        tot_spend = sum(d["spend"] for d in diagnosed)
        tot_rev = sum(d["rev"] for d in diagnosed)
        tot_purch = sum(d["purchases"] for d in diagnosed)
        tot_roas = (tot_rev / tot_spend) if tot_spend else 0.0
        lines.append("## 2. What's Working vs. What's Not (Ad-Level Diagnostics)")
        lines.append(f"**Account Rollup:** Spend `{sym}{tot_spend:,.0f}` · Purchases `{tot_purch}` · Revenue `{sym}{tot_rev:,.0f}` · Blended Meta ROAS `{tot_roas:.2f}x`")
        lines.append("")
        lines.append("| Ad / Creative | Spend | CTR | Hook% | ATC | Orders | ROAS | Freq | Verdict | Action |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
        for d in sorted(diagnosed, key=lambda x: x["spend"], reverse=True):
            lines.append(
                f"| {d['name'][:36]} | {sym}{d['spend']:,.0f} | {d['ctr']:.2f}% | {d['thumbstop']:.0f}% | "
                f"{d['atc']} | {d['purchases']} | {d['roas']:.2f}x | {d['freq']:.1f} | **{d['verdict']}** | {d['reason']} |"
            )
        lines.append("")
    else:
        lines.append("## 2. Live Ad Diagnostics")
        lines.append("> Running in **baseline simulation mode** (no live Meta API snapshot passed yet). Connect `.env.meta` or export a Meta Ads Manager CSV to activate automated Scale / Hold / Refresh / Kill ad verdicts.")
        lines.append("")

    lines.append(f"## 3. 30-Day & 90-Day Full-Funnel Forecast (Base Monthly Meta Budget: {sym}{monthly_budget:,.0f})")
    lines.append("| Scenario | Meta ROAS | Blended MER | 30d Spend | 30d Orders | 30d Paid Rev | 30d Organic+Retention Rev | 30d Total Rev | 30d Net Profit | 90d Total Rev | 90d Net Profit |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in forecast_rows:
        lines.append(
            f"| **{r['scenario']}** | {r['roas']:.2f}x | **{r['mer']:.2f}x** | {sym}{r['m1_spend']:,.0f} | {r['m1_orders']} | "
            f"{sym}{r['m1_paid_rev']:,.0f} | {sym}{r['m1_ret_rev']:,.0f} | {sym}{r['m1_tot_rev']:,.0f} | **{sym}{r['m1_profit']:,.0f}** | "
            f"{sym}{r['q_tot_rev']:,.0f} | **{sym}{r['q_profit']:,.0f}** |"
        )
    lines.append("")
    lines.append("### Key Levers to Beat Forecast")
    lines.append("1. **Prepaid Incentive (Silent Luxury):** Offer complimentary priority shipping or a subtle ₹150–₹200 prepaid privilege at checkout to cut COD% from 35% → 15%, directly lifting net profit without discounting MRP.")
    lines.append("2. **4:5 Studio Video Creative Cadence:** Rotate 3–4 new 4:5 lookbook hooks every 14 days from `assets/grphx-pdp-*.mp4` (test Opening Silhouette vs. Fabric Detail Macro vs. Dual-Model Unisex Jeans cuts).")
    lines.append("3. **Inventory Velocity Guardrail:** Keep at least 21 days of stock cover on top-scaling SKUs (or switch cleanly to Pre-Order messaging before stockout so ROAS momentum never resets learning).")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="GRPHX Meta Ads Diagnostics & 30/60/90-Day Forecaster")
    ap.add_argument("--input", default="", help="Path to JSON snapshot from meta_pull_insights.py")
    ap.add_argument("--simulate", action="store_true", help="Run baseline forecast simulation without live insights")
    ap.add_argument("--monthly-budget", type=float, default=100000.0, help="Base monthly Meta ad spend (INR)")
    ap.add_argument("--aov", type=float, default=3200.0, help="Average order value (INR)")
    ap.add_argument("--cogs-pct", type=float, default=35.0, help="Landed product COGS percent of MRP")
    ap.add_argument("--cod-pct", type=float, default=35.0, help="Percent of orders on Cash on Delivery")
    ap.add_argument("--rto-pct", type=float, default=15.0, help="Percent of COD orders returning undelivered (RTO)")
    ap.add_argument("--ship-cost", type=float, default=140.0, help="Average forward shipping cost per order (INR)")
    ap.add_argument("--repeat-rev-pct", type=float, default=20.0, help="Percent of total store revenue from Organic IG + WhatsApp/Email retention")
    ap.add_argument("--out", default="scratch/meta_reports/latest_report.md", help="Output Markdown report path")
    args = ap.parse_args()

    ue = calc_unit_economics(args.aov, args.cogs_pct, args.cod_pct, args.rto_pct, args.ship_cost)

    if args.input and os.path.exists(args.input):
        with open(args.input, "r", encoding="utf-8") as f:
            payload = json.load(f)
        diagnosed = [diagnose_ad(ad, ue) for ad in payload.get("ads", [])]
        tot_spend = sum(d["spend"] for d in diagnosed)
        tot_rev = sum(d["rev"] for d in diagnosed)
        live_roas = (tot_rev / tot_spend) if tot_spend > 0 else None
        days = payload.get("days") or 14
        monthly_budget = (tot_spend / days * 30.0) if (tot_spend > 0 and args.monthly_budget == 100000.0) else args.monthly_budget
    elif args.simulate:
        payload = {"source": "baseline_simulation", "currency": "INR", "ads": []}
        diagnosed = []
        live_roas = None
        monthly_budget = args.monthly_budget
    else:
        print("ERROR: Provide --input <insights.json> or --simulate.", file=sys.stderr)
        sys.exit(2)

    forecast_rows = build_forecast(monthly_budget, ue, base_roas=live_roas, currency=payload.get("currency", "INR"), repeat_rev_pct=args.repeat_rev_pct)
    md = render_markdown(payload, diagnosed, ue, forecast_rows, monthly_budget)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)

    print(md)
    print(f"REPORT SAVED: {args.out}")


if __name__ == "__main__":
    main()
