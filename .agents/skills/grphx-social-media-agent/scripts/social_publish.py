#!/usr/bin/env python3
"""
GRPHX Multi-Platform Social Media Publisher (Safe Dry-Run First)
Supports official Meta Graph API publishing to:
  - Instagram (@grphx.in): photo, carousel (multi-slide), reel, story
  - Facebook Page (Grphx): photo, carousel (multi-photo), reel/video, text
NEVER publishes live unless --execute is explicitly passed after user approval.
"""

import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
LOG_PATH = os.path.join(ROOT, "scratch", "social_reports", "publish_log.json")
GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_IG_ID = "17841472159385447"
DEFAULT_FB_PAGE_ID = "637993766074627"


def load_env():
    env = {}
    for fname in [".env.meta", ".env.social"]:
        path = os.path.join(ROOT, fname)
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for l in f:
                l = l.strip()
                if l and not l.startswith("#") and "=" in l:
                    k, v = l.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def api_call(endpoint, token, params=None, method="GET"):
    p = dict(params or {})
    p["access_token"] = token
    if method == "GET":
        url = f"{GRAPH}/{endpoint}?{urllib.parse.urlencode(p)}"
        req = urllib.request.Request(url, method="GET")
    else:
        url = f"{GRAPH}/{endpoint}"
        data = urllib.parse.urlencode(p).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Meta API HTTP {e.code} on {endpoint}: {body}")


def wait_ig_container(cid, token, max_polls=30, delay_s=3):
    for _ in range(max_polls):
        st = api_call(cid, token, {"fields": "status_code,status"})
        code = st.get("status_code")
        if code == "FINISHED":
            return True
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"IG container {cid} failed: {st}")
        time.sleep(delay_s)
    raise RuntimeError(f"IG container {cid} timed out waiting for FINISHED.")


