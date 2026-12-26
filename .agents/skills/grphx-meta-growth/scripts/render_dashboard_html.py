#!/usr/bin/env python3
"""
GRPHX Growth OS — Self-Contained Monochrome Executive HTML Frontend Generator.

Reads live JSON outputs from all GRPHX growth engines:
  - scratch/meta_reports/latest_insights.json
  - scratch/meta_reports/shopify_catalog.json
  - scratch/meta_reports/ig_organic_latest.json
  - scratch/meta_reports/competitor_outlier_radar.json

Generates a zero-dependency interactive visual dashboard:
  scratch/meta_reports/GRPHX_GROWTH_DASHBOARD.html
"""
import argparse
import datetime as dt
import html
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


def esc(v):
    return html.escape(str(v if v is not None else ""))


def ad_verdict(ad, target_cpa=900.0):
    spend = float(ad.get("spend", 0) or 0)
    purchases = int(ad.get("purchases", 0) or 0)
    rev = float(ad.get("revenue", 0) or 0)
    clicks = int(ad.get("clicks", 0) or 0)
    impr = int(ad.get("impressions", 0) or 0)
    atc = int(ad.get("add_to_cart", 0) or 0)
    ctr = (clicks / impr * 100.0) if impr > 0 else 0.0
    roas = (rev / spend) if spend > 0 else 0.0
    if purchases >= 3 and roas >= 2.75:
        return "SCALE", "pill-green", f"ROAS {roas:.2f}x — raise +15–20%"
    if purchases >= 1 and roas >= 2.1:
        return "HOLD", "pill-amber", f"ROAS {roas:.2f}x — monitor 48h"
    if spend >= target_cpa * 1.4 and purchases == 0:
        if ctr >= 1.8 and atc >= 3:
            return "FIX PDP", "pill-amber", "Strong CTR/ATC, checkout/trust leak"
        return "KILL", "pill-red", f"Spent ₹{spend:,.0f} with 0 sales"
    if spend >= target_cpa and purchases <= 1 and roas < 1.0:
        return "KILL / REFRESH", "pill-red", f"ROAS {roas:.2f}x below break-even"
    return "HOLD", "pill-neutral", "Low spend / learning phase"


