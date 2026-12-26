#!/usr/bin/env python3
"""
GRPHX™ — Autonomous 01.01.2027 VIP Waitlist & Drop-Day Broadcast Agent
- Syncs live Shopify Waitlist (`launch-notify-jan1`, `drop-notify`, `waitlist`) & Customers via Admin GraphQL
- Unifies WhatsApp / Order / Cart leads while honoring all STOP opt-outs
- 4-Wave Monochrome Luxury Launch Sequence (T-24h Teaser, T-1h VIP Early Access, T-00:00 Drop Live, T+18h Low-Stock)
- Sends sleek monochrome HTML+Text launch emails via verified grphx.shop@gmail.com SMTP & WhatsApp Cloud API
- SQLite per-wave deduplication ledger (zero accidental double sends)
"""

import argparse
import json
import os
import re
import smtplib
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

WORKSPACE = Path("/Users/abhiknandy/Documents/GRPHX-Website")
OUT_DIR = WORKSPACE / "scratch" / "vip_drop_blast"
DB_PATH = OUT_DIR / "vip_drop_ledger.db"
LATEST_JSON = OUT_DIR / "vip_drop_latest.json"
GRAPH_WA = "https://graph.facebook.com/v21.0"
SHOPIFY_API_VERSION = "2025-01"
IST = timezone(timedelta(hours=5, minutes=30))

