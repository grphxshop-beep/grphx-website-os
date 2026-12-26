#!/usr/bin/env python3
"""
GRPHX™ — Autonomous 01.01.2027 Drop-Day Launch, Instant WhatsApp Welcome & War Room Agent
- Registers & tracks 3 Meta WhatsApp Cloud API templates on Production WABA 1359544169389342
- Fires instant deduplicated WhatsApp Welcome Confirmation when IG DM leads share their phone
- Executes safe dry-run / live 1 Jan 7:00 PM IST VIP Early Access (5% OFF) & 8:00 PM IST Public Drop blasts
- Runs 6-point Launch Readiness Pre-Flight Audit & Real-Time Drop-Night War Room telemetry
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[4]
OUT_DIR = WORKSPACE / "scratch" / "drop_launch"
DB_PATH = OUT_DIR / "drop_launch_ledger.db"
READINESS_JSON = OUT_DIR / "readiness_latest.json"
WAR_ROOM_JSON = OUT_DIR / "drop_war_room_latest.json"
WAR_ROOM_MD = OUT_DIR / "DROP_WAR_ROOM.md"

GRAPH = "https://graph.facebook.com/v21.0"
WABA_ID = "1359544169389342"
DEFAULT_WA_PHONE_ID = "1531170780060043"
SHOPIFY_API_VERSION = "2025-01"
IST = timezone(timedelta(hours=5, minutes=30))

DROP_TEMPLATES = [
    {
        "name": "grphx_waitlist_welcome_v1",
        "category": "UTILITY",
        "language": "en_US",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX — THE RESET (01.01.2027) Waitlist Confirmed.\n\n"
                    "Hi {{1}}, you are enrolled on our VIP Early Access list for {{2}}.\n\n"
                    "Your private link and 5% OFF code will arrive here on WhatsApp at 7:00 PM IST on 1 January 2027 "
                    "(one hour before the 8:00 PM public drop). THE RESET dispatch starts from 3rd January 2027.\n\n"
                    "Preview here: {{3}}\n\n"
                    "Reply with your height and weight anytime if you want a size check, or reply STOP to opt out."
                ),
                "example": {
                    "body_text": [[
                        "Harshith",
                        "Architectural Utility (Cropped Bomber Shrug, Zip Sports Bra & Balloon Cargo)",
                        "https://www.grphx.in/collections/the-reset?avail=preorder",
                    ]]
                },
            }
        ],
    },
    {
        "name": "grphx_reset_vip_early_v1",
        "category": "MARKETING",
        "language": "en_US",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX — VIP EARLY ACCESS IS LIVE (7:00 PM IST).\n\n"
                    "Hi {{1}}, the private drop is open exclusively for our waitlist one hour before the 8:00 PM public launch.\n\n"
                    "Use code {{2}} at checkout for 5% OFF.\n\n"
                    "Your pieces ({{3}}): {{4}}\n\n"
                    "Free shipping across India. Full COD up to Rs.1,599 (10% advance above Rs.1,599). "
                    "THE RESET dispatch starts from 3rd January 2027. Reply STOP to opt out."
                ),
                "example": {
                    "body_text": [[
                        "Harshith",
                        "RESETVIP5",
                        "Architectural Utility (Bomber Shrug, Zip Sports Bra & Balloon Cargo)",
                        "https://www.grphx.in/collections/the-reset",
                    ]]
                },
            }
        ],
    },
    {
        "name": "grphx_reset_public_live_v1",
        "category": "MARKETING",
        "language": "en_US",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX — 01.01.2027 THE RESET IS LIVE.\n\n"
                    "Hi {{1}}, all 16 silhouettes are now unlocked at {{2}}\n\n"
                    "Prepaid orders get 3% OFF + priority dispatch. Free shipping across India. "
                    "Full COD up to Rs.1,599 (10% advance above Rs.1,599). "
                    "THE RESET dispatch starts from 3rd January 2027. Reply STOP to opt out."
                ),
                "example": {
                    "body_text": [[
                        "Harshith",
                        "https://www.grphx.in/collections/the-reset",
                    ]]
                },
            }
        ],
    },
]


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def load_env() -> dict:
    env = dict(os.environ)
    for fn in (".env.meta", ".env.shopify", ".env.delhivery"):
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
    d = re.sub(r"\D", "", str(raw or ""))
    if len(d) == 10 and d[0] in "6789":
        return "91" + d
    if len(d) == 11 and d.startswith("0") and d[1] in "6789":
        return "91" + d[1:]
    if len(d) == 12 and d.startswith("91") and d[2] in "6789":
        return d
    return d if len(d) >= 10 else ""


def init_db() -> sqlite3.Connection:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS welcome_log (
            phone TEXT PRIMARY KEY,
            ig_handle TEXT DEFAULT '',
            interest TEXT DEFAULT '',
            size TEXT DEFAULT '',
            preview_url TEXT DEFAULT '',
            status TEXT DEFAULT 'PENDING',
            template_name TEXT DEFAULT 'grphx_waitlist_welcome_v1',
            detail TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            sent_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS blast_dispatch_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            wave_id TEXT NOT NULL,
            phone TEXT NOT NULL,
            name TEXT DEFAULT '',
            template_name TEXT NOT NULL,
            status TEXT NOT NULL,
            detail TEXT DEFAULT '',
            timestamp TEXT NOT NULL,
            UNIQUE(wave_id, phone)
        )
        """
    )
    conn.commit()
    return conn