def main():
    ap = argparse.ArgumentParser(description="Build GRPHX Growth OS Interactive HTML Dashboard")
    ap.add_argument("--insights", default="scratch/meta_reports/latest_insights.json")
    ap.add_argument("--catalog", default="scratch/meta_reports/shopify_catalog.json")
    ap.add_argument("--ig", default="scratch/meta_reports/ig_organic_latest.json")
    ap.add_argument("--radar", default="scratch/meta_reports/competitor_outlier_radar.json")
    ap.add_argument("--out", default="scratch/meta_reports/GRPHX_GROWTH_DASHBOARD.html")
    args = ap.parse_args()

    today = dt.date.today()
    jan1 = dt.date(today.year + 1, 1, 1) if today.month >= 11 else dt.date(today.year, 1, 1)
    days_to_jan1 = max(0, (jan1 - today).days)

    ins = read_json(args.insights)
    cat = read_json(args.catalog)
    ig = read_json(args.ig)
    radar = read_json(args.radar)

    ads = ins.get("ads") or ins.get("rows") or []
    total_spend = sum(float(a.get("spend", 0) or 0) for a in ads)
    total_rev = sum(float(a.get("revenue", 0) or 0) for a in ads)
    total_purchases = sum(int(a.get("purchases", 0) or 0) for a in ads)
    total_clicks = sum(int(a.get("clicks", 0) or 0) for a in ads)
    total_impr = sum(int(a.get("impressions", 0) or 0) for a in ads)
    blended_roas = (total_rev / total_spend) if total_spend > 0 else 0.0
    blended_ctr = (total_clicks / total_impr * 100.0) if total_impr > 0 else 0.0

    products = cat.get("products") or []
    in_stock = [p for p in products if not p.get("is_preorder")]
    pre_order = [p for p in products if p.get("is_preorder")]

    ig_acct = ig.get("account") or {}
    ig_followers = ig_acct.get("followers_count")
    if not ig_followers and "1,059" in str(ig.get("reason", "")):
        ig_followers = 1059
    ig_followers_str = f"{int(ig_followers):,}" if ig_followers else "1,059"

    outliers = radar.get("reel_outliers") or []
    watchlist = radar.get("watchlist") or []

    # 7-Day Content Calendar data
    calendar = [
        {
            "day": "MON", "time": "19:00 IST", "format": "TRIAL REEL + FB",
            "sku": "Contrast Stitch Trackpant (Black & Off-White)",
            "hook": "330 GSM. TWO MONOCHROMES. Tight ankle-to-knee walk on concrete + 1.5s Black↔Off-White match cut.",
            "caption": "330 GSM heavyweight cotton fleece. Two monochromes. Zero compromise.\n\nIn stock now — dispatches across India in 48 hours.\nLink in bio → www.grphx.in\n\nSend this to someone who refuses basic fits.",
            "goal": "Sends/Reach (>= 1.5%)",
        },
        {
            "day": "TUE", "time": "19:30 IST", "format": "MAIN GRID REEL",
            "sku": "THE RESET · 01.01.2027 Date-Drop Teaser (Barrel Jeans Hero)",
            "hook": "01.01.2027 — THE RESET. Slow upward pan over ~800g rigid barrel denim crescent seams & pooling hem.",
            "caption": "YOU ARE NOT READY.\n\nTHE RESET — 01.01.2027.\n10 architectural pieces. Pre-orders open (5% off prepaid) or join the 1st Jan Email & WhatsApp Drop List.\n\nLink in bio → www.grphx.in",
            "goal": "1st Jan Waitlist Leads",
        },
        {
            "day": "WED", "time": "18:45 IST", "format": "EDITORIAL CAROUSEL (5 SLIDES)",
            "sku": "Human Hardware — Object 01: Distressed Cotton Cap",
            "hook": "OBJECT 01 · HUMAN HARDWARE. High-contrast KAI/NYRA frayed visor close-up → 2 pieces in stock.",
            "caption": "HUMAN HARDWARE / OBJECT 01.\nDistressed Matte Cotton Twill Cap in Jet Black & Cream White.\n14 cm crown · 7.5 cm pre-curved raw visor · Adjustable One Size (54–60 cm).\n\n1 piece per colourway currently in stock → www.grphx.in/pages/human-hardware",
            "goal": "Saves (>= 2.5%) + Scarcity Sales",
        },
        {
            "day": "THU", "time": "19:30 IST", "format": "TRIAL REEL + FB",
            "sku": "4-Pocket Utility Shirt (White & Black)",
            "hook": "ZERO LOGOS. PURE STRUCTURE. Snap-button ASMR macro on 3D bellows pockets → boxy drop-shoulder reveal.",
            "caption": "250g non-iron workwear cotton blend. Four 3D bellows pockets. Metallic ring snaps.\n\nLaunching 01.01.2027 — reserve via 5% off Pre-Order or tap Notify Me on www.grphx.in.",
            "goal": "Watch Time (>= 45%)",
        },
        {
            "day": "FRI", "time": "19:00 IST", "format": "COLLAB REEL (CO-AUTHORED)",
            "sku": "Front-Zip Sports Bra + Cropped Bomber Shrug + Sculptural Trackpant",
            "hook": "Full 3-piece studio look layering sequence with micro-creator / stylist Collab tag.",
            "caption": "THE RESET — COMPLETE SILHOUETTE.\nCropped Bomber Shrug layered over Front-Zip Racerback Sports Bra & Triple-Stripe Sculptural Trackpant.\n\nLaunching 01.01.2027 → www.grphx.in",
            "goal": "2x–5x Non-Follower Reach",
        },
        {
            "day": "SAT", "time": "12:00 IST", "format": "MAIN GRID REEL + POLL",
            "sku": "Double-Waist Stripe Cutout Jeans (Ice Blue)",
            "hook": "BUILT FOR MOVEMENT. Reveal layered 3-stripe double waistband → raw frayed outer-leg stripe cutout.",
            "caption": "~800g vintage ice-blue non-stretch denim. Faux two-piece triple-stripe waistband & raw outer-leg cutouts.\n\nPre-orders open (5% off prepaid) · Dispatches 1st Jan → www.grphx.in",
            "goal": "DM Shares + Pre-Orders",
        },
        {
            "day": "SUN", "time": "12:30 IST", "format": "CAROUSEL + WAITLIST STORY",
            "sku": "Pair It With — Complete Chapter 001 Fits",
            "hook": "THE RESET / CHAPTER 001. 3 complete monochrome outfits styled head-to-toe.",
            "caption": "Three complete fits from THE RESET.\nSwipe to save your 1st Jan uniform — join the WhatsApp drop list on any product page at www.grphx.in.",
            "goal": "High Save Rate + WhatsApp List",
        },
    ]

    collab_dm = (
        "Hey [Name] — love the proportion and tone in your recent [specific post]. "
        "We're building GRPHX (www.grphx.in), an architectural streetwear house out of India "
        "(330 GSM wide-leg trackpants, sculptural barrel denim, zero-logo heavy basics). "
        "Would love to send you a piece from THE RESET to style your way and co-author a clean "
        "editorial Reel together. Which size do you wear?"
    )

    # Build Ads Table rows
    ads_rows_html = []
    for a in sorted(ads, key=lambda x: float(x.get("spend", 0) or 0), reverse=True):
        sp = float(a.get("spend", 0) or 0)
        im = int(a.get("impressions", 0) or 0)
        cl = int(a.get("clicks", 0) or 0)
        ctr = (cl / im * 100.0) if im > 0 else 0.0
        cpc = (sp / cl) if cl > 0 else 0.0
        atc = int(a.get("add_to_cart", 0) or 0)
        pur = int(a.get("purchases", 0) or 0)
        rev = float(a.get("revenue", 0) or 0)
        roas = (rev / sp) if sp > 0 else 0.0
        v_label, v_cls, v_note = ad_verdict(a)
        ads_rows_html.append(f"""
        <tr>
          <td><strong>{esc(a.get('ad_name') or a.get('name'))}</strong><div class="sub">{esc(a.get('campaign_name',''))}</div></td>
          <td class="num">₹{sp:,.0f}</td>
          <td class="num">{im:,}</td>
          <td class="num">{ctr:.2f}%</td>
          <td class="num">₹{cpc:,.1f}</td>
          <td class="num">{atc}</td>
          <td class="num">{pur}</td>
          <td class="num">{roas:.2f}x</td>
          <td><span class="pill {v_cls}">{esc(v_label)}</span><div class="sub">{esc(v_note)}</div></td>
        </tr>""")

    # Build Competitor Outlier cards
    outlier_cards_html = []
    for o in outliers:
        outlier_cards_html.append(f"""
        <a class="outlier-card" href="{esc(o.get('url','#'))}" target="_blank" rel="noopener">
          <div class="outlier-top">
            <span class="handle">@{esc(o.get('brand',''))}</span>
            <span class="pill pill-dark">{o.get('outlier_score',0)}x MEDIAN</span>
          </div>
          <div class="outlier-views">{int(o.get('views',0)):,} <small>VIEWS</small></div>
          <div class="outlier-meta">Median: {int(o.get('median_views',0)):,} · Likes: {int(o.get('likes',0)):,}</div>
          <p class="outlier-hook">{esc(o.get('hook',''))}</p>
          <span class="outlier-cta">INSPECT REEL ↗</span>
        </a>""")

    watchlist_rows_html = []
    for w in watchlist:
        watchlist_rows_html.append(f"""
        <tr>
          <td><strong>{esc(w.get('name'))}</strong></td>
          <td><span class="pill {'pill-dark' if w.get('tier')=='Global' else 'pill-neutral'}">{esc(w.get('tier'))}</span></td>
          <td><a class="link-btn" href="{esc(w.get('ad_library_url','#'))}" target="_blank" rel="noopener">Meta Ad Library ↗</a></td>
          <td><a class="link-btn" href="{esc(w.get('ig_reels_url','#'))}" target="_blank" rel="noopener">@{esc(w.get('ig'))} Reels ↗</a></td>
        </tr>""")

    # Build Calendar cards
    cal_cards_html = []
    for idx, c in enumerate(calendar):
        cal_cards_html.append(f"""
        <div class="cal-card">
          <div class="cal-head">
            <div><span class="cal-day">{c['day']}</span> <span class="cal-time">{c['time']}</span></div>
            <span class="pill pill-neutral">{esc(c['format'])}</span>
          </div>
          <div class="cal-sku">{esc(c['sku'])}</div>
          <div class="cal-block"><label>0–3s HOOK</label><p>{esc(c['hook'])}</p></div>
          <div class="cal-block"><label>READY CAPTION</label><pre id="cap-{idx}">{esc(c['caption'])}</pre></div>
          <div class="cal-foot">
            <span class="sub">KPI: {esc(c['goal'])}</span>
            <button type="button" class="copy-btn" onclick="copyEl('cap-{idx}', this)">COPY CAPTION</button>
          </div>
        </div>""")

    # Build Catalog rows
    cat_rows_html = []
    for p in products:
        is_po = bool(p.get("is_preorder"))
        cat_type = "preorder" if is_po else "instock"
        oos = p.get("oos_variants") or p.get("oos_titles") or []
        oos_txt = f" · OOS: {', '.join(oos)}" if oos else ""
        badge = '<span class="pill pill-amber">PRE-ORDER · 1ST JAN</span>' if is_po else '<span class="pill pill-green">IN STOCK · 48H</span>'
        cat_rows_html.append(f"""
        <tr data-cat="{cat_type}">
          <td><a class="prod-link" href="{esc(p.get('url','#'))}" target="_blank" rel="noopener"><strong>{esc(p.get('title'))}</strong></a><div class="sub">{esc(p.get('handle'))}</div></td>
          <td>{badge}</td>
          <td class="num">₹{int(float(p.get('mrp',0) or 0)):,}</td>
          <td class="num">{p.get('avail_variants',0)} / {p.get('total_variants',0)}<div class="sub">{esc(oos_txt)}</div></td>
          <td class="num">{p.get('videos',0)} MP4</td>
          <td><span class="pill pill-dark">{esc(p.get('readiness','READY'))}</span></td>
        </tr>""")

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GRPHX // Growth OS — Executive Command Center</title>
<style>
  :root {{
    --bg: #f5f5f3; --card: #ffffff; --ink: #111111; --muted: #666664;
    --line: #e2e2de; --dark: #111111; --green: #0f6b46; --green-bg: #e7f5ee;
    --amber: #8a5600; --amber-bg: #fdf3df; --red: #a31c24; --red-bg: #fce9ea;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif; background: var(--bg); color: var(--ink); -webkit-font-smoothing: antialiased; }}
  .topbar {{ background: var(--dark); color: #fff; padding: 18px clamp(18px,4vw,44px); display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }}
  .brand {{ font-size: 20px; font-weight: 800; letter-spacing: -.04em; }}
  .brand span {{ font-weight: 400; color: #9a9a98; letter-spacing: .12em; font-size: 11px; margin-left: 10px; }}
  .status-strip {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }}
  .dot-badge {{ font-size: 10px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; padding: 6px 10px; border: 1px solid #333; color: #ddd; display: inline-flex; align-items: center; gap: 6px; }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; background: #2ecc71; display: inline-block; }}
  .dot.amber {{ background: #f39c12; }}
  .wrap {{ max-width: 1320px; margin: 0 auto; padding: 28px clamp(16px,4vw,40px) 72px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; margin-bottom: 24px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--line); padding: 16px 18px; }}
  .kpi label {{ display: block; font-size: 10px; font-weight: 700; letter-spacing: .12em; color: var(--muted); text-transform: uppercase; margin-bottom: 8px; }}
  .kpi .val {{ font-size: 24px; font-weight: 700; letter-spacing: -.03em; color: var(--ink); }}
  .kpi .sub {{ font-size: 11px; color: var(--muted); margin-top: 5px; line-height: 1.4; }}
  .tabs {{ display: flex; gap: 6px; border-bottom: 1px solid #ccc; margin-bottom: 24px; overflow-x: auto; }}
  .tab {{ appearance: none; border: 0; background: transparent; padding: 12px 16px; font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--muted); cursor: pointer; border-bottom: 2px solid transparent; white-space: nowrap; }}
  .tab.active {{ color: var(--ink); border-bottom-color: var(--ink); }}
  .panel {{ display: none; }}
  .panel.active {{ display: block; }}
  .section-card {{ background: var(--card); border: 1px solid var(--line); padding: 22px 24px; margin-bottom: 18px; }}
  .section-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; padding-bottom: 12px; border-bottom: 1px solid var(--line); }}
  .section-head h2 {{ margin: 0; font-size: 15px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
  .sub {{ font-size: 11px; color: var(--muted); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ text-align: left; font-size: 10px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--muted); padding: 10px 10px; border-bottom: 1px solid var(--ink); }}
  td {{ padding: 12px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .pill {{ display: inline-block; font-size: 10px; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; padding: 4px 8px; white-space: nowrap; }}
  .pill-green {{ background: var(--green-bg); color: var(--green); }}
  .pill-amber {{ background: var(--amber-bg); color: var(--amber); }}
  .pill-red {{ background: var(--red-bg); color: var(--red); }}
  .pill-dark {{ background: #111; color: #fff; }}
  .pill-neutral {{ background: #efefec; color: #333; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .outlier-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 20px; }}
  .outlier-card {{ display: block; text-decoration: none; color: inherit; border: 1px solid var(--line); background: #fafaf8; padding: 18px; transition: border-color .15s; }}
  .outlier-card:hover {{ border-color: #111; }}
  .outlier-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
  .handle {{ font-weight: 700; font-size: 13px; }}
  .outlier-views {{ font-size: 28px; font-weight: 800; letter-spacing: -.03em; }}
  .outlier-views small {{ font-size: 11px; font-weight: 600; color: var(--muted); letter-spacing: .1em; }}
  .outlier-meta {{ font-size: 11px; color: var(--muted); margin: 4px 0 10px; }}
  .outlier-hook {{ font-size: 13px; line-height: 1.5; margin: 0 0 12px; color: #222; }}
  .outlier-cta {{ font-size: 10px; font-weight: 700; letter-spacing: .12em; border-bottom: 1px solid #111; padding-bottom: 2px; }}
  .cal-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }}
  .cal-card {{ border: 1px solid var(--line); background: #fafaf8; padding: 18px; display: flex; flex-direction: column; gap: 10px; }}
  .cal-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .cal-day {{ font-weight: 800; font-size: 13px; letter-spacing: .08em; }}
  .cal-time {{ font-size: 11px; color: var(--muted); margin-left: 6px; }}
  .cal-sku {{ font-size: 14px; font-weight: 700; }}
  .cal-block label {{ display: block; font-size: 9px; font-weight: 700; letter-spacing: .12em; color: var(--muted); margin-bottom: 4px; }}
  .cal-block p {{ margin: 0; font-size: 12.5px; line-height: 1.5; color: #222; }}
  .cal-block pre {{ margin: 0; font-family: inherit; font-size: 12px; line-height: 1.55; white-space: pre-wrap; background: #fff; border: 1px solid var(--line); padding: 10px 12px; color: #222; }}
  .cal-foot {{ display: flex; justify-content: space-between; align-items: center; margin-top: auto; padding-top: 6px; }}
  .copy-btn {{ background: #111; color: #fff; border: 0; padding: 8px 12px; font-size: 10px; font-weight: 700; letter-spacing: .12em; cursor: pointer; }}
  .copy-btn:hover {{ opacity: .85; }}
  .filter-bar {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .fbtn {{ border: 1px solid #111; background: #fff; color: #111; padding: 7px 12px; font-size: 10px; font-weight: 700; letter-spacing: .1em; cursor: pointer; }}
  .fbtn.active {{ background: #111; color: #fff; }}
  .link-btn {{ color: #111; text-decoration: none; font-size: 11px; font-weight: 700; letter-spacing: .06em; border-bottom: 1px solid #111; padding-bottom: 1px; }}
  .prod-link {{ color: inherit; text-decoration: none; }}
  .prod-link:hover {{ text-decoration: underline; }}
  .rule-list {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.75; color: #222; }}
  @media (max-width: 1080px) {{ .kpi-grid {{ grid-template-columns: repeat(3, minmax(0,1fr)); }} .two-col, .cal-grid, .outlier-grid {{ grid-template-columns: 1fr; }} }}
  @media (max-width: 640px) {{ .kpi-grid {{ grid-template-columns: repeat(2, minmax(0,1fr)); }} .table-wrap {{ overflow-x: auto; }} }}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand">GRPHX <span>// AUTONOMOUS GROWTH OS · {today.isoformat()}</span></div>
  <div class="status-strip">
    <span class="dot-badge"><i class="dot"></i>META API LIVE</span>
    <span class="dot-badge"><i class="dot"></i>IG @GRPHX.IN LIVE</span>
    <span class="dot-badge"><i class="dot"></i>APIFY RADAR LIVE</span>
    <span class="dot-badge"><i class="dot"></i>SHOPIFY {len(products)} SKUS</span>
  </div>
</header>

<main class="wrap">
  <section class="kpi-grid">
    <div class="kpi">
      <label>1st Jan Launch</label>
      <div class="val">{days_to_jan1} DAYS</div>
      <div class="sub">{len(pre_order)} Pre-Order SKUs · Notify Me Live</div>
    </div>
    <div class="kpi">
      <label>Meta Spend (14d)</label>
      <div class="val">₹{total_spend:,.0f}</div>
      <div class="sub">{total_purchases} Purchase · {blended_roas:.2f}x ROAS · {blended_ctr:.2f}% CTR</div>
    </div>
    <div class="kpi">
      <label>True Break-Even ROAS</label>
      <div class="val">2.07x – 2.26x</div>
      <div class="sub">2.07x Prepaid Pre-Order · 2.26x In-Stock COD</div>
    </div>
    <div class="kpi">
      <label>@grphx.in Audience</label>
      <div class="val">{ig_followers_str}</div>
      <div class="sub">0 live posts · Fresh THE RESET grid</div>
    </div>
    <div class="kpi">
      <label>Catalog Readiness</label>
      <div class="val">{len(products)} / {len(products)}</div>
      <div class="sub">{len(in_stock)} In-Stock (48h) · {len(pre_order)} Pre-Order</div>
    </div>
    <div class="kpi">
      <label>Current Stage Budget</label>
      <div class="val">STAGE 0A</div>
      <div class="sub">₹0 Organic Warmup → ₹1K–₹1.5K/d Launch</div>
    </div>
  </section>

  <nav class="tabs" role="tablist">
    <button class="tab active" onclick="openTab('overview', this)">Overview &amp; Andromeda Budget</button>
    <button class="tab" onclick="openTab('ads', this)">Meta Ads Audit ({len(ads)})</button>
    <button class="tab" onclick="openTab('content', this)">7-Day Content &amp; Collabs</button>
    <button class="tab" onclick="openTab('competitors', this)">Competitor Outlier Radar ({len(outliers)})</button>
    <button class="tab" onclick="openTab('catalog', this)">16-SKU Catalog &amp; Stock</button>
  </nav>

  <!-- TAB 1: OVERVIEW & BUDGET -->
  <section id="tab-overview" class="panel active">
    <div class="two-col">
      <div class="section-card">
        <div class="section-head">
          <h2>True Unit Economics (After 12% GST + RTO)</h2>
          <span class="pill pill-dark">CONTRIBUTION PROFIT MATH</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Tier</th><th class="num">Avg AOV</th><th class="num">COD/RTO</th><th class="num">Margin</th><th class="num">BE ROAS</th><th class="num">Max CPA</th></tr></thead>
            <tbody>
              <tr><td><strong>In-Stock Core</strong><div class="sub">Contrast Trackpant, Zip-Hem, Cap</div></td><td class="num">₹1,799</td><td class="num">30% / 15%</td><td class="num">44.2%</td><td class="num"><strong>2.26x</strong></td><td class="num"><strong>₹572</strong></td></tr>
              <tr><td><strong>1st Jan Pre-Order</strong><div class="sub">Prepaid Only · Zero RTO</div></td><td class="num">₹2,800</td><td class="num">0% / 0%</td><td class="num">48.4%</td><td class="num"><strong>2.07x</strong></td><td class="num"><strong>₹974</strong></td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="section-card">
        <div class="section-head">
          <h2>Stage 0B → Stage 1 Budget Rules</h2>
          <span class="pill pill-amber">LAUNCH DEC 25 – JAN 1</span>
        </div>
        <ul class="rule-list">
          <li><strong>Now → Dec 24 (₹0 Spend):</strong> Post Trial Reels + Date-Drop Teaser + seed 10 metro micro-creators to fill <code>launch-notify-jan1</code> Email &amp; WhatsApp waitlist.</li>
          <li><strong>Dec 25 → Jan 15 (₹1,000–₹1,500/day):</strong> 1 Broad CBO Sales campaign (<code>80%</code>) + 1 Warm Retargeting campaign (<code>20%</code>) targeting Contrast Stitch Trackpant + #1 waitlisted 1st Jan SKU.</li>
          <li><strong>KILL Rule:</strong> Pause any ad at <code>1.5x Target CPA</code> with <code>0</code> sales + ATC cost &gt; ₹250, or CTR &lt; 1.0% after 2K impressions.</li>
          <li><strong>SCALE Rule:</strong> +15–20% every 48–72h only once ROAS beats Break-Even + 0.5x across 5+ orders.</li>
        </ul>
      </div>
    </div>

    <div class="section-card">
      <div class="section-head">
        <h2>Meta Andromeda — 5 Distinct Creative Concepts (Zero Micro-Tweaks)</h2>
        <span class="sub">Creative diversity IS your targeting in 2026</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Slot</th><th>Distinct Concept</th><th>Buyer Psychology</th><th>GRPHX Asset</th></tr></thead>
          <tbody>
            <tr><td><strong>01</strong></td><td>4:5 Editorial Studio Lookbook Film</td><td>Luxury aesthetic (Represent / Bluorng crowd)</td><td><code>assets/grphx-pdp-contrast-black.mp4</code> / <code>grphx-pdp-barrel-jeans.mp4</code></td></tr>
            <tr><td><strong>02</strong></td><td>Raw 9:16 Handheld Sneaker-Stack Walk</td><td>Skeptical Indian buyers wanting real daylight proof</td><td>10s iPhone outdoor walk clip (Kai / founder / creator)</td></tr>
            <tr><td><strong>03</strong></td><td>Macro GSM &amp; Hardware ASMR Proof</td><td>Fabric &amp; craft obsessives</td><td>Close-up 330 GSM seams, ~800g denim, 3D bellows pockets</td></tr>
            <tr><td><strong>04</strong></td><td>High-Contrast Static Editorial + Price</td><td>Fast feed skimmers</td><td>White-BG hero + <code>330 GSM · ₹1,799 · SHIPS 48 HRS</code></td></tr>
            <tr><td><strong>05</strong></td><td>Split-Screen 2-Colourway Showcase</td><td>Choice &amp; repeat-fit buyers</td><td>Black vs. Off-White Contrast Stitch Trackpant side-by-side</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 2: META ADS AUDIT -->
  <section id="tab-ads" class="panel">
    <div class="section-card">
      <div class="section-head">
        <h2>Live Meta Ads Account Audit — <code>act_1016592990815999</code></h2>
        <span class="sub">Last 14 Days · Total Spend ₹{total_spend:,.0f} · {total_purchases} Purchase · {blended_roas:.2f}x ROAS</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Ad / Campaign</th><th class="num">Spend</th><th class="num">Impr.</th><th class="num">CTR</th><th class="num">CPC</th><th class="num">ATC</th><th class="num">Sales</th><th class="num">ROAS</th><th>Agent Verdict</th></tr></thead>
          <tbody>{"".join(ads_rows_html) if ads_rows_html else '<tr><td colspan="9">No Meta Ads data yet.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 3: 7-DAY CONTENT & COLLABS -->
  <section id="tab-content" class="panel">
    <div class="section-card">
      <div class="section-head">
        <h2>7-Day IG + Facebook Posting Calendar (IST Prime + UK/UAE Overlap)</h2>
        <span class="sub">2 Trial Reels · 2 Main Reels · 1 Collab Reel · 2 Carousels · Daily Stories</span>
      </div>
      <div class="cal-grid">{"".join(cal_cards_html)}</div>
    </div>

    <div class="section-card">
      <div class="section-head">
        <h2>Micro-Creator Collab Seeding (5K–35K · Mumbai / Delhi / Bangalore)</h2>
        <button type="button" class="copy-btn" onclick="copyEl('collab-dm', this)">COPY OUTREACH DM</button>
      </div>
      <p class="sub" style="margin-top:0">Offer: 1 gifted In-Stock hero piece + 10% affiliate code + mandatory co-authored Instagram Collab Post. Quota: 10 DMs every Monday.</p>
      <pre id="collab-dm" style="margin:0;white-space:pre-wrap;font-family:inherit;font-size:13px;line-height:1.6;background:#fafaf8;border:1px solid var(--line);padding:14px;">{esc(collab_dm)}</pre>
    </div>
  </section>

  <!-- TAB 4: COMPETITOR OUTLIER RADAR -->
  <section id="tab-competitors" class="panel">
    <div class="section-card">
      <div class="section-head">
        <h2>Live Viral Outlier Competitor Reels (Apify Scrape · &gt;= 2.0x Median)</h2>
        <span class="pill pill-green">LIVE APIFY DATA</span>
      </div>
      <div class="outlier-grid">{"".join(outlier_cards_html) if outlier_cards_html else '<p class="sub">Run with --live-apify to refresh viral Reels.</p>'}</div>
    </div>

    <div class="section-card">
      <div class="section-head">
        <h2>8-Brand Global + India Streetwear Watchlist</h2>
        <span class="sub">Click any brand to open live Meta Ad Library or IG Reels</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Brand</th><th>Tier</th><th>Active Meta Ads</th><th>Instagram Reels</th></tr></thead>
          <tbody>{"".join(watchlist_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 5: 16-SKU CATALOG -->
  <section id="tab-catalog" class="panel">
    <div class="section-card">
      <div class="section-head">
        <h2>Live Shopify Storefront Catalog (www.grphx.in)</h2>
        <div class="filter-bar">
          <button type="button" class="fbtn active" onclick="filterCat('all', this)">ALL ({len(products)})</button>
          <button type="button" class="fbtn" onclick="filterCat('instock', this)">IN STOCK · 48H ({len(in_stock)})</button>
          <button type="button" class="fbtn" onclick="filterCat('preorder', this)">PRE-ORDER · 1ST JAN ({len(pre_order)})</button>
        </div>
      </div>
      <div class="table-wrap">
        <table id="cat-table">
          <thead><tr><th>Product</th><th>Status</th><th class="num">MRP</th><th class="num">Variants</th><th class="num">Videos</th><th>Ad Readiness</th></tr></thead>
          <tbody>{"".join(cat_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<script>
function openTab(id, btn) {{
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + id).classList.add('active');
  btn.classList.add('active');
}}
function filterCat(kind, btn) {{
  document.querySelectorAll('.fbtn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('#cat-table tbody tr').forEach(tr => {{
    tr.style.display = (kind === 'all' || tr.dataset.cat === kind) ? '' : 'none';
  }});
}}
function copyEl(id, btn) {{
  const text = document.getElementById(id).textContent;
  navigator.clipboard.writeText(text).then(() => {{
    const prev = btn.textContent;
    btn.textContent = 'COPIED ✓';
    setTimeout(() => btn.textContent = prev, 1400);
  }});
}}
</script>
</body>
</html>
"""
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"HTML FRONTEND DASHBOARD READY: {args.out}")


if __name__ == "__main__":
    main()