WAVES = [
    {
        "id": "W1_T24H",
        "label": "Wave 1 · Drop-Eve Countdown Teaser",
        "scheduled_ist": "Thu 31 Dec · 12:00 IST",
        "subject": "TOMORROW — GRPHX 01.01.2027 THE RESET",
        "headline": "TOMORROW: THE RESET.",
        "eyebrow": "GRPHX // VIP WAITLIST BRIEFING",
        "body": (
            "16 architectural silhouettes launch tomorrow, 01.01.2027.\n\n"
            "Because you are on the GRPHX VIP Waitlist, your private early-access link + 5% OFF code drops on WhatsApp first at 7:00 PM IST on 1 Jan — one hour before the public drop at 8:00 PM IST.\n\n"
            "Key pieces in Drop 01: Double-Waist Stripe Cutout Jeans (₹4,999), Cropped Bomber Shrug (₹2,499), Front-Zip Racerback Sports Bra (₹1,499), Balloon Cargo Trackpant (₹2,499), and Sculptural Barrel Jeans (₹4,799). THE RESET dispatch starts from 3rd January 2027.\n\n"
            "In-stock essentials (330 GSM Contrast Stitch & Zip-Hem Trackpants ₹1,799, Heavyweight Tees ₹1,099) dispatch within 48 hours · Free shipping across India · Full COD up to ₹1,599 (10% advance above ₹1,599)."
        ),
        "cta_label": "PREVIEW THE RESET →",
        "cta_url": "https://www.grphx.in/collections/the-reset",
        "wa_text": (
            "GRPHX // TOMORROW.\n"
            "01.01.2027 THE RESET launches 16 silhouettes.\n"
            "Waitlist members get the private link + 5% OFF code right here on WhatsApp at 7:00 PM IST tomorrow (1 hour before the 8:00 PM public drop). THE RESET dispatch starts from 3rd January 2027.\n"
            "Preview now: https://www.grphx.in/collections/the-reset"
        ),
    },
    {
        "id": "W2_VIP_EARLY",
        "label": "Wave 2 · 7:00 PM IST VIP Early Access (WhatsApp + 5% OFF)",
        "scheduled_ist": "Fri 01 Jan · 19:00 IST",
        "subject": "YOU'RE IN EARLY — GRPHX THE RESET VIP ACCESS (7PM IST)",
        "headline": "VIP EARLY ACCESS IS OPEN.",
        "eyebrow": "GRPHX // 7:00 PM IST · 1 HOUR BEFORE PUBLIC",
        "body": (
            "The doors are open exclusively for our VIP Waitlist one hour before the 8:00 PM IST public drop.\n\n"
            "• Cropped Bomber Shrug — ₹2,499: https://www.grphx.in/products/cropped-bomber-shrug-black\n"
            "• Front-Zip Racerback Sports Bra — ₹1,499: https://www.grphx.in/products/front-zip-racerback-sports-bra\n"
            "• Balloon Cargo Trackpant — ₹2,499: https://www.grphx.in/products/balloon-cargo-trackpant\n"
            "• Double-Waist Stripe Cutout Jeans — ₹4,999: https://www.grphx.in/products/double-waist-stripe-cutout-jeans-ice-blue\n\n"
            "Use your VIP WhatsApp 5% OFF code at checkout. Free shipping across India · Full COD up to ₹1,599 (10% advance above ₹1,599) · 7-day size exchange. THE RESET dispatch starts from 3rd January 2027."
        ),
        "cta_label": "ENTER PRIVATE DROP →",
        "cta_url": "https://www.grphx.in/collections/the-reset",
        "wa_text": (
            "GRPHX // VIP EARLY ACCESS IS LIVE (7PM IST).\n"
            "1 hour before the 8pm public drop — use your 5% OFF waitlist code at checkout:\n"
            "• Cropped Bomber Shrug: https://www.grphx.in/products/cropped-bomber-shrug-black\n"
            "• Zip Sports Bra: https://www.grphx.in/products/front-zip-racerback-sports-bra\n"
            "• Balloon Cargo: https://www.grphx.in/products/balloon-cargo-trackpant\n"
            "• Double-Waist Jeans: https://www.grphx.in/products/double-waist-stripe-cutout-jeans-ice-blue\n"
            "Full collection: https://www.grphx.in/collections/the-reset"
        ),
    },
    {
        "id": "W3_DROP_LIVE",
        "label": "Wave 3 · 8:00 PM IST Public Drop Live",
        "scheduled_ist": "Fri 01 Jan · 20:00 IST",
        "subject": "01.01.2027 — THE RESET IS LIVE | GRPHX",
        "headline": "THE RESET IS LIVE.",
        "eyebrow": "GRPHX // 01.01.2027 · 8:00 PM IST PUBLIC DROP",
        "body": (
            "Not made to fit in. All 16 architectural silhouettes of THE RESET are now officially live on www.grphx.in.\n\n"
            "• Prepaid orders get 3% OFF + priority dispatch\n"
            "• Free shipping across India · Full COD up to ₹1,599 (10% advance above ₹1,599)\n"
            "• 7-day size exchange · THE RESET dispatch starts from 3rd January 2027"
        ),
        "cta_label": "SHOP THE RESET →",
        "cta_url": "https://www.grphx.in/collections/the-reset",
        "wa_text": (
            "01.01.2027 — THE RESET IS LIVE (8PM IST).\n"
            "16 silhouettes unlocked. Prepaid orders get 3% OFF + priority dispatch. THE RESET dispatch starts from 3rd January 2027.\n"
            "Shop now: https://www.grphx.in/collections/the-reset"
        ),
    },
    {
        "id": "W4_LOW_STOCK",
        "label": "Wave 4 · First Batch Moving Fast Alert",
        "scheduled_ist": "Sat 02 Jan · 12:00 IST",
        "subject": "FINAL UNITS MOVING — GRPHX DROP 01",
        "headline": "FIRST BATCH MOVING FAST.",
        "eyebrow": "GRPHX // INVENTORY ALERT",
        "body": (
            "Core sizes across Drop 01 and our Final Archive Men's Tees are running thin.\n\n"
            "THE RESET dispatch starts from 3rd January 2027 (in-stock essentials dispatch within 48 hours). Prepaid orders get 3% OFF + priority dispatch."
        ),
        "cta_label": "SECURE YOUR SIZE →",
        "cta_url": "https://www.grphx.in/collections/the-reset",
        "wa_text": (
            "GRPHX // FIRST BATCH MOVING FAST.\n"
            "Core sizes across THE RESET are running low. Dispatch starts from 3rd January 2027 (3% OFF on Prepaid).\n"
            "Lock yours now: https://www.grphx.in/collections/the-reset"
        ),
    },
]
WAVE_BY_ID = {w["id"]: w for w in WAVES}


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def load_env() -> dict:
    env = dict(os.environ)
    for fn in (".env.shopify", ".env.meta", ".env.delhivery"):
        p = WORKSPACE / fn
        if p.exists():
            for ln in p.read_text(encoding="utf-8").splitlines():
                ln = ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                k, v = ln.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D+", "", str(raw or ""))
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    if len(digits) >= 12 and digits.startswith("91"):
        return digits[:12]
    return ""