def get_opted_out_phones() -> set[str]:
    opted = set()
    checks = [
        (WORKSPACE / "scratch" / "wa_concierge" / "inbox_ledger.db", "SELECT phone FROM messages WHERE detected_intent='OPT_OUT'"),
        (WORKSPACE / "scratch" / "order_concierge" / "order_lifecycle_ledger.db", "SELECT phone FROM orders WHERE opted_out=1"),
        (WORKSPACE / "scratch" / "cart_recovery" / "recovery_ledger.db", "SELECT phone FROM checkouts WHERE opted_out=1"),
        (WORKSPACE / "scratch" / "vip_drop_blast" / "vip_drop_ledger.db", "SELECT phone FROM vip_contacts WHERE opted_out=1"),
    ]
    for dbp, q in checks:
        if not dbp.exists():
            continue
        try:
            c = sqlite3.connect(str(dbp))
            for (ph,) in c.execute(q).fetchall():
                n = normalize_phone(ph)
                if n:
                    opted.add(n)
            c.close()
        except Exception:
            pass
    return opted


def _http_json(url: str, payload: dict | None = None, headers: dict | None = None, timeout: int = 18) -> tuple[dict, str]:
    hdrs = dict(headers or {})
    data = None
    method = "GET"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
        method = "POST"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")), ""
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")[:320]
        return {}, f"HTTP {e.code}: {body}"
    except Exception as e:
        return {}, str(e)[:220]


def check_templates() -> dict:
    env = load_env()
    tok = env.get("META_ACCESS_TOKEN", "").strip()
    if not tok:
        return {"ok": False, "error": "Missing META_ACCESS_TOKEN", "templates": {}}
    url = f"{GRAPH}/{WABA_ID}/message_templates?fields=name,status,category,language,rejected_reason&limit=60&access_token={urllib.parse.quote(tok)}"
    res, err = _http_json(url)
    if err:
        return {"ok": False, "error": err, "templates": {}}
    found = {}
    for item in res.get("data") or []:
        found[item.get("name", "")] = {
            "status": item.get("status", ""),
            "category": item.get("category", ""),
            "language": item.get("language", ""),
            "rejected_reason": item.get("rejected_reason", ""),
        }
    drop_status = {
        t["name"]: found.get(t["name"], {"status": "NOT_SUBMITTED", "category": t["category"], "language": t["language"]})
        for t in DROP_TEMPLATES
    }
    return {"ok": True, "waba_id": WABA_ID, "drop_templates": drop_status, "all_approved_count": sum(1 for v in found.values() if v.get("status") == "APPROVED")}


