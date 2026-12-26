#!/usr/bin/env python3
"""
GRPHX Multi-Platform Social Media Analytics Puller
Pulls live organic data from:
  - Instagram Business (@grphx.in) via Meta Graph API
  - Facebook Page (Grphx) via Meta Graph API
  - Optional YouTube Shorts (via YOUTUBE_API_KEY + YOUTUBE_CHANNEL_ID in .env.social)
  - Optional Pinterest (via PINTEREST_ACCESS_TOKEN in .env.social)
Writes:
  - scratch/social_reports/social_analytics_latest.json
  - scratch/social_reports/SOCIAL_PERFORMANCE_REPORT.md
"""

import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
OUT_DIR = os.path.join(ROOT, "scratch", "social_reports")
os.makedirs(OUT_DIR, exist_ok=True)

GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_IG_ID = "17841472159385447"
DEFAULT_FB_PAGE_ID = "637993766074627"


def load_env_files():
    env = {}
    for fname in [".env.meta", ".env.social"]:
        path = os.path.join(ROOT, fname)
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "GRPHX-SocialAgent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return {"_error": f"HTTP {e.code}", "_detail": body[:300]}
    except Exception as e:
        return {"_error": str(e)}


def graph_get(endpoint, token, params=None):
    p = dict(params or {})
    p["access_token"] = token
    return http_get(f"{GRAPH}/{endpoint}?{urllib.parse.urlencode(p)}")


def pull_instagram(token, ig_id, scopes):
    res = {
        "platform": "instagram",
        "account_id": ig_id,
        "profile": {},
        "media": [],
        "insights_enabled": "instagram_manage_insights" in scopes,
        "publish_enabled": "instagram_content_publish" in scopes,
    }
    prof = graph_get(ig_id, token, {"fields": "id,username,name,followers_count,follows_count,media_count"})
    res["profile"] = prof
    if "_error" in prof:
        return res

    media_resp = graph_get(f"{ig_id}/media", token, {
        "fields": "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count",
        "limit": 20,
    })
    items = media_resp.get("data", []) if isinstance(media_resp, dict) else []

    for m in items:
        entry = {
            "id": m.get("id"),
            "type": m.get("media_product_type") or m.get("media_type"),
            "timestamp": m.get("timestamp"),
            "permalink": m.get("permalink"),
            "caption_preview": (m.get("caption") or "").replace("\n", " ")[:90],
            "likes": m.get("like_count", 0),
            "comments": m.get("comments_count", 0),
            "reach": None,
            "views": None,
            "saved": None,
            "shares": None,
            "save_rate_pct": None,
            "share_rate_pct": None,
            "verdict": "HOLD",
        }
        if res["insights_enabled"]:
            metrics = "reach,saved,shares,views" if entry["type"] == "REELS" else "reach,saved,shares"
            ins = graph_get(f"{m['id']}/insights", token, {"metric": metrics})
            for row in ins.get("data", []) if isinstance(ins, dict) else []:
                val = (row.get("values") or [{}])[0].get("value")
                if row.get("name") in entry:
                    entry[row["name"]] = val
            reach = entry["reach"] or 0
            if reach > 0:
                entry["save_rate_pct"] = round(((entry["saved"] or 0) / reach) * 100.0, 2)
                entry["share_rate_pct"] = round(((entry["shares"] or 0) / reach) * 100.0, 2)
                if entry["share_rate_pct"] >= 1.5 or entry["save_rate_pct"] >= 2.5:
                    entry["verdict"] = "WINNER -> GRADUATE TO META AD"
                elif reach >= 1000 and entry["share_rate_pct"] < 0.5:
                    entry["verdict"] = "WEAK HOOK -> TEST NEW 0-2S"
        res["media"].append(entry)
    return res


def pull_facebook_page(token, page_id, scopes):
    res = {
        "platform": "facebook_page",
        "page_id": page_id,
        "profile": {},
        "posts": [],
        "publish_enabled": "pages_manage_posts" in scopes,
    }
    # Resolve Page Access Token from /me/accounts so page endpoints work cleanly
    accts = graph_get("me/accounts", token, {"fields": "id,name,access_token,fan_count,followers_count"})
    page_tok = token
    for p in accts.get("data", []) if isinstance(accts, dict) else []:
        if p.get("id") == page_id:
            page_tok = p.get("access_token") or token
            res["profile"] = {
                "id": p.get("id"),
                "name": p.get("name"),
                "followers_count": p.get("followers_count"),
                "fan_count": p.get("fan_count"),
            }
            break

    if not res["profile"]:
        res["profile"] = graph_get(page_id, page_tok, {"fields": "id,name,followers_count,fan_count"})

    posts = graph_get(f"{page_id}/published_posts", page_tok, {
        "fields": "id,message,created_time,permalink_url,shares,likes.summary(true),comments.summary(true)",
        "limit": 10,
    })
    for post in posts.get("data", []) if isinstance(posts, dict) else []:
        res["posts"].append({
            "id": post.get("id"),
            "created_time": post.get("created_time"),
            "permalink": post.get("permalink_url"),
            "message_preview": (post.get("message") or "").replace("\n", " ")[:90],
            "likes": (post.get("likes", {}).get("summary") or {}).get("total_count", 0),
            "comments": (post.get("comments", {}).get("summary") or {}).get("total_count", 0),
            "shares": (post.get("shares") or {}).get("count", 0),
        })
    return res


def pull_youtube(env):
    key = env.get("YOUTUBE_API_KEY")
    cid = env.get("YOUTUBE_CHANNEL_ID")
    if not key or not cid:
        return {"platform": "youtube", "connected": False, "note": "Add YOUTUBE_API_KEY and YOUTUBE_CHANNEL_ID to .env.social to enable."}
    url = f"https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&id={urllib.parse.quote(cid)}&key={urllib.parse.quote(key)}"
    data = http_get(url)
    return {"platform": "youtube", "connected": "_error" not in data, "data": data}