def init_db() -> sqlite3.Connection:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vip_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contact_key TEXT UNIQUE NOT NULL,
            name TEXT DEFAULT '',
            email TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            source TEXT NOT NULL,
            tags TEXT DEFAULT '',
            interest_note TEXT DEFAULT '',
            opted_out INTEGER DEFAULT 0,
            added_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS blast_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            wave_id TEXT NOT NULL,
            channel TEXT NOT NULL,
            contact_key TEXT NOT NULL,
            recipient TEXT NOT NULL,
            status TEXT NOT NULL,
            detail TEXT DEFAULT '',
            UNIQUE(wave_id, channel, contact_key)
        )
        """
    )
    conn.commit()
    return conn


def get_opted_out_phones() -> set[str]:
    opted = set()
    db_checks = [
        (WORKSPACE / "scratch" / "wa_concierge" / "inbox_ledger.db", "SELECT phone FROM messages WHERE detected_intent='OPT_OUT'"),
        (WORKSPACE / "scratch" / "order_concierge" / "order_lifecycle_ledger.db", "SELECT phone FROM opt_outs"),
        (WORKSPACE / "scratch" / "cart_recovery" / "recovery_ledger.db", "SELECT phone FROM opt_outs"),
    ]
    for dbp, sql in db_checks:
        if not dbp.exists():
            continue
        try:
            c = sqlite3.connect(str(dbp))
            for (ph,) in c.execute(sql).fetchall():
                n = normalize_phone(ph)
                if n:
                    opted.add(n)
            c.close()
        except Exception:
            pass
    return opted


def upsert_contact(conn: sqlite3.Connection, name: str, email: str, phone: str, source: str, tags: str = "", note: str = "", opted_out: int = 0):
    em = (email or "").strip().lower()
    ph = normalize_phone(phone)
    if not em and not ph:
        return
    key = em if em else f"wa:{ph}"
    ts = now_ist()
    row = conn.execute("SELECT id, name, email, phone, source, tags, interest_note, opted_out FROM vip_contacts WHERE contact_key=?", (key,)).fetchone()
    if row:
        new_name = name.strip() or row[1]
        new_em = em or row[2]
        new_ph = ph or row[3]
        # Upgrade source priority: SHOPIFY_WAITLIST > SHOPIFY_BUYER > MANUAL_VIP > WA_LEAD
        prio = {"SHOPIFY_WAITLIST": 4, "SHOPIFY_BUYER": 3, "MANUAL_VIP": 2, "WA_LEAD": 1, "SHOPIFY_CUSTOMER": 1}
        new_src = source if prio.get(source, 0) >= prio.get(row[4], 0) else row[4]
        merged_tags = ", ".join(sorted({t.strip() for t in f"{row[5]},{tags}".split(",") if t.strip()}))
        new_note = note.strip() or row[6]
        new_opt = max(int(opted_out), int(row[7] or 0))
        conn.execute(
            "UPDATE vip_contacts SET name=?, email=?, phone=?, source=?, tags=?, interest_note=?, opted_out=?, updated_at=? WHERE id=?",
            (new_name, new_em, new_ph, new_src, merged_tags, new_note, new_opt, ts, row[0]),
        )
    else:
        conn.execute(
            "INSERT INTO vip_contacts (contact_key, name, email, phone, source, tags, interest_note, opted_out, added_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (key, name.strip() or "GRPHX VIP", em, ph, source, tags, note.strip(), int(opted_out), ts, ts),
        )


def sync_shopify_customers(env: dict, conn: sqlite3.Connection, opted_phones: set[str]) -> dict:
    shop = env.get("SHOPIFY_SHOP", "").strip()
    cid = env.get("SHOPIFY_CLIENT_ID", "").strip()
    csec = env.get("SHOPIFY_CLIENT_SECRET", "").strip()
    if not (shop and cid and csec):
        return {"ok": False, "error": "Missing .env.shopify credentials", "fetched": 0}

    try:
        tok_req = urllib.request.Request(
            f"https://{shop}/admin/oauth/access_token",
            data=urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": csec}).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        tok = json.loads(urllib.request.urlopen(tok_req, timeout=15).read().decode())["access_token"]
        gql = """
        {
          customers(first: 100, sortKey: UPDATED_AT, reverse: true) {
            edges {
              node {
                id
                firstName
                lastName
                email
                phone
                tags
                note
                numberOfOrders
              }
            }
          }
        }
        """
        req = urllib.request.Request(
            f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json",
            data=json.dumps({"query": gql}).encode("utf-8"),
            headers={"X-Shopify-Access-Token": tok, "Content-Type": "application/json"},
            method="POST",
        )
        res = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
        edges = (((res.get("data") or {}).get("customers") or {}).get("edges")) or []
        waitlist_cnt = 0
        for edge in edges:
            n = edge.get("node") or {}
            name = f"{n.get('firstName') or ''} {n.get('lastName') or ''}".strip() or "GRPHX VIP"
            email = (n.get("email") or "").strip()
            tags_list = n.get("tags") or []
            tags_str = ", ".join(tags_list)
            note = (n.get("note") or "").strip()
            # Also extract wa:+91... tag from our PDP 01.01 waitlist form!
            phone = (n.get("phone") or "").strip()
            if not phone:
                for tg in tags_list:
                    if tg.lower().startswith("wa:"):
                        phone = tg.split(":", 1)[1]
                        break
            ph_norm = normalize_phone(phone)
            is_waitlist = any(t.lower() in ("launch-notify-jan1", "drop-notify", "waitlist") or "notify" in t.lower() for t in tags_list)
            is_buyer = int(n.get("numberOfOrders") or 0) > 0
            if is_waitlist:
                src = "SHOPIFY_WAITLIST"
                waitlist_cnt += 1
            elif is_buyer:
                src = "SHOPIFY_BUYER"
            else:
                src = "SHOPIFY_CUSTOMER"
            upsert_contact(conn, name, email, phone, src, tags=tags_str, note=note, opted_out=(1 if ph_norm in opted_phones else 0))
        return {"ok": True, "fetched": len(edges), "waitlist_found": waitlist_cnt}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:180], "fetched": 0}


def sync_local_wa_leads(conn: sqlite3.Connection, opted_phones: set[str]) -> int:
    added = 0
    wa_db = WORKSPACE / "scratch" / "wa_concierge" / "inbox_ledger.db"
    if wa_db.exists():
        try:
            c = sqlite3.connect(str(wa_db))
            for ph, nm, txt in c.execute("SELECT DISTINCT phone, sender_name, inbound_text FROM messages WHERE phone != ''").fetchall():
                nph = normalize_phone(ph)
                if not nph or nph.startswith("9198000000"):
                    continue  # Skip synthetic simulation test numbers
                upsert_contact(conn, nm or "WA Lead", "", nph, "WA_LEAD", tags="whatsapp-inbound", note=(txt or "")[:90], opted_out=(1 if nph in opted_phones else 0))
                added += 1
            c.close()
        except Exception:
            pass
    # Also pull every WhatsApp number captured via Instagram DM waitlist replies!
    ig_db = WORKSPACE / "scratch" / "ig_dm_closer" / "ig_dm_ledger.db"
    if ig_db.exists():
        try:
            ic = sqlite3.connect(str(ig_db))
            for handle, ph, sz, interest in ic.execute(
                "SELECT ig_handle, phone, size, interest FROM ig_waitlist_leads WHERE phone != ''"
            ).fetchall():
                nph = normalize_phone(ph)
                if not nph or nph.startswith("9198000000"):
                    continue
                note = f"IG @{handle} · {interest}" + (f" · Size {sz}" if sz else "")
                upsert_contact(conn, f"@{handle}", "", nph, "IG_WAITLIST", tags="ig-waitlist,launch-notify-jan1", note=note[:120], opted_out=(1 if nph in opted_phones else 0))
                added += 1
            ic.close()
        except Exception:
            pass
    return added


def render_luxury_email_html(wave: dict, first_name: str) -> str:
    clean_name = (first_name or "").strip()
    skip_names = {"", "grphx vip", "wa lead", "founder", "vip"}
    greet = clean_name.split()[0] if clean_name.lower() not in skip_names else ""
    salutation = f"<p style='margin:0 0 18px;font-size:13px;letter-spacing:.08em;color:#a3aba8;text-transform:uppercase'>HEY {greet.upper()},</p>" if greet else ""
    paras = "".join(
        f"<p style='margin:0 0 16px;font-size:14px;line-height:1.72;color:#d8dedc'>{p.strip()}</p>"
        for p in wave["body"].split("\n\n") if p.strip()
    )
    return f"""<!doctype html>