def submit_templates() -> dict:
    env = load_env()
    tok = env.get("META_ACCESS_TOKEN", "").strip()
    if not tok:
        return {"ok": False, "error": "Missing META_ACCESS_TOKEN"}
    existing = check_templates().get("drop_templates") or {}
    results = []
    for tpl in DROP_TEMPLATES:
        st = (existing.get(tpl["name"]) or {}).get("status", "NOT_SUBMITTED")
        if st in ("APPROVED", "PENDING", "IN_APPEAL"):
            results.append({"name": tpl["name"], "action": "ALREADY_EXISTS", "status": st})
            continue
        res, err = _http_json(
            f"{GRAPH}/{WABA_ID}/message_templates",
            payload=tpl,
            headers={"Authorization": f"Bearer {tok}"},
        )
        if err:
            results.append({"name": tpl["name"], "action": "ERROR", "detail": err})
        else:
            results.append({"name": tpl["name"], "action": "SUBMITTED", "id": res.get("id", ""), "status": res.get("status", "PENDING")})
    return {"ok": True, "waba_id": WABA_ID, "results": results}


def send_wa_template(to_phone: str, template_name: str, body_params: list[str], language: str = "en_US") -> tuple[bool, str]:
    env = load_env()
    tok = env.get("META_ACCESS_TOKEN", "").strip()
    phone_id = env.get("WHATSAPP_PHONE_NUMBER_ID", DEFAULT_WA_PHONE_ID).strip()
    if not tok:
        return False, "Missing META_ACCESS_TOKEN"
    nph = normalize_phone(to_phone)
    if not nph:
        return False, f"Invalid phone: {to_phone}"
    # Sanitize params for Meta template rules (no newlines/tabs, max reasonable length)
    clean_params = [re.sub(r"[\r\n\t]+", " ", str(p or "-")).strip()[:160] or "-" for p in body_params]
    payload = {
        "messaging_product": "whatsapp",
        "to": nph,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": val} for val in clean_params],
                }
            ],
        },
    }
    res, err = _http_json(
        f"{GRAPH}/{phone_id}/messages",
        payload=payload,
        headers={"Authorization": f"Bearer {tok}"},
    )
    if err:
        return False, err
    mid = ((res.get("messages") or [{}])[0]).get("id", "")
    return True, f"SENT_OK ({mid[:18]})"


def _resolve_interest_and_url(interest: str, size: str = "") -> tuple[str, str]:
    low = (interest or "").lower()
    if any(k in low for k in ("architectural", "bomber", "sports bra", "balloon cargo")):
        label = "Architectural Utility (Cropped Bomber Shrug, Zip Sports Bra & Balloon Cargo)"
        url = "https://www.grphx.in/collections/the-reset?avail=preorder"
    elif "double-waist" in low or "double waist" in low or "stripe" in low:
        label = "Double-Waist Stripe Cutout Jeans (Ice Blue)"
        url = "https://www.grphx.in/products/double-waist-stripe-cutout-jeans-ice-blue"
    elif "barrel" in low:
        label = "Sculptural Barrel Jeans (Washed Black)"
        url = "https://www.grphx.in/products/sculptural-barrel-jeans-washed-black"
    elif "asymmetric" in low or "zip tank" in low:
        label = "Asymmetric Zip Tank (Black)"
        url = "https://www.grphx.in/products/asymmetric-zip-tank-black"
    elif "utility shirt" in low or "4-pocket" in low:
        label = "4-Pocket Utility Shirt"
        url = "https://www.grphx.in/products/4-pocket-utility-shirt"
    else:
        label = (interest or "THE RESET (01.01.2027)").strip()[:95]
        url = "https://www.grphx.in/collections/the-reset?avail=preorder"
    if size and f"size {size.lower()}" not in label.lower():
        label = f"{label} — Size {size.upper()}"
    return label, url