def pull_pinterest(env):
    ptok = env.get("PINTEREST_ACCESS_TOKEN")
    if not ptok:
        return {"platform": "pinterest", "connected": False, "note": "Add PINTEREST_ACCESS_TOKEN to .env.social to enable."}
    data = http_get("https://api.pinterest.com/v5/user_account", headers={"Authorization": f"Bearer {ptok}"})
    return {"platform": "pinterest", "connected": "_error" not in data, "data": data}


def main():
    env = load_env_files()
    tok = env.get("META_ACCESS_TOKEN", "")
    ig_id = env.get("IG_USER_ID", DEFAULT_IG_ID)
    fb_id = env.get("FB_PAGE_ID", DEFAULT_FB_PAGE_ID)

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
    dbg = graph_get("debug_token", tok, {"input_token": tok}).get("data", {}) if tok else {}
    scopes = dbg.get("scopes", []) if isinstance(dbg, dict) else []
    exp = dbg.get("expires_at", 0)
    exp_str = "NEVER" if exp == 0 else datetime.datetime.fromtimestamp(exp).strftime("%Y-%m-%d %H:%M IST")

    report = {
        "generated_at": now,
        "meta_token": {
            "valid": dbg.get("is_valid", False),
            "expires": exp_str,
            "scopes": scopes,
            "missing_recommended_scopes": [
                s for s in ["instagram_manage_insights", "instagram_content_publish", "pages_manage_posts", "read_insights"]
                if s not in scopes
            ],
        },
        "instagram": pull_instagram(tok, ig_id, scopes) if tok else {"_error": "Missing META_ACCESS_TOKEN"},
        "facebook": pull_facebook_page(tok, fb_id, scopes) if tok else {"_error": "Missing META_ACCESS_TOKEN"},
        "youtube": pull_youtube(env),
        "pinterest": pull_pinterest(env),
    }

    json_path = os.path.join(OUT_DIR, "social_analytics_latest.json")
    with open(json_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # Render clean Markdown Executive Summary
    ig_prof = report["instagram"].get("profile", {})
    fb_prof = report["facebook"].get("profile", {})
    md = [
        f"# GRPHX Social Media Performance Report ({now})",
        "",
        "## 1. Platform Connections & Token Health",
        f"- **Meta Token:** Valid=`{report['meta_token']['valid']}` · Expires=`{exp_str}`",
        f"- **Instagram (`@{ig_prof.get('username', 'grphx.in')}`):** `{ig_prof.get('followers_count', '?')}` followers · `{ig_prof.get('media_count', '?')}` live grid posts · Deep Insights=`{report['instagram'].get('insights_enabled')}` · API Publish=`{report['instagram'].get('publish_enabled')}`",
        f"- **Facebook Page (`{fb_prof.get('name', 'Grphx')}`):** `{fb_prof.get('followers_count', '?')}` followers · `{len(report['facebook'].get('posts', []))}` recent posts · API Publish=`{report['facebook'].get('publish_enabled')}`",
        f"- **YouTube Shorts:** `{'CONNECTED' if report['youtube'].get('connected') else 'NOT CONNECTED (add keys to .env.social)'}`",
        f"- **Pinterest:** `{'CONNECTED' if report['pinterest'].get('connected') else 'NOT CONNECTED (add token to .env.social)'}`",
    ]
    missing = report["meta_token"]["missing_recommended_scopes"]
    if missing:
        md.append(f"- **Optional Scopes to Unlock Full Auto-Publish & Deep IG Insights:** `{', '.join(missing)}`")

    md.extend(["", "## 2. Instagram Recent Posts (`@grphx.in`)"])
    ig_media = report["instagram"].get("media", [])
    if not ig_media:
        md.append("_No published grid posts yet (`media_count: 0`). Upload Pin #1 today to start tracking Reach, DM Shares, Saves, and Watch Time._")
    else:
        md.append("| Date | Type | Likes | Comments | Reach | Saves (%) | Shares (%) | Verdict | Caption |")
        md.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
        for m in ig_media:
            dt = (m.get("timestamp") or "")[:10]
            sv = f"{m['saved']} ({m['save_rate_pct']}%)" if m.get("saved") is not None else "-"
            sh = f"{m['shares']} ({m['share_rate_pct']}%)" if m.get("shares") is not None else "-"
            md.append(f"| {dt} | {m['type']} | {m['likes']} | {m['comments']} | {m.get('reach') or '-'} | {sv} | {sh} | **{m['verdict']}** | {m['caption_preview']} |")

    md.extend(["", "## 3. Facebook Page Recent Posts (`Grphx`)"])
    fb_posts = report["facebook"].get("posts", [])
    if not fb_posts:
        md.append("_No recent published Facebook Page posts found._")
    else:
        md.append("| Date | Likes | Comments | Shares | Message |")
        md.append("| :--- | :---: | :---: | :---: | :--- |")
        for p in fb_posts:
            dt = (p.get("created_time") or "")[:10]
            md.append(f"| {dt} | {p['likes']} | {p['comments']} | {p['shares']} | {p['message_preview']} |")

    md_path = os.path.join(OUT_DIR, "SOCIAL_PERFORMANCE_REPORT.md")
    with open(md_path, "w") as f:
        f.write("\n".join(md) + "\n")

    print(f"Saved JSON: {json_path}")
    print(f"Saved Report: {md_path}")
    print("\n".join(md))


if __name__ == "__main__":
    main()