<html><body style="margin:0;padding:0;background:#070808;font-family:-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif;color:#f4f5f4;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#070808;padding:36px 14px;">
    <tr><td align="center">
      <table role="presentation" width="580" cellspacing="0" cellpadding="0" style="max-width:580px;width:100%;background:#0e1010;border:1px solid #222626;">
        <tr><td style="padding:28px 34px 18px;border-bottom:1px solid #1e2222;">
          <table width="100%"><tr>
            <td style="font-size:24px;font-weight:900;letter-spacing:0.16em;color:#ffffff;">GRPHX</td>
            <td align="right" style="font-family:Menlo,monospace;font-size:10px;letter-spacing:0.16em;color:#8c9692;">01.01.2027 · THE RESET</td>
          </tr></table>
        </td></tr>
        <tr><td style="padding:0;">
          <img src="https://www.grphx.in/cdn/shop/t/22/assets/grphx-og-banner-v2.jpg" alt="GRPHX — Not Made To Fit In" width="580" style="display:block;width:100%;height:auto;border:0;">
        </td></tr>
        <tr><td style="padding:32px 34px 28px;">
          <div style="font-family:Menlo,monospace;font-size:10px;letter-spacing:0.18em;color:#8c9692;margin-bottom:12px;">{wave['eyebrow']}</div>
          <h1 style="margin:0 0 22px;font-size:28px;line-height:1.15;letter-spacing:-0.02em;color:#ffffff;font-weight:800;">{wave['headline']}</h1>
          {salutation}
          {paras}
          <div style="margin:28px 0 8px;">
            <a href="{wave['cta_url']}" style="display:inline-block;background:#ffffff;color:#0b0c0c;text-decoration:none;font-weight:800;font-size:12px;letter-spacing:0.16em;padding:15px 28px;text-transform:uppercase;">{wave['cta_label']}</a>
          </div>
        </td></tr>
        <tr><td style="padding:20px 34px 26px;border-top:1px solid #1e2222;font-family:Menlo,monospace;font-size:10px;letter-spacing:0.12em;color:#737c79;line-height:1.7;">
          GRPHX STUDIO · ARCHITECTURAL HEAVYWEIGHT STREETWEAR · INDIA<br>
          WWW.GRPHX.IN · @GRPHX.IN · REPLY 'STOP' TO OPT OUT
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