def _clean_display_name(handle_or_name: str) -> str:
    raw = (handle_or_name or "").lstrip("@").strip()
    if not raw or raw.lower() in ("unknown", "ig_lead", "wa lead", "grphx vip", "vip"):
        return "there"
    # If handle looks like 'bobey_17__' or 'im_rupamroy_001', keep clean '@handle' or first name
    if "_" in raw or "." in raw or any(ch.isdigit() for ch in raw):
        return f"@{raw[:24]}"
    return raw.split()[0][:24]


def send_instant_waitlist_welcome(
    phone: str,
    ig_handle: str = "",
    interest: str = "THE RESET (01.01.2027)",
    size: str = "",
    force: bool = False,
) -> dict:
    """
    Called immediately when an IG DM lead shares their phone number.
    Sends grphx_waitlist_welcome_v1 if APPROVED; otherwise queues cleanly in welcome_log for flush once approved.
    """
    nph = normalize_phone(phone)
    if not nph or nph.startswith("9198000000"):
        return {"ok": False, "status": "SKIPPED_INVALID_OR_TEST"}
    if nph in get_opted_out_phones():
        return {"ok": False, "status": "SKIPPED_OPT_OUT"}

    conn = init_db()
    conn.row_factory = sqlite3.Row
    prev = conn.execute("SELECT * FROM welcome_log WHERE phone=?", (nph,)).fetchone()
    if prev and prev["status"] == "SENT" and not force:
        conn.close()
        return {"ok": True, "status": "ALREADY_WELCOMED", "phone": nph}

    label, preview_url = _resolve_interest_and_url(interest, size=size)
    disp_name = _clean_display_name(ig_handle)
    tpl_name = "grphx_waitlist_welcome_v1"

    tpl_check = check_templates()
    tpl_state = ((tpl_check.get("drop_templates") or {}).get(tpl_name) or {}).get("status", "UNKNOWN")

    if tpl_state != "APPROVED":
        conn.execute(
            """
            INSERT INTO welcome_log (phone, ig_handle, interest, size, preview_url, status, template_name, detail, created_at, sent_at)
            VALUES (?, ?, ?, ?, ?, 'QUEUED_PENDING_TEMPLATE', ?, ?, ?, '')
            ON CONFLICT(phone) DO UPDATE SET
                ig_handle=excluded.ig_handle, interest=excluded.interest, size=excluded.size,
                preview_url=excluded.preview_url, status='QUEUED_PENDING_TEMPLATE', detail=excluded.detail
            """,
            (nph, ig_handle.lstrip("@"), label, size, preview_url, tpl_name, f"Template status={tpl_state}", now_ist()),
        )
        conn.commit()
        conn.close()
        return {"ok": True, "status": "QUEUED_PENDING_TEMPLATE", "template_status": tpl_state, "phone": nph}

    ok, detail = send_wa_template(nph, tpl_name, [disp_name, label, preview_url])
    st = "SENT" if ok else "ERROR"
    conn.execute(
        """
        INSERT INTO welcome_log (phone, ig_handle, interest, size, preview_url, status, template_name, detail, created_at, sent_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET
            ig_handle=excluded.ig_handle, interest=excluded.interest, size=excluded.size,
            preview_url=excluded.preview_url, status=excluded.status, detail=excluded.detail, sent_at=excluded.sent_at
        """,
        (nph, ig_handle.lstrip("@"), label, size, preview_url, st, tpl_name, detail, now_ist(), now_ist() if ok else ""),
    )
    conn.commit()
    conn.close()
    return {"ok": ok, "status": st, "phone": nph, "detail": detail}


