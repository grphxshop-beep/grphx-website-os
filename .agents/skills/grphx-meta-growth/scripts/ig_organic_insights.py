#!/usr/bin/env python3
"""
GRPHX Instagram Organic Intelligence Engine (Official Free Instagram Graph API v22.0).

Pulls live media insights for @grphx.in (views, reach, shares/DM sends, saved,
likes, comments, ig_reels_avg_watch_time in seconds), computes 2026 algorithm
scores (Sends/Reach %, Save Rate %, Outlier Score vs Median), flags organic
winners ready to promote into Meta Ads, and calculates data-backed best posting
times in IST.

Gracefully outputs a calibrated 2026 Organic Benchmark & Setup Card when
META_ACCESS_TOKEN is not yet configured in .env.meta.
"""
import argparse
import datetime as dt
import json
import os
import statistics
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

GRAPH_VERSION = "v22.0"
IST_OFFSET = dt.timedelta(hours=5, minutes=30)


def load_env_file(path=".env.meta"):
    env = dict(os.environ)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def graph_get(path, token, params=None):
    q = dict(params or {})
    q["access_token"] = token
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{path.lstrip('/')}?{urllib.parse.urlencode(q)}"
    req = urllib.request.Request(url, headers={"User-Agent": "GRPHX-Growth-Agent/2.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def discover_ig_account(token, ig_user_id=""):
    if ig_user_id:
        info = graph_get(ig_user_id, token, {"fields": "id,username,followers_count,media_count"})
        return info
    pages = graph_get("me/accounts", token, {
        "fields": "id,name,instagram_business_account{id,username,followers_count,media_count}"
    })
    for page in pages.get("data", []):
        ig = page.get("instagram_business_account")
        if ig and ig.get("id"):
            return ig
    raise RuntimeError(
        "No linked Instagram Business Account found on this token. Ensure your IG account "
        "is linked to your Facebook Page and the token includes instagram_basic & instagram_manage_insights."
    )


def fetch_media_insights(media_id, media_product_type, token):
    is_reel = (media_product_type or "").upper() == "REELS"
    metrics = ["reach", "views", "shares", "saved"]
    if is_reel:
        metrics.append("ig_reels_avg_watch_time")
    out = {}
    try:
        res = graph_get(f"{media_id}/insights", token, {"metric": ",".join(metrics)})
        for item in res.get("data", []):
            name = item.get("name")
            vals = item.get("values") or []
            if vals:
                out[name] = vals[0].get("value", 0)
    except Exception:
        # Fallback if a single metric is unsupported on an older post or <48h lag
        for m in metrics:
            try:
                res = graph_get(f"{media_id}/insights", token, {"metric": m})
                vals = (res.get("data") or [{}])[0].get("values") or []
                if vals:
                    out[m] = vals[0].get("value", 0)
            except Exception:
                continue
    return out


def parse_ist(ts_str):
    if not ts_str:
        return None
    try:
        clean = ts_str.replace("Z", "+00:00")
        if len(clean) >= 5 and clean[-5] in ("+", "-") and ":" not in clean[-5:]:
            clean = clean[:-2] + ":" + clean[-2:]
        utc_dt = dt.datetime.fromisoformat(clean)
        return utc_dt.astimezone(dt.timezone(IST_OFFSET))
    except Exception:
        return None


def write_offline_benchmark(out_md, out_json, reason):
    payload = {
        "mode": "benchmark_fallback",
        "reason": reason,
        "generated_at": dt.datetime.now().isoformat(),
        "account": {"username": "grphx.in", "connected": False},
        "benchmarks_2026": {
            "sends_per_reach_target_pct": 1.5,
            "save_rate_target_pct": 2.5,
            "watch_time_completion_target_pct": 45.0,
            "outlier_promote_threshold": 2.0,
        },
        "recommended_posting_windows_ist": [
            {"days": "Tue / Thu / Fri", "window_ist": "18:30 – 20:30 IST", "why": "India post-work peak + UAE (17:00–19:00) & UK (13:00–15:00) overlap"},
            {"days": "Sat / Sun", "window_ist": "11:30 – 13:30 IST", "why": "Weekend streetwear discovery & Trial Reel velocity peak"},
        ],
        "media": [],
    }
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    lines = [
        f"## Instagram Organic Intelligence (`@grphx.in`) — {dt.date.today().isoformat()}",
        "",
        f"> **Status:** Benchmark Mode ({reason}). Once `META_ACCESS_TOKEN` (with `instagram_basic` + `instagram_manage_insights`) is pasted into `.env.meta`, this module pulls live Views, Reach, **Sends/Reach (DM Shares)**, Saves, and **Average Watch Time** automatically.",
        "",
        "### 2026 Instagram Algorithm North-Star KPIs (GRPHX Targets)",
        "| Signal | Target Benchmark | Why It Matters in 2026 |",
        "| :--- | :---: | :--- |",
        "| **Sends per Reach (DM Shares)** | **`>= 1.5%`** *(Viral: `>= 3.0%`)* | #1 ranking signal for cold non-follower distribution on Reels. |",
        "| **Save Rate (`Saved / Reach`)** | **`>= 2.5%`** | Strongest luxury streetwear purchase-intent signal (outfit inspo). |",
        "| **Avg Watch Time / Completion** | **`>= 45%` completion** *(Reels 7–15s)* | Governs whether Instagram expands a **Trial Reel** past the cold seed cohort. |",
        "| **Paid Promotion Trigger** | **`>= 2.0x` Median Views** | Graduate top organic Reels directly into Meta Ads Testing (GEM/Andromeda synergy). |",
        "",
        "### Calibrated Posting Windows (IST + International Overlap)",
        "- **Tue / Thu / Fri — `6:30 PM – 8:30 PM IST`:** Primary India Tier-1 evening scroll + UAE (5–7 PM) + UK (1–3 PM).",
        "- **Sat / Sun — `11:30 AM – 1:30 PM IST`:** Weekend discovery peak for styling carousels & Trial Reels.",
        "- **Facebook Reels Cross-Post:** Native cross-post every Reel (zero extra work, free Tier-1/2 India incremental reach).",
        "",
    ]
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"IG ORGANIC BENCHMARK WRITTEN: {out_md}")


def main():
    ap = argparse.ArgumentParser(description="Pull live Instagram Graph API organic insights for @grphx.in")
    ap.add_argument("--limit", type=int, default=25, help="Number of recent posts/Reels to inspect")
    ap.add_argument("--out-md", default="scratch/meta_reports/ig_organic_latest.md")
    ap.add_argument("--out-json", default="scratch/meta_reports/ig_organic_latest.json")
    args = ap.parse_args()

    env = load_env_file()
    token = env.get("META_ACCESS_TOKEN", "").strip()
    ig_id = env.get("IG_USER_ID", "").strip()

    if not token:
        write_offline_benchmark(args.out_md, args.out_json, "META_ACCESS_TOKEN not yet added to .env.meta")
        return

    try:
        account = discover_ig_account(token, ig_id)
    except Exception as e:
        write_offline_benchmark(args.out_md, args.out_json, f"IG API unavailable: {str(e)[:140]}")
        return

    raw_media = []
    media_note = ""
    if int(account.get("media_count") or 0) == 0:
        media_note = (
            f"Connected LIVE to @{account.get('username', 'grphx.in')} "
            f"({account.get('followers_count', 0):,} followers · 0 live posts — fresh grid ready for THE RESET launch!)."
        )
    else:
        try:
            media_res = graph_get(f"{account['id']}/media", token, {
                "fields": "id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count",
                "limit": str(args.limit),
            })
            raw_media = media_res.get("data", [])
        except Exception as e:
            media_note = (
                f"Connected LIVE to @{account.get('username', 'grphx.in')} "
                f"({account.get('followers_count', 0):,} followers · {account.get('media_count', 0)} posts). "
                f"Add `instagram_basic` + `instagram_manage_insights` to pull per-Reel watch time & shares ({str(e)[:80]})."
            )

    if not raw_media:
        write_offline_benchmark(
            args.out_md,
            args.out_json,
            media_note or f"Connected LIVE to @{account.get('username', 'grphx.in')} ({account.get('followers_count', 0):,} followers · 0 posts yet)",
        )
        return

    rows = []
    hour_buckets = defaultdict(list)
    day_buckets = defaultdict(list)

    for m in raw_media:
        ins = fetch_media_insights(m["id"], m.get("media_product_type"), token)
        reach = int(ins.get("reach", 0) or 0)
        views = int(ins.get("views", 0) or 0) or reach
        shares = int(ins.get("shares", 0) or 0)
        saved = int(ins.get("saved", 0) or 0)
        avg_watch_ms = float(ins.get("ig_reels_avg_watch_time", 0) or 0)
        avg_watch_s = round(avg_watch_ms / 1000.0, 2) if avg_watch_ms else 0.0
        sends_pct = round((shares / reach * 100.0), 2) if reach > 0 else 0.0
        save_pct = round((saved / reach * 100.0), 2) if reach > 0 else 0.0
        ist_dt = parse_ist(m.get("timestamp"))
        if ist_dt and views > 0:
            hour_buckets[ist_dt.hour].append(views)
            day_buckets[ist_dt.strftime("%a")].append(views)
        caption = (m.get("caption") or "").replace("\n", " ").strip()
        rows.append({
            "id": m["id"],
            "type": m.get("media_product_type") or m.get("media_type") or "POST",
            "timestamp_ist": ist_dt.strftime("%Y-%m-%d %H:%M IST") if ist_dt else m.get("timestamp", ""),
            "hook": caption[:72] + ("..." if len(caption) > 72 else ""),
            "permalink": m.get("permalink", ""),
            "views": views,
            "reach": reach,
            "shares": shares,
            "saved": saved,
            "likes": int(m.get("like_count", 0) or 0),
            "comments": int(m.get("comments_count", 0) or 0),
            "sends_per_reach_pct": sends_pct,
            "save_rate_pct": save_pct,
            "avg_watch_sec": avg_watch_s,
        })

    view_vals = [r["views"] for r in rows if r["views"] > 0]
    median_views = statistics.median(view_vals) if view_vals else 0
    for r in rows:
        r["outlier_score"] = round(r["views"] / median_views, 2) if median_views > 0 else 0.0
        r["promote_to_paid"] = (
            r["outlier_score"] >= 2.0 or r["sends_per_reach_pct"] >= 1.5 or r["save_rate_pct"] >= 2.5
        )

    best_hours = sorted(
        [(h, int(statistics.median(v)), len(v)) for h, v in hour_buckets.items()],
        key=lambda x: x[1],
        reverse=True,
    )[:3]
    best_days = sorted(
        [(d, int(statistics.median(v)), len(v)) for d, v in day_buckets.items()],
        key=lambda x: x[1],
        reverse=True,
    )[:3]

    payload = {
        "mode": "live_ig_graph_api",
        "generated_at": dt.datetime.now().isoformat(),
        "account": account,
        "median_views": int(median_views),
        "best_hours_ist": best_hours,
        "best_days_ist": best_days,
        "media": rows,
    }
    os.makedirs(os.path.dirname(args.out_json), exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    winners = [r for r in rows if r["promote_to_paid"]]
    top_sorted = sorted(rows, key=lambda x: x["views"], reverse=True)[:10]
    lines = [
        f"## Live Instagram Organic Intelligence (`@{account.get('username', 'grphx.in')}`) — {dt.date.today().isoformat()}",
        "",
        f"- **Followers:** `{account.get('followers_count', 'N/A')}` | **Posts Audited:** `{len(rows)}` | **Median Views:** `{int(median_views):,}` | **Paid-Ready Organic Winners:** `{len(winners)}`",
    ]
    if best_days or best_hours:
        d_str = ", ".join([f"**{d}** ({mv:,} med views)" for d, mv, _ in best_days])
        h_str = ", ".join([f"**{h:02d}:00 IST** ({mv:,} med views)" for h, mv, _ in best_hours])
        lines.append(f"- **Data-Backed Best Posting Days:** {d_str or 'Need more posts'}")
        lines.append(f"- **Data-Backed Best Posting Hours (IST):** {h_str or 'Need more posts'}")

    lines.extend([
        "",
        "### Top Performing Posts & Reels (Ranked by Views)",
        "| Date (IST) | Format | Views | Outlier | Sends/Reach | Save Rate | Avg Watch | Paid Ready? | Hook |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    for r in top_sorted:
        flag = "PROMOTE" if r["promote_to_paid"] else "Hold"
        wt = f"{r['avg_watch_sec']}s" if r["avg_watch_sec"] else "—"
        lines.append(
            f"| {r['timestamp_ist']} | {r['type']} | {r['views']:,} | {r['outlier_score']}x | "
            f"{r['sends_per_reach_pct']}% | {r['save_rate_pct']}% | {wt} | **{flag}** | "
            f"[{r['hook'] or 'View'}]({r['permalink']}) |"
        )
    lines.append("")
    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"LIVE IG ORGANIC REPORT READY: {args.out_md}")


if __name__ == "__main__":
    main()
