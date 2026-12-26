#!/usr/bin/env python3
"""
GRPHX Meta Growth Agent — Read-Only Meta Marketing API v21.0 Puller & CSV Normalizer.

Usage:
  1. Live Meta API pull (reads META_ACCESS_TOKEN & META_AD_ACCOUNT_ID from .env.meta):
     python3 .agents/skills/grphx-meta-growth/scripts/meta_pull_insights.py --days 14

  2. Normalize a Meta Ads Manager exported CSV (zero-token fallback):
     python3 .agents/skills/grphx-meta-growth/scripts/meta_pull_insights.py --csv path/to/meta_export.csv

Strictly READ-ONLY. Never mutates campaigns, ad sets, ads, or budgets.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

GRAPH_VERSION = "v21.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"

INSIGHT_FIELDS = ",".join([
    "account_id", "account_currency",
    "campaign_id", "campaign_name",
    "adset_id", "adset_name",
    "ad_id", "ad_name",
    "spend", "impressions", "reach", "frequency",
    "clicks", "inline_link_clicks", "outbound_clicks",
    "ctr", "inline_link_click_ctr", "outbound_clicks_ctr",
    "cpm", "cpc",
    "actions", "action_values", "cost_per_action_type",
    "video_play_actions", "video_thruplay_watched_actions",
    "video_p25_watched_actions", "video_p50_watched_actions",
    "video_p75_watched_actions", "video_p100_watched_actions",
    "purchase_roas",
])


def load_env_file(path=".env.meta"):
    env = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def api_get_all(url, params):
    rows = []
    q = urllib.parse.urlencode(params)
    next_url = f"{url}?{q}"
    while next_url:
        req = urllib.request.Request(next_url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Meta API HTTP {e.code}: {err_body}") from e
        rows.extend(data.get("data", []))
        next_url = data.get("paging", {}).get("next")
    return rows


def extract_action(actions_list, target_types):
    if not actions_list:
        return 0.0
    if isinstance(target_types, str):
        target_types = (target_types,)
    for t in target_types:
        for item in actions_list:
            if item.get("action_type") == t:
                try:
                    return float(item.get("value", 0))
                except (ValueError, TypeError):
                    return 0.0
    return 0.0


def normalize_api_row(row):
    actions = row.get("actions", [])
    action_values = row.get("action_values", [])
    outbound_clicks = extract_action(row.get("outbound_clicks", []), ("outbound_click",))
    if outbound_clicks == 0:
        outbound_clicks = float(row.get("inline_link_clicks") or row.get("clicks") or 0)

    impressions = float(row.get("impressions") or 0)
    spend = float(row.get("spend") or 0)
    reach = float(row.get("reach") or 0)
    frequency = float(row.get("frequency") or (impressions / reach if reach else 0))

    v3s = extract_action(actions, ("video_view",))
    thruplay = extract_action(row.get("video_thruplay_watched_actions", []), ("video_view",))
    lpv = extract_action(actions, ("landing_page_view", "omni_landing_page_view"))
    vc = extract_action(actions, ("view_content", "omni_view_content", "offsite_conversion.fb_pixel_view_content"))
    atc = extract_action(actions, ("add_to_cart", "omni_add_to_cart", "offsite_conversion.fb_pixel_add_to_cart"))
    ic = extract_action(actions, ("initiate_checkout", "omni_initiated_checkout", "offsite_conversion.fb_pixel_initiate_checkout"))
    purchases = extract_action(actions, ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase"))
    purchase_value = extract_action(action_values, ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase"))

    return {
        "campaign_id": row.get("campaign_id", ""),
        "campaign_name": row.get("campaign_name", ""),
        "adset_id": row.get("adset_id", ""),
        "adset_name": row.get("adset_name", ""),
        "ad_id": row.get("ad_id", ""),
        "ad_name": row.get("ad_name", ""),
        "date_start": row.get("date_start", ""),
        "date_stop": row.get("date_stop", ""),
        "currency": row.get("account_currency", "INR"),
        "spend": round(spend, 2),
        "impressions": int(impressions),
        "reach": int(reach),
        "frequency": round(frequency, 2),
        "outbound_clicks": int(outbound_clicks),
        "landing_page_views": int(lpv),
        "view_content": int(vc),
        "add_to_cart": int(atc),
        "initiate_checkout": int(ic),
        "purchases": int(purchases),
        "purchase_value": round(purchase_value, 2),
        "video_3s_views": int(v3s),
        "video_thruplays": int(thruplay),
    }


def _csv_num(row, candidates):
    lower_map = {k.strip().lower(): v for k, v in row.items() if k}
    for cand in candidates:
        for k, v in lower_map.items():
            if cand in k and v not in (None, "", "-"):
                cleaned = str(v).replace(",", "").replace("₹", "").replace("$", "").replace("%", "").strip()
                try:
                    return float(cleaned)
                except ValueError:
                    continue
    return 0.0


def _csv_str(row, candidates):
    lower_map = {k.strip().lower(): v for k, v in row.items() if k}
    for cand in candidates:
        for k, v in lower_map.items():
            if cand == k or cand in k:
                if v and str(v).strip():
                    return str(v).strip()
    return ""


def load_meta_csv(csv_path, currency="INR"):
    ads = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            spend = _csv_num(row, ["amount spent", "spend"])
            impr = _csv_num(row, ["impressions"])
            if spend == 0 and impr == 0:
                continue
            ads.append({
                "campaign_id": "",
                "campaign_name": _csv_str(row, ["campaign name"]),
                "adset_id": "",
                "adset_name": _csv_str(row, ["ad set name"]),
                "ad_id": "",
                "ad_name": _csv_str(row, ["ad name"]) or _csv_str(row, ["ad set name"]) or _csv_str(row, ["campaign name"]),
                "date_start": _csv_str(row, ["reporting starts"]),
                "date_stop": _csv_str(row, ["reporting ends"]),
                "currency": currency,
                "spend": round(spend, 2),
                "impressions": int(impr),
                "reach": int(_csv_num(row, ["reach"])),
                "frequency": round(_csv_num(row, ["frequency"]), 2),
                "outbound_clicks": int(_csv_num(row, ["outbound clicks", "link clicks", "clicks (all)"])),
                "landing_page_views": int(_csv_num(row, ["landing page views"])),
                "view_content": int(_csv_num(row, ["content views", "view content"])),
                "add_to_cart": int(_csv_num(row, ["adds to cart", "add to cart"])),
                "initiate_checkout": int(_csv_num(row, ["checkouts initiated", "initiate checkout"])),
                "purchases": int(_csv_num(row, ["purchases"])),
                "purchase_value": round(_csv_num(row, ["purchases conversion value", "purchase conversion value", "conversion value"]), 2),
                "video_3s_views": int(_csv_num(row, ["3-second video plays", "3-second video views"])),
                "video_thruplays": int(_csv_num(row, ["thruplays"])),
            })
    return {
        "source": f"csv:{os.path.basename(csv_path)}",
        "pulled_at": dt.datetime.now().isoformat(timespec="seconds"),
        "days": 0,
        "currency": currency,
        "ads": ads,
        "daily": [],
    }


def pull_live_meta(days, env_path):
    env = load_env_file(env_path)
    token = os.environ.get("META_ACCESS_TOKEN") or env.get("META_ACCESS_TOKEN")
    ad_account = os.environ.get("META_AD_ACCOUNT_ID") or env.get("META_AD_ACCOUNT_ID")
    if not token or not ad_account:
        print(
            "ERROR: Missing META_ACCESS_TOKEN or META_AD_ACCOUNT_ID.\n"
            "Create .env.meta (see .agents/skills/grphx-meta-growth/references/setup_meta_api.md)\n"
            "or pass --csv <meta_export.csv> for instant CSV diagnostics.",
            file=sys.stderr,
        )
        sys.exit(2)

    if not ad_account.startswith("act_"):
        ad_account = f"act_{ad_account}"

    until = dt.date.today()
    since = until - dt.timedelta(days=days)
    time_range = json.dumps({"since": since.isoformat(), "until": until.isoformat()})

    # 1. Ad-level rollup over the full window
    ad_rows = api_get_all(
        f"{BASE_URL}/{ad_account}/insights",
        {
            "access_token": token,
            "level": "ad",
            "fields": INSIGHT_FIELDS,
            "time_range": time_range,
            "limit": 200,
        },
    )

    # 2. Account-level daily trend
    daily_rows = api_get_all(
        f"{BASE_URL}/{ad_account}/insights",
        {
            "access_token": token,
            "level": "account",
            "time_increment": 1,
            "fields": "account_currency,spend,impressions,reach,frequency,inline_link_clicks,outbound_clicks,actions,action_values",
            "time_range": time_range,
            "limit": 100,
        },
    )

    ads_norm = [normalize_api_row(r) for r in ad_rows]
    daily_norm = [normalize_api_row(r) for r in daily_rows]
    currency = ads_norm[0]["currency"] if ads_norm else (daily_norm[0]["currency"] if daily_norm else "INR")

    return {
        "source": f"meta_api:{ad_account}",
        "pulled_at": dt.datetime.now().isoformat(timespec="seconds"),
        "days": days,
        "since": since.isoformat(),
        "until": until.isoformat(),
        "currency": currency,
        "ads": ads_norm,
        "daily": daily_norm,
    }


def main():
    ap = argparse.ArgumentParser(description="Pull GRPHX Meta Ads insights (read-only) or normalize CSV export.")
    ap.add_argument("--days", type=int, default=14, help="Lookback window in days for live API pull (default: 14)")
    ap.add_argument("--env", default=".env.meta", help="Path to .env.meta file")
    ap.add_argument("--csv", default="", help="Optional Meta Ads Manager CSV export path")
    ap.add_argument("--out-dir", default="scratch/meta_reports", help="Directory to save JSON snapshots")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    if args.csv:
        payload = load_meta_csv(args.csv)
    else:
        payload = pull_live_meta(args.days, args.env)

    stamp = dt.date.today().isoformat()
    dated_path = os.path.join(args.out_dir, f"insights_{stamp}.json")
    latest_path = os.path.join(args.out_dir, "latest_insights.json")
    for p in (dated_path, latest_path):
        with open(p, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    total_spend = sum(a["spend"] for a in payload["ads"])
    total_rev = sum(a["purchase_value"] for a in payload["ads"])
    total_purch = sum(a["purchases"] for a in payload["ads"])
    roas = (total_rev / total_spend) if total_spend else 0.0
    print(f"SAVED: {latest_path}")
    print(f"SUMMARY ({payload['source']}): {len(payload['ads'])} ads | Spend {payload['currency']} {total_spend:,.0f} | Purchases {total_purch} | Rev {payload['currency']} {total_rev:,.0f} | ROAS {roas:.2f}x")


if __name__ == "__main__":
    main()