def flush_pending_welcomes(execute: bool = False) -> dict:
    """Sync any un-welcomed ig_waitlist_leads into welcome_log and optionally send them once template is APPROVED."""
    ig_db = WORKSPACE / "scratch" / "ig_dm_closer" / "ig_dm_ledger.db"
    conn = init_db()
    conn.row_factory = sqlite3.Row
    opted = get_opted_out_phones()

    if ig_db.exists():
        ic = sqlite3.connect(str(ig_db))
        for handle, ph, sz, interest in ic.execute("SELECT ig_handle, phone, size, interest FROM ig_waitlist_leads WHERE phone != ''").fetchall():
            nph = normalize_phone(ph)
            if not nph or nph in opted or nph.startswith("9198000000"):
                continue
            exists = conn.execute("SELECT phone FROM welcome_log WHERE phone=?", (nph,)).fetchone()
            if not exists:
                label, url = _resolve_interest_and_url(interest, size=sz)
                conn.execute(
                    "INSERT INTO welcome_log (phone, ig_handle, interest, size, preview_url, status, template_name, detail, created_at) VALUES (?, ?, ?, ?, ?, 'QUEUED_PENDING_TEMPLATE', 'grphx_waitlist_welcome_v1', 'Synced from ig_waitlist_leads', ?)",
                    (nph, handle, label, sz, url, now_ist()),
                )
        ic.close()
        conn.commit()

    pending = [dict(r) for r in conn.execute("SELECT * FROM welcome_log WHERE status != 'SENT'").fetchall()]
    conn.close()

    if not execute:
        return {"dry_run": True, "pending_count": len(pending), "pending": pending}

    results = []
    for row in pending:
        res = send_instant_waitlist_welcome(row["phone"], row["ig_handle"], row["interest"], row["size"])
        results.append(res)
    return {"dry_run": False, "processed": len(results), "results": results}


def load_vip_recipients(vip_only: bool = True) -> list[dict]:
    """Load deduplicated WhatsApp-reachable VIP contacts from vip_drop_ledger.db (respecting STOP opt-outs)."""
    vip_db = WORKSPACE / "scratch" / "vip_drop_blast" / "vip_drop_ledger.db"
    opted = get_opted_out_phones()
    if not vip_db.exists():
        return []
    c = sqlite3.connect(str(vip_db))
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute("SELECT * FROM vip_contacts WHERE phone != '' AND opted_out=0 ORDER BY id DESC").fetchall()]
    c.close()

    out = []
    seen = set()
    for r in rows:
        nph = normalize_phone(r.get("phone", ""))
        if not nph or nph in seen or nph in opted or nph.startswith("9198000000"):
            continue
        if vip_only and r.get("source") not in ("IG_WAITLIST", "SHOPIFY_WAITLIST", "MANUAL_VIP", "WA_LEAD", "SHOPIFY_BUYER"):
            continue
        seen.add(nph)
        out.append({
            "phone": nph,
            "name": _clean_display_name(r.get("name", "")),
            "source": r.get("source", ""),
            "note": r.get("note", ""),
        })
    return out


def run_drop_blast(wave_id: str, vip_code: str = "RESETVIP5", execute: bool = False, test_phone: str = "") -> dict:
    """
    Dry-run or execute 1 Jan 7:00 PM IST VIP Early Access (grphx_reset_vip_early_v1)
    or 8:00 PM IST Public Drop (grphx_reset_public_live_v1).
    """
    is_vip = wave_id == "VIP_7PM"
    tpl_name = "grphx_reset_vip_early_v1" if is_vip else "grphx_reset_public_live_v1"

    if test_phone:
        nph = normalize_phone(test_phone)
        params = (
            ["Abhik", vip_code, "Architectural Utility (Bomber Shrug, Zip Sports Bra & Balloon Cargo)", "https://www.grphx.in/collections/the-reset"]
            if is_vip
            else ["Abhik", "https://www.grphx.in/collections/the-reset"]
        )
        ok, detail = send_wa_template(nph, tpl_name, params)
        return {"test_mode": True, "template": tpl_name, "phone": nph, "ok": ok, "detail": detail}

    recipients = load_vip_recipients(vip_only=is_vip)
    conn = init_db()
    already = {r[0] for r in conn.execute("SELECT phone FROM blast_dispatch_log WHERE wave_id=? AND status='SENT'", (wave_id,)).fetchall()}
    eligible = [r for r in recipients if r["phone"] not in already]

    if not execute:
        conn.close()
        return {
            "dry_run": True,
            "wave_id": wave_id,
            "template": tpl_name,
            "vip_code": vip_code if is_vip else "",
            "eligible_count": len(eligible),
            "already_sent_count": len(already),
            "sample_recipients": eligible[:10],
        }

    tpl_state = ((check_templates().get("drop_templates") or {}).get(tpl_name) or {}).get("status", "UNKNOWN")
    if tpl_state != "APPROVED":
        conn.close()
        return {"ok": False, "error": f"Template {tpl_name} is {tpl_state} (must be APPROVED before live blast)"}

    sent_ok, errors = 0, []
    for r in eligible:
        label, url = _resolve_interest_and_url(r.get("note", ""))
        params = [r["name"], vip_code, label, url] if is_vip else [r["name"], "https://www.grphx.in/collections/the-reset"]
        ok, detail = send_wa_template(r["phone"], tpl_name, params)
        conn.execute(
            "INSERT OR REPLACE INTO blast_dispatch_log (wave_id, phone, name, template_name, status, detail, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (wave_id, r["phone"], r["name"], tpl_name, "SENT" if ok else "ERROR", detail, now_ist()),
        )
        conn.commit()
        if ok:
            sent_ok += 1
        else:
            errors.append({"phone": r["phone"], "detail": detail})
        time.sleep(0.15)
    conn.close()
    return {"dry_run": False, "wave_id": wave_id, "template": tpl_name, "sent_ok": sent_ok, "error_count": len(errors), "errors": errors[:10]}