def log_publish(record):
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    logs = []
    if os.path.exists(LOG_PATH):
        try:
            logs = json.load(open(LOG_PATH))
        except Exception:
            logs = []
    logs.append(record)
    with open(LOG_PATH, "w") as f:
        json.dump(logs, f, indent=2, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser(description="GRPHX Safe Social Media Publisher")
    ap.add_argument("--platform", required=True, choices=["instagram", "facebook"])
    ap.add_argument("--type", required=True, choices=["photo", "carousel", "reel", "story", "text"])
    ap.add_argument("--media-url", default="", help="Single public HTTPS URL of image/video")
    ap.add_argument("--media-urls", default="", help="Comma-separated public HTTPS URLs for multi-slide carousel")
    ap.add_argument("--cover-url", default="", help="Optional public HTTPS JPEG URL for Instagram Reel cover image")
    ap.add_argument("--caption", default="", help="Post caption text")
    ap.add_argument("--share-to-feed", action="store_true", default=True, help="Share IG Reel to Main Grid feed")
    ap.add_argument("--execute", action="store_true", help="Actually publish live (omit for safe --dry-run)")
    args = ap.parse_args()

    urls = [u.strip() for u in args.media_urls.split(",") if u.strip()] if args.media_urls else ([args.media_url.strip()] if args.media_url.strip() else [])

    env = load_env()
    tok = env.get("META_ACCESS_TOKEN", "")
    ig_id = env.get("IG_USER_ID", DEFAULT_IG_ID)
    fb_id = env.get("FB_PAGE_ID", DEFAULT_FB_PAGE_ID)

    if not tok:
        sys.exit("ERROR: META_ACCESS_TOKEN missing in .env.meta")

    dbg = api_call("debug_token", tok, {"input_token": tok}).get("data", {})
    scopes = dbg.get("scopes", [])
    req_scope = "instagram_content_publish" if args.platform == "instagram" else "pages_manage_posts"

    preview = {
        "mode": "LIVE_EXECUTE" if args.execute else "DRY_RUN_PREVIEW",
        "platform": args.platform,
        "type": args.type,
        "target_id": ig_id if args.platform == "instagram" else fb_id,
        "media_count": len(urls),
        "media_urls": urls,
        "cover_url": args.cover_url.strip(),
        "caption": args.caption,
        "required_scope": req_scope,
        "scope_granted": req_scope in scopes,
    }
    print(json.dumps(preview, indent=2, ensure_ascii=False))

    if not args.execute:
        print("\n[DRY-RUN] Nothing published. Pass --execute only after explicit user approval.")
        return

    if req_scope not in scopes:
        sys.exit(f"BLOCKED: Token is missing required scope '{req_scope}'. Re-generate token with '{req_scope}' enabled in Graph API Explorer.")

    if args.platform == "instagram":
        if not urls or not all(u.startswith("https://") for u in urls):
            sys.exit("ERROR: Instagram Graph API requires public https:// media URL(s).")

        if args.type == "carousel":
            if len(urls) < 2 or len(urls) > 10:
                sys.exit("ERROR: Instagram Carousel requires between 2 and 10 media URLs.")
            child_ids = []
            for idx, u in enumerate(urls, 1):
                is_vid = u.lower().endswith((".mp4", ".mov"))
                child_payload = {"is_carousel_item": "true"}
                if is_vid:
                    child_payload["media_type"] = "VIDEO"
                    child_payload["video_url"] = u
                else:
                    child_payload["image_url"] = u
                c_res = api_call(f"{ig_id}/media", tok, child_payload, method="POST")
                cid = c_res["id"]
                print(f"  Created carousel slide {idx}/{len(urls)}: {cid}")
                if is_vid:
                    wait_ig_container(cid, tok)
                child_ids.append(cid)
            parent = api_call(f"{ig_id}/media", tok, {
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": args.caption,
            }, method="POST")
            pid = parent["id"]
            wait_ig_container(pid, tok)
            pub = api_call(f"{ig_id}/media_publish", tok, {"creation_id": pid}, method="POST")
        elif args.type == "reel":
            reel_payload = {
                "media_type": "REELS",
                "video_url": urls[0],
                "caption": args.caption,
                "share_to_feed": "true" if args.share_to_feed else "false",
            }
            if args.cover_url.strip():
                reel_payload["cover_url"] = args.cover_url.strip()
            container = api_call(f"{ig_id}/media", tok, reel_payload, method="POST")
            cid = container["id"]
            print(f"  Created IG Reel container: {cid} (waiting for processing...)")
            wait_ig_container(cid, tok)
            pub = api_call(f"{ig_id}/media_publish", tok, {"creation_id": cid}, method="POST")
        elif args.type == "story":
            is_vid = urls[0].lower().endswith((".mp4", ".mov"))
            sp = {"media_type": "STORIES"}
            sp["video_url" if is_vid else "image_url"] = urls[0]
            container = api_call(f"{ig_id}/media", tok, sp, method="POST")
            cid = container["id"]
            if is_vid:
                wait_ig_container(cid, tok)
            pub = api_call(f"{ig_id}/media_publish", tok, {"creation_id": cid}, method="POST")
        else:
            container = api_call(f"{ig_id}/media", tok, {
                "image_url": urls[0],
                "caption": args.caption,
            }, method="POST")
            cid = container["id"]
            wait_ig_container(cid, tok)
            pub = api_call(f"{ig_id}/media_publish", tok, {"creation_id": cid}, method="POST")

        print("PUBLISHED TO INSTAGRAM:", pub)
        log_publish({"timestamp": datetime.datetime.now().isoformat(), "platform": "instagram", "type": args.type, "result": pub, "caption": args.caption[:120]})

    elif args.platform == "facebook":
        accts = api_call("me/accounts", tok, {"fields": "id,access_token"}).get("data", [])
        ptok = next((a["access_token"] for a in accts if a.get("id") == fb_id), tok)
        if args.type == "text":
            pub = api_call(f"{fb_id}/feed", ptok, {"message": args.caption}, method="POST")
        elif args.type == "carousel":
            attached = {}
            for idx, u in enumerate(urls):
                p_res = api_call(f"{fb_id}/photos", ptok, {"url": u, "published": "false"}, method="POST")
                attached[f"attached_media[{idx}]"] = json.dumps({"media_fbid": p_res["id"]})
            attached["message"] = args.caption
            pub = api_call(f"{fb_id}/feed", ptok, attached, method="POST")
        elif args.type == "photo":
            pub = api_call(f"{fb_id}/photos", ptok, {"url": urls[0], "caption": args.caption}, method="POST")
        else:
            pub = api_call(f"{fb_id}/videos", ptok, {"file_url": urls[0], "description": args.caption}, method="POST")
        print("PUBLISHED TO FACEBOOK PAGE:", pub)
        log_publish({"timestamp": datetime.datetime.now().isoformat(), "platform": "facebook", "type": args.type, "result": pub, "caption": args.caption[:120]})


if __name__ == "__main__":
    main()
