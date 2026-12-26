#!/usr/bin/env python3
"""
GRPHX™ Tunnel-Proof 24/7 Instagram DM Inbox Poller Failsafe (`ig_dm_inbox_poller.py`)
=====================================================================================
Root-cause failsafe against ephemeral `trycloudflare.com` URL rotations & Meta webhook drops.

Directly polls `https://graph.instagram.com/v21.0/me/conversations` every 60 seconds using
`IG_ACCESS_TOKEN` (zero tunnel or webhook callback dependency!).

Safety Guarantees:
  1. Only considers threads whose LATEST message is from an external user (NOT `@grphx.in` and NOT founder `@abhik_nandy`).
  2. Ignores messages older than `max_age_hours` (default 12h) so historical threads are never spammed.
  3. Deduplicates every `mid` in SQLite `ig_processed_mids` (shared with the real-time webhook) -> ZERO double-replies!
  4. Routes through `ig_dm_closer_agent.handle_webhook_payload()` -> full `grphx_dm_brain.py` topic isolation
     (Collabs/B2B get 0 product links; genuine shoppers get exact SKU/Architectural Utility links + sizing + waitlist).

Usage:
  python3 tools/grphx_autopilot/ig_dm_inbox_poller.py            # dry-run preview
  python3 tools/grphx_autopilot/ig_dm_inbox_poller.py --live     # live auto-reply
"""

import argparse
import json
import sqlite3
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "grphx-ig-dm-closer-agent" / "scripts"))
sys.path.insert(0, str(ROOT / "tools" / "grphx_trust"))

import ig_dm_closer_agent as ig
try:
    import grphx_trust_kernel as trust_kernel
except Exception:
    trust_kernel = None

IST = timezone(timedelta(hours=5, minutes=30))
STATE_PATH = ROOT / "scratch" / "autopilot" / "ig_dm_poller_state.json"
IGNORED_USERNAMES = {"grphx.in", "abhik_nandy"}