def _shopify_token(env: dict) -> tuple[str, str]:
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com").strip()
    cid = env.get("SHOPIFY_CLIENT_ID", "").strip()
    csec = env.get("SHOPIFY_CLIENT_SECRET", "").strip()
    if not (cid and csec):
        return "", "Missing Shopify credentials"
    req = urllib.request.Request(
        f"https://{shop}/admin/oauth/access_token",
        data=urllib.parse.urlencode({"client_id": cid, "client_secret": csec, "grant_type": "client_credentials"}).encode(),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode())["access_token"], ""
    except Exception as e:
        return "", str(e)[:180]


def _shopify_gql(env: dict, tok: str, query: str) -> tuple[dict, str]:
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com").strip()
    return _http_json(
        f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json",
        payload={"query": query},
        headers={"X-Shopify-Access-Token": tok},
        timeout=20,
    )


def run_readiness_audit() -> dict:
    env = load_env()
    tpls = check_templates()
    pending_w = flush_pending_welcomes(execute=False)
    vip_list = load_vip_recipients(vip_only=False)

    # Check local webhook health
    wh_res, wh_err = _http_json("http://127.0.0.1:8791/health", timeout=5)
    webhook_ok = (wh_res.get("status") == "OK")

    # Check live Shopify pre-order products count & inventory
    preorder_prods = []
    shopify_err = ""
    tok, tok_err = _shopify_token(env)
    if tok:
        q = """{
          products(first: 50) {
            nodes {
              handle title status tags totalInventory
            }
          }
        }"""
        res, err = _shopify_gql(env, tok, q)
        if err:
            shopify_err = err
        else:
            for p in ((res.get("data") or {}).get("products") or {}).get("nodes") or []:
                tags = [t.lower() for t in (p.get("tags") or [])]
                if "pre-order" in tags:
                    preorder_prods.append({
                        "handle": p["handle"],
                        "title": p["title"],
                        "status": p["status"],
                        "total_inventory": int(p.get("totalInventory") or 0),
                    })
    else:
        shopify_err = tok_err

    tunnel_url = ""
    tfile = WORKSPACE / "scratch" / "wa_concierge" / "public_tunnel_url.txt"
    if tfile.exists():
        tunnel_url = tfile.read_text(encoding="utf-8", errors="ignore").strip()

    report = {
        "generated_at": now_ist(),
        "launch_schedule": {
            "vip_early_access_ist": "2027-01-01 19:00 IST (WhatsApp private link + 5% OFF code)",
            "public_drop_ist": "2027-01-01 20:00 IST (3% OFF Prepaid + priority dispatch)",
            "reset_dispatch_starts": "2027-01-03",
        },
        "checks": {
            "whatsapp_templates": tpls.get("drop_templates", {}),
            "vip_wa_reachable_count": len(vip_list),
            "pending_ig_welcomes": pending_w["pending_count"],
            "webhook_server_ok": webhook_ok,
            "webhook_live_reply": bool(wh_res.get("live_reply")),
            "tunnel_url": tunnel_url,
            "tunnel_is_ephemeral_trycloudflare": "trycloudflare.com" in tunnel_url,
            "preorder_products_locked_count": len(preorder_prods),
            "preorder_zero_inventory_count": sum(1 for p in preorder_prods if p["total_inventory"] <= 0),
            "shopify_error": shopify_err,
        },
        "preorder_products": preorder_prods,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    READINESS_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def run_war_room() -> dict:
    """Real-time Drop-Night War Room: live orders, prepaid vs COD, top SKUs, low-stock alerts, abandoned carts."""
    env = load_env()
    tok, tok_err = _shopify_token(env)
    if not tok:
        return {"ok": False, "error": tok_err}

    now_dt = datetime.now(IST)
    since_24h = (now_dt - timedelta(hours=24)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    since_2h = (now_dt - timedelta(hours=2)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    q = f"""{{
      orders(first: 50, sortKey: CREATED_AT, reverse: true, query: "created_at:>='{since_24h}'") {{
        nodes {{
          name createdAt displayFinancialStatus
          totalPriceSet {{ shopMoney {{ amount }} }}
          paymentGatewayNames
          lineItems(first: 10) {{ nodes {{ title variantTitle quantity }} }}
        }}
      }}
      abandonedCheckouts(first: 25, sortKey: CREATED_AT, reverse: true) {{
        nodes {{
          createdAt
          totalPriceSet {{ shopMoney {{ amount }} }}
          customer {{ displayName phone }}
          lineItems(first: 5) {{ nodes {{ title quantity }} }}
        }}
      }}
      products(first: 50) {{
        nodes {{
          title handle tags
          variants(first: 15) {{ nodes {{ title inventoryQuantity }} }}
        }}
      }}
    }}"""
    res, err = _shopify_gql(env, tok, q)
    if err:
        return {"ok": False, "error": err}

    data = res.get("data") or {}
    orders = (data.get("orders") or {}).get("nodes") or []
    checkouts = (data.get("abandonedCheckouts") or {}).get("nodes") or []
    products = (data.get("products") or {}).get("nodes") or []

    total_rev = 0.0
    prepaid_cnt = 0
    cod_cnt = 0
    sku_units = {}
    for o in orders:
        amt = float(((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)
        total_rev += amt
        gws = " ".join(o.get("paymentGatewayNames") or []).lower()
        fin = (o.get("displayFinancialStatus") or "").upper()
        if "cash" in gws or "cod" in gws or fin == "PENDING":
            cod_cnt += 1
        else:
            prepaid_cnt += 1
        for li in (o.get("lineItems") or {}).get("nodes") or []:
            key = f"{li.get('title', '')} ({li.get('variantTitle') or 'OS'})"
            sku_units[key] = sku_units.get(key, 0) + int(li.get("quantity") or 0)

    recent_carts = [c for c in checkouts if (c.get("createdAt") or "") >= since_2h]
    low_stock_ready = []
    for p in products:
        tags = [t.lower() for t in (p.get("tags") or [])]
        if "pre-order" in tags:
            continue
        for v in (p.get("variants") or {}).get("nodes") or []:
            qty = int(v.get("inventoryQuantity") or 0)
            if qty <= 1:
                low_stock_ready.append({"product": p["title"], "variant": v["title"], "qty": qty})

    top_skus = sorted(sku_units.items(), key=lambda x: x[1], reverse=True)[:8]
    snap = {
        "generated_at": now_ist(),
        "window": "Last 24 Hours (Live Shopify)",
        "orders_24h": len(orders),
        "revenue_24h_inr": round(total_rev, 2),
        "prepaid_orders": prepaid_cnt,
        "cod_orders": cod_cnt,
        "prepaid_share_pct": round(100.0 * prepaid_cnt / len(orders), 1) if orders else 0.0,
        "abandoned_checkouts_2h": len(recent_carts),
        "top_selling_skus": [{"sku": k, "units": v} for k, v in top_skus],
        "critical_low_stock_ready": low_stock_ready,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WAR_ROOM_JSON.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        f"# GRPHX Drop-Night War Room — {snap['generated_at']}",
        f"- **24h Orders:** `{snap['orders_24h']}` | **Revenue:** `₹{snap['revenue_24h_inr']:,.0f}`",
        f"- **Prepaid vs COD:** `{prepaid_cnt}` Prepaid (`{snap['prepaid_share_pct']}%`) vs `{cod_cnt}` COD",
        f"- **Abandoned Checkouts (Last 2h):** `{snap['abandoned_checkouts_2h']}`",
        f"- **Critical Ready-Stock Alerts (<=1 unit):** `{len(low_stock_ready)}`",
    ]
    WAR_ROOM_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    return snap


def main():
    ap = argparse.ArgumentParser(description="GRPHX 01.01.2027 Drop-Day Launch & Instant WhatsApp Welcome Agent")
    ap.add_argument("--readiness", action="store_true", help="Run 6-point 01.01.2027 Launch Readiness Audit")
    ap.add_argument("--submit-templates", action="store_true", help="Submit the 3 Drop/Waitlist templates to Meta WABA")
    ap.add_argument("--check-templates", action="store_true", help="Check approval status of the 3 Drop/Waitlist templates")
    ap.add_argument("--flush-welcomes", action="store_true", help="Sync & inspect/send pending IG waitlist WhatsApp welcomes")
    ap.add_argument("--test-welcome", default="", help="Send live grphx_waitlist_welcome_v1 test to a single phone")
    ap.add_argument("--test-vip", default="", help="Send live grphx_reset_vip_early_v1 test to a single phone")
    ap.add_argument("--blast-vip", action="store_true", help="Dry-run (or --execute) 1 Jan 7:00 PM IST VIP Early Access blast")
    ap.add_argument("--blast-public", action="store_true", help="Dry-run (or --execute) 1 Jan 8:00 PM IST Public Drop blast")
    ap.add_argument("--code", default="RESETVIP5", help="VIP 5%% OFF discount code for 7pm IST early access")
    ap.add_argument("--execute", action="store_true", help="Actually send live WhatsApp templates (omit for safe dry-run)")
    ap.add_argument("--war-room", action="store_true", help="Run live Drop-Night War Room telemetry")
    args = ap.parse_args()

    if args.submit_templates:
        print(json.dumps(submit_templates(), indent=2, ensure_ascii=False))
        return
    if args.check_templates:
        print(json.dumps(check_templates(), indent=2, ensure_ascii=False))
        return
    if args.test_welcome:
        print(json.dumps(send_instant_waitlist_welcome(args.test_welcome, "founder_test", "Architectural Utility", "M", force=True), indent=2, ensure_ascii=False))
        return
    if args.test_vip:
        print(json.dumps(run_drop_blast("VIP_7PM", vip_code=args.code, test_phone=args.test_vip), indent=2, ensure_ascii=False))
        return
    if args.flush_welcomes:
        print(json.dumps(flush_pending_welcomes(execute=args.execute), indent=2, ensure_ascii=False))
        return
    if args.blast_vip:
        print(json.dumps(run_drop_blast("VIP_7PM", vip_code=args.code, execute=args.execute), indent=2, ensure_ascii=False))
        return
    if args.blast_public:
        print(json.dumps(run_drop_blast("PUBLIC_8PM", execute=args.execute), indent=2, ensure_ascii=False))
        return
    if args.war_room:
        print(json.dumps(run_war_room(), indent=2, ensure_ascii=False))
        return
    print(json.dumps(run_readiness_audit(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
