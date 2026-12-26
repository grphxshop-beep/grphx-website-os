#!/usr/bin/env python3
"""
GRPHX Growth Agent — Competitor Meta Ad Library Intelligence Tool.

Queries the official Meta Ad Library Graph API (`ads_archive`) when META_ACCESS_TOKEN
is configured in `.env.meta`, ranks competitor ads by active longevity (30+ days =
strongest public profitability signal), and outputs a structured teardown report.

When no token is configured yet, generates an organized research board with direct
Meta Ad Library links for GRPHX's Global + India luxury streetwear peer set.

Usage:
  python3 .agents/skills/grphx-meta-growth/scripts/competitor_ad_library.py --country IN
  python3 .agents/skills/grphx-meta-growth/scripts/competitor_ad_library.py --brands "Bluorng,Almost Gods,Represent Clo" --country ALL
"""
import argparse
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

GRAPH_VERSION = "v21.0"
ADS_ARCHIVE_URL = f"https://graph.facebook.com/{GRAPH_VERSION}/ads_archive"

DEFAULT_WATCHLIST = [
    ("Represent Clo", "Global Tier-1", "GB"),
    ("Entire Studios", "Global Tier-1", "US"),
    ("Cole Buxton", "Global Tier-1", "GB"),
    ("Jaded London", "Global Tier-1", "GB"),
    ("Bluorng", "India International-Tier", "IN"),
    ("Almost Gods", "India International-Tier", "IN"),
    ("Jaywalking", "India International-Tier", "IN"),
    ("Huemn", "India International-Tier", "IN"),
    ("Bomaachi", "India Streetwear", "IN"),
]


def load_env_token(env_path=".env.meta"):
    token = os.environ.get("META_ACCESS_TOKEN", "")
    if token:
        return token
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("META_ACCESS_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def query_ad_library(brand, country, token, limit=25):
    params = {
        "access_token": token,
        "search_terms": brand,
        "ad_active_status": "ACTIVE",
        "ad_type": "ALL",
        "ad_reached_countries": json.dumps([country] if country != "ALL" else ["IN", "GB", "US", "AE"]),
        "fields": "id,page_name,ad_delivery_start_time,ad_creative_bodies,ad_creative_link_titles,ad_snapshot_url,publisher_platforms",
        "limit": limit,
    }
    url = f"{ADS_ARCHIVE_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    today = dt.date.today()
    ads = []
    for item in data.get("data", []):
        start_raw = (item.get("ad_delivery_start_time") or "")[:10]
        days_active = 0
        if start_raw:
            try:
                days_active = (today - dt.date.fromisoformat(start_raw)).days
            except ValueError:
                days_active = 0
        bodies = item.get("ad_creative_bodies") or []
        titles = item.get("ad_creative_link_titles") or []
        ads.append({
            "page_name": item.get("page_name", brand),
            "start_date": start_raw,
            "days_active": days_active,
            "headline": (titles[0] if titles else "").replace("\n", " ")[:90],
            "body": (bodies[0] if bodies else "").replace("\n", " ")[:180],
            "platforms": ",".join(item.get("publisher_platforms") or []),
            "snapshot_url": item.get("ad_snapshot_url", ""),
        })
    ads.sort(key=lambda x: x["days_active"], reverse=True)
    return ads


def main():
    ap = argparse.ArgumentParser(description="GRPHX Competitor Meta Ad Library Intelligence")
    ap.add_argument("--brands", default="", help="Comma-separated brand names (default: full GRPHX watchlist)")
    ap.add_argument("--country", default="", help="Override country code (IN, GB, US, AE, ALL)")
    ap.add_argument("--env", default=".env.meta")
    ap.add_argument("--out", default="scratch/meta_reports/competitors_latest.md")
    args = ap.parse_args()

    token = load_env_token(args.env)
    if args.brands:
        watchlist = [(b.strip(), "Custom", args.country or "IN") for b in args.brands.split(",") if b.strip()]
    else:
        watchlist = [(b, tier, args.country or c) for (b, tier, c) in DEFAULT_WATCHLIST]

    lines = [
        f"# GRPHX Competitor Meta Ad Library Report ({dt.date.today().isoformat()})",
        "",
        f"- **Mode:** {'Live Meta Ad Library API' if token else 'Curated Watchlist Links (add META_ACCESS_TOKEN to .env.meta for automated API pulls)'}",
        "- **Rule of Thumb:** Ads active **30+ days** are the strongest public signal of profitable ROAS.",
        "",
    ]

    if not token:
        lines.append("| Brand | Tier | Target Market | Direct Meta Ad Library Link |")
        lines.append("|---|---|---|---|")
        for brand, tier, ctry in watchlist:
            q = urllib.parse.quote(brand)
            url = f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={ctry}&q={q}"
            lines.append(f"| **{brand}** | {tier} | {ctry} | [Open Active Ads]({url}) |")
    else:
        for brand, tier, ctry in watchlist:
            lines.append(f"## {brand} ({tier} · {ctry})")
            try:
                ads = query_ad_library(brand, ctry, token)
                winners = [a for a in ads if a["days_active"] >= 30]
                lines.append(f"- Active ads sampled: **{len(ads)}** · **30+ Day Proven Winners: {len(winners)}**")
                if ads:
                    lines.append("")
                    lines.append("| Days Active | Page | Headline | Copy Preview | Platforms | Snapshot |")
                    lines.append("|---:|---|---|---|---|---|")
                    for a in ads[:8]:
                        snap = f"[View]({a['snapshot_url']})" if a["snapshot_url"] else "-"
                        lines.append(f"| **{a['days_active']}d** | {a['page_name']} | {a['headline']} | {a['body']} | {a['platforms']} | {snap} |")
                else:
                    lines.append("- No active ads returned for this query.")
            except urllib.error.HTTPError as e:
                lines.append(f"- API note: HTTP {e.code} (ensure Ad Library access is verified on your Meta app, or inspect via browser link below).")
                q = urllib.parse.quote(brand)
                lines.append(f"- Browser link: https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={ctry}&q={q}")
            except Exception as e:
                lines.append(f"- Error querying `{brand}`: {e}")
            lines.append("")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    md = "\n".join(lines) + "\n"
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print(f"SAVED: {args.out}")


if __name__ == "__main__":
    main()