def send_email_smtp(env: dict, to_email: str, wave: dict, first_name: str = "") -> str:
    host = env.get("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(env.get("SMTP_PORT", "587"))
    user = env.get("SMTP_USER", "").strip()
    pwd = env.get("SMTP_PASS", "").strip()
    if not (user and pwd):
        raise RuntimeError("SMTP_USER / SMTP_PASS missing in .env.delhivery")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = wave["subject"]
    msg["From"] = f"GRPHX Studio <{user}>"
    msg["To"] = to_email
    plain = f"{wave['eyebrow']}\n{wave['headline']}\n\n{wave['body']}\n\n{wave['cta_label']} {wave['cta_url']}\n\nGRPHX Studio · www.grphx.in"
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(render_luxury_email_html(wave, first_name), "html", "utf-8"))

    with smtplib.SMTP(host, port, timeout=20) as srv:
        srv.ehlo()
        srv.starttls()
        srv.ehlo()
        srv.login(user, pwd)
        srv.sendmail(user, [to_email], msg.as_string())
    return "EMAIL_SENT_SMTP_OK"


def send_wa_vip(env: dict, to_phone: str, text: str) -> str:
    tok = env.get("META_ACCESS_TOKEN", "").strip()
    phone_id = env.get("WHATSAPP_PHONE_NUMBER_ID", "1531170780060043").strip()
    if not tok:
        raise RuntimeError("META_ACCESS_TOKEN missing in .env.meta")
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"preview_url": True, "body": text[:1000]},
    }
    req = urllib.request.Request(
        f"{GRAPH_WA}/{phone_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.loads(r.read().decode("utf-8"))
        return f"WA_SENT_OK ({(res.get('messages') or [{}])[0].get('id', '')[:16]})"


def add_manual_vip(name: str, email: str, phone: str, note: str = "VIP Drop 01") -> dict:
    conn = init_db()
    opted = get_opted_out_phones()
    ph = normalize_phone(phone)
    upsert_contact(conn, name or "GRPHX VIP", email, phone, "MANUAL_VIP", tags="manual-vip,launch-notify-jan1", note=note, opted_out=(1 if ph in opted else 0))
    conn.commit()
    conn.close()
    return sync_snapshot(skip_shopify=True)


def send_founder_test_email(wave_id: str, to_email: str = "", first_name: str = "") -> dict:
    wave = WAVE_BY_ID.get(wave_id)
    if not wave:
        raise ValueError(f"Unknown wave_id: {wave_id}")
    env = load_env()
    target = (to_email or env.get("FOUNDER_CC_EMAIL") or env.get("SMTP_USER") or "grphx.shop@gmail.com").strip()
    res = send_email_smtp(env, target, wave, first_name=first_name)
    return {"ok": True, "wave_id": wave_id, "sent_to": target, "detail": res}


def dispatch_wave(wave_id: str, channel: str = "email", dry_run: bool = True) -> dict:
    wave = WAVE_BY_ID.get(wave_id)
    if not wave:
        raise ValueError(f"Unknown wave_id: {wave_id}")
    env = load_env()
    conn = init_db()
    conn.row_factory = sqlite3.Row
    contacts = [dict(r) for r in conn.execute("SELECT * FROM vip_contacts WHERE opted_out=0 ORDER BY id DESC").fetchall()]
    already = {
        r[0] for r in conn.execute("SELECT contact_key FROM blast_log WHERE wave_id=? AND channel=?", (wave_id, channel)).fetchall()
    }

    sent_count = 0
    skipped_dup = 0
    failed_count = 0
    preview = []

    for c in contacts:
        ckey = c["contact_key"]
        if ckey in already:
            skipped_dup += 1
            continue
        target = c["email"] if channel == "email" else c["phone"]
        if not target:
            continue
        if dry_run:
            preview.append({"name": c["name"], "recipient": target, "source": c["source"]})
            continue
        try:
            if channel == "email":
                detail = send_email_smtp(env, target, wave, first_name=c["name"])
            else:
                detail = send_wa_vip(env, target, wave["wa_text"])
            conn.execute(
                "INSERT OR IGNORE INTO blast_log (timestamp, wave_id, channel, contact_key, recipient, status, detail) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now_ist(), wave_id, channel, ckey, target, "SENT", detail),
            )
            sent_count += 1
        except Exception as exc:
            conn.execute(
                "INSERT OR IGNORE INTO blast_log (timestamp, wave_id, channel, contact_key, recipient, status, detail) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now_ist(), wave_id, channel, ckey, target, "FAILED", str(exc)[:180]),
            )
            failed_count += 1

    conn.commit()
    conn.close()
    snap = sync_snapshot(skip_shopify=True)
    return {
        "ok": True,
        "wave_id": wave_id,
        "channel": channel,
        "dry_run": dry_run,
        "eligible_count": len(preview) if dry_run else sent_count,
        "sent_count": sent_count,
        "failed_count": failed_count,
        "skipped_duplicate": skipped_dup,
        "preview": preview[:25],
        "state_vip": snap,
    }


def sync_snapshot(skip_shopify: bool = False) -> dict:
    env = load_env()
    conn = init_db()
    opted = get_opted_out_phones()

    shopify_sync = {"ok": True, "fetched": 0, "skipped": True}
    if not skip_shopify:
        shopify_sync = sync_shopify_customers(env, conn, opted)
    sync_local_wa_leads(conn, opted)
    conn.commit()

    conn.row_factory = sqlite3.Row
    contacts = [dict(r) for r in conn.execute("SELECT * FROM vip_contacts ORDER BY id DESC LIMIT 200").fetchall()]
    logs = [dict(r) for r in conn.execute("SELECT * FROM blast_log ORDER BY id DESC LIMIT 100").fetchall()]
    conn.close()

    # Count IG DM leads too for cross-channel visibility
    ig_leads = 0
    ig_db = WORKSPACE / "scratch" / "ig_dm_closer" / "ig_dm_ledger.db"
    if ig_db.exists():
        try:
            ic = sqlite3.connect(str(ig_db))
            ig_leads = int(ic.execute("SELECT COUNT(DISTINCT ig_handle) FROM ig_interactions").fetchone()[0] or 0)
            ic.close()
        except Exception:
            pass

    wave_stats = {}
    for w in WAVES:
        wid = w["id"]
        wave_stats[wid] = {
            "email_sent": sum(1 for l in logs if l["wave_id"] == wid and l["channel"] == "email" and l["status"] == "SENT"),
            "wa_sent": sum(1 for l in logs if l["wave_id"] == wid and l["channel"] == "whatsapp" and l["status"] == "SENT"),
        }

    active = [c for c in contacts if not c.get("opted_out")]
    snap = {
        "generated_at": now_ist(),
        "launch_target": "2027-01-01 19:00 IST VIP / 20:00 IST Public (THE RESET)",
        "smtp_ready": bool(env.get("SMTP_USER") and env.get("SMTP_PASS")),
        "smtp_sender": env.get("SMTP_USER", "grphx.shop@gmail.com"),
        "wa_ready": bool(env.get("META_ACCESS_TOKEN")),
        "shopify_sync": shopify_sync,
        "summary": {
            "total_vips": len(active),
            "email_reachable": sum(1 for c in active if c.get("email")),
            "wa_reachable": sum(1 for c in active if c.get("phone")),
            "waitlist_signups": sum(1 for c in active if c.get("source") == "SHOPIFY_WAITLIST"),
            "past_buyers": sum(1 for c in active if c.get("source") == "SHOPIFY_BUYER"),
            "opted_out": sum(1 for c in contacts if c.get("opted_out")),
            "ig_dm_leads": ig_leads,
            "total_blasts_sent": sum(1 for l in logs if l.get("status") == "SENT"),
        },
        "waves": [{**w, "stats": wave_stats[w["id"]]} for w in WAVES],
        "contacts": contacts,
        "recent_logs": logs[:30],
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    LATEST_JSON.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")
    return snap


def main():
    ap = argparse.ArgumentParser(description="GRPHX 01.01.2027 VIP Waitlist & Drop Broadcast Agent")
    ap.add_argument("--sync", action="store_true", help="Sync live Shopify waitlist/customers + WA leads")
    ap.add_argument("--test-email", help="Send live monochrome test email for a wave ID to founder inbox")
    ap.add_argument("--to", default="", help="Optional recipient email for --test-email")
    ap.add_argument("--name", default="", help="Optional first name for --test-email greeting")
    ap.add_argument("--dry-run-wave", help="Preview eligible recipients for a wave ID")
    ap.add_argument("--channel", choices=["email", "whatsapp"], default="email")
    args = ap.parse_args()

    if args.test_email:
        print(json.dumps(send_founder_test_email(args.test_email, to_email=args.to, first_name=args.name), indent=2))
        return
    if args.dry_run_wave:
        print(json.dumps(dispatch_wave(args.dry_run_wave, channel=args.channel, dry_run=True), indent=2))
        return
    snap = sync_snapshot()
    print(json.dumps({
        "generated_at": snap["generated_at"],
        "smtp_ready": snap["smtp_ready"],
        "shopify_sync": snap["shopify_sync"],
        "summary": snap["summary"],
    }, indent=2))


if __name__ == "__main__":
    main()