def _now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def _parse_iso(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        # Format from IG Graph API: '2026-12-26T10:59:26+0000'
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")
    except Exception:
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except Exception:
            return None


def _is_mid_processed(mid: str) -> bool:
    if not mid:
        return False
    con = sqlite3.connect(ig.DB_PATH)
    try:
        row = con.execute("SELECT 1 FROM ig_processed_mids WHERE mid = ? LIMIT 1", (mid,)).fetchone()
        return bool(row)
    finally:
        con.close()


def fetch_recent_conversations(ig_token: str, limit: int = 30, max_pages: int = 3) -> tuple[list[dict], int]:
    """P1.3 Cursor-paginated fetch so high-volume drop inboxes never miss older 24h threads."""
    url = (
        f"https://graph.instagram.com/v21.0/me/conversations"
        f"?fields=id,updated_time,participants,messages.limit(5){{id,message,from,created_time,attachments,story}}"
        f"&limit={int(limit)}&access_token={urllib.parse.quote(ig_token)}"
    )
    all_rows = []
    pages_fetched = 0
    seen_ids = set()
    while url and pages_fetched < max(1, int(max_pages)):
        req = urllib.request.Request(url, headers={"User-Agent": "GRPHX-IG-Poller/2.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        pages_fetched += 1
        batch = data.get("data") or []
        for row in batch:
            cid = row.get("id")
            if cid and cid not in seen_ids:
                seen_ids.add(cid)
                all_rows.append(row)
        url = (data.get("paging") or {}).get("next") or ""
        if not batch:
            break
    return all_rows, pages_fetched


def poll_once(live: bool = False, max_age_hours: float = 23.5, limit: int = 30, max_pages: int = 3) -> dict:
    if live and trust_kernel and trust_kernel.is_kill_switch_active():
        return {"last_poll_ist": _now_ist(), "ok": True, "live_mode": live, "blocked_by": "KILL_SWITCH_ACTIVE", "processed_count": 0}
    ig.init_db()
    env = ig.load_env()
    ig_tok = (env.get("IG_ACCESS_TOKEN") or "").strip()
    ig_id = (env.get("IG_USER_ID") or "17841472159385447").strip()
    if not ig_tok:
        return {"ok": False, "error": "IG_ACCESS_TOKEN missing in .env.meta"}

    try:
        convs, pages_fetched = fetch_recent_conversations(ig_tok, limit=limit, max_pages=max_pages)
    except Exception as exc:
        state = {"last_poll_ist": _now_ist(), "ok": False, "live_mode": live, "error": str(exc)[:200]}
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        return state
    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(hours=max_age_hours)

    checked = 0
    unanswered_candidates = []
    processed = []
    skipped = []

    for conv in convs:
        checked += 1
        msgs = (conv.get("messages") or {}).get("data") or []
        if not msgs:
            continue
        latest = msgs[0]
        frm = latest.get("from") or {}
        sender_id = str(frm.get("id") or "").strip()
        sender_uname = (frm.get("username") or frm.get("name") or "").strip()

        # Skip if latest message is from GRPHX itself or founder's personal handle
        if not sender_id or sender_id == ig_id or sender_uname.lower() in IGNORED_USERNAMES:
            continue

        mid = str(latest.get("id") or "").strip()
        created_dt = _parse_iso(latest.get("created_time") or "")
        if created_dt and created_dt < cutoff:
            skipped.append({"handle": sender_uname, "reason": "OLDER_THAN_WINDOW", "created": latest.get("created_time")})
            continue

        if _is_mid_processed(mid):
            skipped.append({"handle": sender_uname, "reason": "ALREADY_PROCESSED", "mid": mid[:20]})
            continue

        # Merge consecutive burst messages from the same sender (within last 3 msgs before any GRPHX reply)
        burst_texts = []
        for m in msgs:
            mf = m.get("from") or {}
            if str(mf.get("id") or "") != sender_id:
                break
            mt = (m.get("message") or "").strip()
            if mt:
                burst_texts.append(mt)
        burst_texts.reverse()
        combined_text = "\n".join(burst_texts).strip()
        has_att = bool(((latest.get("attachments") or {}).get("data") or []) or latest.get("story"))
        if not combined_text and not has_att:
            skipped.append({"handle": sender_uname, "reason": "EMPTY_MESSAGE"})
            continue

        unanswered_candidates.append({
            "handle": sender_uname,
            "sender_id": sender_id,
            "mid": mid,
            "created_time": latest.get("created_time"),
            "text": combined_text,
        })

        # Synthesize standard Meta IG webhook payload so handle_webhook_payload() runs the exact same
        # brain, context, deduplication, waitlist sync, and reply pipeline!
        fake_event = {
            "object": "instagram",
            "entry": [{
                "id": ig_id,
                "messaging": [{
                    "sender": {"id": sender_id},
                    "recipient": {"id": ig_id},
                    "message": {
                        "mid": mid,
                        "text": combined_text,
                        "attachments": ((latest.get("attachments") or {}).get("data") or []),
                    },
                }],
            }],
        }

        if live:
            res = ig.ingest_ig_webhook(fake_event, live_reply=True)
            processed.append({
                "handle": sender_uname,
                "sender_id": sender_id,
                "mid": mid[:22],
                "live_sent": True,
                "results": res,
            })
        else:
            # Dry-run: preview exact reply without mutating ig_processed_mids or sending live DM
            ctx = ig.load_sender_context(sender_id)
            hist = ig.load_recent_sender_history(sender_id, limit=4)
            draft = ig.generate_ig_closer_reply(
                sender_uname,
                combined_text,
                channel="DM",
                context=ctx,
                recent_history=hist,
            )
            processed.append({
                "handle": sender_uname,
                "sender_id": sender_id,
                "mid": mid[:22],
                "live_sent": False,
                "inbound_preview": combined_text[:160],
                "detected_intent": draft.get("intent"),
                "skip_reply": bool(draft.get("skip_reply")),
                "reply_preview": (draft.get("reply") or "")[:320],
            })

    state = {
        "last_poll_ist": _now_ist(),
        "last_watermark_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": True,
        "live_mode": live,
        "pages_fetched": pages_fetched,
        "conversations_checked": checked,
        "unanswered_found": len(unanswered_candidates),
        "processed_count": len(processed),
        "processed": processed,
        "skipped_count": len(skipped),
    }
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def main():
    ap = argparse.ArgumentParser(description="GRPHX™ 24/7 Tunnel-Proof IG DM Inbox Poller")
    ap.add_argument("--live", action="store_true", help="Send live IG DM replies to unanswered recent messages")
    ap.add_argument("--max-age-hours", type=float, default=23.5, help="Ignore messages older than N hours (Meta 24h window)")
    ap.add_argument("--limit", type=int, default=30, help="Number of recent conversations to poll")
    args = ap.parse_args()

    out = poll_once(live=args.live, max_age_hours=args.max_age_hours, limit=args.limit)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
