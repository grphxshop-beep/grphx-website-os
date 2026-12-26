#!/usr/bin/env python3
"""
GRPHX STUDIO OS — Unified Multi-Agent Command Center Server
Combines all 4 live GRPHX Agents in one brutalist monochrome dashboard (http://127.0.0.1:8790):
  1. Inventory Agent      (Shopify live stock, <2 alerts, S/M/L/XL reorder PO calculator)
  2. Cart Recovery Agent  (Shopify abandoned checkouts + SQLite WhatsApp touch ledger)
  3. Order & COD Agent    (Prepaid vs COD split, COD confirmation shield, tracking, Mask UGC)
  4. Meta & Social Agent  (Live Meta Ads spend/ROAS/balance + @grphx.in IG Reels & calendar + WA status)

Includes a built-in read-only background auto-sync thread every 2 hours (configurable via --auto-sync-hours).
"""

import argparse
import datetime
import http.server
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decision_engine import build_decision_state

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
SCRATCH = os.path.join(ROOT, "scratch")
UI_HTML_PATH = os.path.join(ROOT, "tools", "grphx_command_center", "command_center_ui.html")
STATE_JSON = os.path.join(SCRATCH, "command_center_state.json")
STATIC_HTML = os.path.join(SCRATCH, "GRPHX_COMMAND_CENTER.html")

INV_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-inventory-agent", "scripts", "inventory_agent.py")
CRO_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-cro-agent", "scripts", "cro_audit_agent.py")
CRO_JSON = os.path.join(SCRATCH, "cro_reports", "cro_audit_latest.json")
FINANCE_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-finance-pnl-agent", "scripts", "finance_pnl_agent.py")
FINANCE_JSON = os.path.join(SCRATCH, "finance_reports", "finance_latest.json")
NDR_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-ndr-rto-shield-agent", "scripts", "ndr_rto_shield_agent.py")
NDR_JSON = os.path.join(SCRATCH, "ndr_shield", "ndr_latest.json")
TREND_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-trend-intelligence-agent", "scripts", "trend_intel_agent.py")
TREND_JSON = os.path.join(SCRATCH, "trend_reports", "trend_latest.json")
IG_DM_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-ig-dm-closer-agent", "scripts", "ig_dm_closer_agent.py")
IG_DM_JSON = os.path.join(SCRATCH, "ig_dm_closer", "ig_dm_latest.json")
VIP_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-vip-drop-blast-agent", "scripts", "vip_drop_blast_agent.py")
VIP_JSON = os.path.join(SCRATCH, "vip_drop_blast", "vip_drop_latest.json")
COMP_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-meta-growth", "scripts", "competitor_outlier_radar.py")
COMP_JSON = os.path.join(SCRATCH, "meta_reports", "competitor_outlier_radar.json")
COMP_MD = os.path.join(SCRATCH, "meta_reports", "competitor_outlier_radar.md")
CREATIVE_OS_DIR = "/Users/abhiknandy/Projects/grphx-creative-os"
SSD_MODELS_DIR = "/Volumes/GRPHX_AI/Models"
PILOT_IMG_PATH = "/Users/abhiknandy/.gemini/antigravity/brain/2f190480-8d9f-4509-aa57-e7524a4dad2b/gta6_pilot_frame_01_duo_1797436334406.jpg"
INV_JSON = os.path.join(SCRATCH, "inventory_reports", "inventory_latest.json")
CART_DB = os.path.join(SCRATCH, "cart_recovery", "recovery_ledger.db")
ORDER_DB = os.path.join(SCRATCH, "order_concierge", "order_lifecycle_ledger.db")
CREATOR_DB = os.path.join(SCRATCH, "creator_seeding", "seeding_ledger.db")
WA_INBOX_DB = os.path.join(SCRATCH, "wa_concierge", "inbox_ledger.db")
AUTOPILOT_STATUS_JSON = os.path.join(SCRATCH, "autopilot", "autopilot_status.json")
AUTOPILOT_BRIEF_MD = os.path.join(SCRATCH, "autopilot", "DAILY_FOUNDER_BRIEF.md")
SOCIAL_CAL = os.path.join(SCRATCH, "social_reports", "weekly_calendar_current.json")

SHOPIFY_API_VERSION = "2025-01"
META_GRAPH = "https://graph.facebook.com/v21.0"

SYNC_LOCK = threading.Lock()
AUTO_SYNC_INTERVAL_SEC = 7200  # 2 hours default
STATE = {
    "last_full_sync": "",
    "next_auto_sync_epoch": 0,
    "auto_sync_hours": 2,
    "inventory": {},
    "carts": {},
    "orders": {},
    "meta": {},
    "competitors": {},
    "video_studio": {},
    "decisions": {},
    "cro": {},
    "finance": {},
    "creators": {},
    "autopilot": {},
    "ndr": {},
    "integrations": {},
    "trends": {},
    "ig_dm": {},
    "vip_drop": {},
    "errors": {},
}


def now_ist():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")


def load_env():
    env = {}
    for fname in [".env.meta", ".env.shopify", ".env.social"]:
        p = os.path.join(ROOT, fname)
        if not os.path.exists(p):
            continue
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def normalize_in_phone(raw):
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    return digits if len(digits) >= 11 else ""


def get_shopify_token(shop, env):
    if env.get("SHOPIFY_ADMIN_TOKEN"):
        return env["SHOPIFY_ADMIN_TOKEN"], None
    cid = env.get("SHOPIFY_CLIENT_ID", "")
    csec = env.get("SHOPIFY_CLIENT_SECRET", "")
    if not cid or not csec:
        return "", "Missing Shopify credentials in .env.shopify"
    req = urllib.request.Request(
        f"https://{shop}/admin/oauth/access_token",
        data=json.dumps({
            "client_id": cid,
            "client_secret": csec,
            "grant_type": "client_credentials",
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8")).get("access_token", ""), None
    except urllib.error.HTTPError as e:
        return "", f"Shopify OAuth HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:180]}"
    except Exception as e:
        return "", str(e)


def shopify_graphql(shop, token, query, variables=None):
    body = {"query": query}
    if variables:
        body["variables"] = variables
    req = urllib.request.Request(
        f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "X-Shopify-Access-Token": token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def meta_get(token, path):
    sep = "&" if "?" in path else "?"
    url = f"{META_GRAPH}/{path}{sep}access_token={urllib.parse.quote(token)}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.loads(r.read().decode("utf-8")), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:180]}"
    except Exception as e:
        return None, str(e)


def parse_age_hours(ts):
    if not ts:
        return 0.0
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        now = datetime.datetime.now(dt.tzinfo) if dt.tzinfo else datetime.datetime.now(datetime.timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 3600.0)
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# AGENT 1: INVENTORY
# ---------------------------------------------------------------------------
def sync_inventory():
    res = subprocess.run([sys.executable, INV_SCRIPT], capture_output=True, text=True, timeout=50)
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "Inventory sync failed")[:250])
    if not os.path.exists(INV_JSON):
        raise RuntimeError("inventory_latest.json not generated")
    with open(INV_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# AGENT 2: ABANDONED CARTS
# ---------------------------------------------------------------------------
def sync_carts(env):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok, err = get_shopify_token(shop, env)
    if err:
        raise RuntimeError(err)

    q = """
    {
      abandonedCheckouts(first: 40, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            createdAt
            abandonedCheckoutUrl
            totalPriceSet { shopMoney { amount } }
            customer { firstName email phone }
            shippingAddress { firstName phone city }
            billingAddress { firstName phone }
            lineItems(first: 5) { edges { node { title variantTitle quantity } } }
          }
        }
      }
      orders(first: 100, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            name
            createdAt
            email
            phone
            customer { email phone }
            shippingAddress { phone }
            totalPriceSet { shopMoney { amount } }
          }
        }
      }
    }
    """
    gql = shopify_graphql(shop, tok, q)
    if gql.get("errors"):
        raise RuntimeError(gql["errors"][0].get("message", "GraphQL error"))

    data = gql.get("data") or {}
    # Build conversion map
    order_contacts = {}
    for edge in ((data.get("orders") or {}).get("edges") or []):
        o = edge["node"]
        amt = float(((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)
        info = {"order_name": o.get("name"), "amount": amt, "created_at": o.get("createdAt")}
        for em in [o.get("email"), (o.get("customer") or {}).get("email")]:
            if em:
                order_contacts[em.strip().lower()] = info
        for ph in [o.get("phone"), (o.get("customer") or {}).get("phone"), (o.get("shippingAddress") or {}).get("phone")]:
            np = normalize_in_phone(ph)
            if np:
                order_contacts[np] = info

    # Read SQLite cart recovery ledger
    ledger = {}
    if os.path.exists(CART_DB):
        try:
            conn = sqlite3.connect(CART_DB)
            for row in conn.execute("SELECT checkout_id, touch1_sent_at, touch2_sent_at, recovered_order_id, recovered_inr FROM checkouts"):
                ledger[str(row[0])] = {
                    "touch1_sent_at": row[1] or "",
                    "touch2_sent_at": row[2] or "",
                    "recovered_order_id": row[3] or "",
                    "recovered_inr": float(row[4] or 0),
                }
            conn.close()
        except Exception:
            pass

    rows = []
    active_48h_count = 0
    active_48h_value = 0.0
    touches_sent = 0
    recovered_count = 0
    recovered_inr = 0.0

    for edge in ((data.get("abandonedCheckouts") or {}).get("edges") or []):
        c = edge["node"]
        cid = str(c.get("id") or "").split("/")[-1]
        age_h = parse_age_hours(c.get("createdAt"))
        cust = c.get("customer") or {}
        ship = c.get("shippingAddress") or {}
        bill = c.get("billingAddress") or {}
        first = (cust.get("firstName") or ship.get("firstName") or bill.get("firstName") or "Guest").strip()
        phone = normalize_in_phone(cust.get("phone") or ship.get("phone") or bill.get("phone"))
        email = (cust.get("email") or "").strip().lower()
        city = (ship.get("city") or "").strip()
        items = [
            f"{(e.get('node') or {}).get('title', 'GRPHX Piece')} ({(e.get('node') or {}).get('variantTitle') or 'Standard'})"
            for e in ((c.get("lineItems") or {}).get("edges") or [])
        ]
        amt = float(((c.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)
        url = c.get("abandonedCheckoutUrl") or "https://www.grphx.in/cart"

        led = ledger.get(cid, {})
        t1 = led.get("touch1_sent_at", "")
        t2 = led.get("touch2_sent_at", "")
        if t1:
            touches_sent += 1
        if t2:
            touches_sent += 1

        conv = order_contacts.get(email) or order_contacts.get(phone)
        is_recovered = bool(conv and conv.get("created_at", "") >= (c.get("createdAt") or ""))
        if is_recovered:
            recovered_count += 1
            recovered_inr += float(conv.get("amount") or amt)

        is_recent_48h = age_h <= 48.0
        if is_recent_48h and not is_recovered:
            active_48h_count += 1
            active_48h_value += amt

        if is_recovered:
            wa_status = f"RECOVERED ({conv.get('order_name', 'PAID')})"
        elif t2:
            wa_status = "TOUCH 2 SENT"
        elif t1:
            wa_status = "TOUCH 1 SENT"
        elif is_recent_48h and age_h >= 0.75:
            wa_status = "QUEUED NEXT RUN"
        elif is_recent_48h:
            wa_status = "WAITING (45m)"
        else:
            wa_status = "ARCHIVE (>48h)"

        wa_msg = urllib.parse.quote(
            f"Hi {first}, your {' + '.join(items) if items else 'GRPHX piece'} is still reserved in your bag: {url}"
        )
        rows.append({
            "checkout_id": cid,
            "created_at": (c.get("createdAt") or "")[:16].replace("T", " "),
            "age_h": round(age_h, 1),
            "is_recent_48h": is_recent_48h,
            "customer_name": first,
            "phone": phone,
            "email": email,
            "city": city,
            "items": " + ".join(items) if items else "GRPHX Piece",
            "total_inr": amt,
            "checkout_url": url,
            "wa_link": f"https://wa.me/{phone}?text={wa_msg}" if phone else "",
            "touch1_sent_at": t1,
            "touch2_sent_at": t2,
            "status": wa_status,
            "recovered": is_recovered,
        })

    return {
        "synced_at": now_ist(),
        "autopilot": "HOURLY (9:15 AM – 9:15 PM IST)",
        "sender_phone": "+91 95992 22877",
        "summary": {
            "total_carts_loaded": len(rows),
            "active_48h_count": active_48h_count,
            "active_48h_value": active_48h_value,
            "touches_sent": touches_sent,
            "recovered_count": recovered_count,
            "recovered_inr": recovered_inr,
        },
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# AGENT 3: ORDERS & COD SHIELD
# ---------------------------------------------------------------------------
def sync_orders(env):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok, err = get_shopify_token(shop, env)
    if err:
        raise RuntimeError(err)

    q = """
    {
      orders(first: 60, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            name
            createdAt
            cancelledAt
            displayFinancialStatus
            displayFulfillmentStatus
            tags
            paymentGatewayNames
            totalPriceSet { shopMoney { amount } }
            customer { firstName email phone }
            shippingAddress { firstName phone city }
            billingAddress { firstName phone }
            lineItems(first: 5) { edges { node { title variantTitle quantity } } }
            fulfillments(first: 3) {
              createdAt
              status
              trackingInfo { company number url }
            }
          }
        }
      }
    }
    """
    gql = shopify_graphql(shop, tok, q)
    if gql.get("errors"):
        raise RuntimeError(gql["errors"][0].get("message", "GraphQL error"))

    # Read SQLite order lifecycle ledger
    ledger = {}
    if os.path.exists(ORDER_DB):
        try:
            conn = sqlite3.connect(ORDER_DB)
            for row in conn.execute(
                "SELECT order_id, confirm_sent_at, cod_confirmed, needs_studio_call, shipped_sent_at, ugc_sent_at FROM orders"
            ):
                ledger[str(row[0])] = {
                    "confirm_sent_at": row[1] or "",
                    "cod_confirmed": int(row[2] or 0),
                    "needs_studio_call": int(row[3] or 0),
                    "shipped_sent_at": row[4] or "",
                    "ugc_sent_at": row[5] or "",
                }
            conn.close()
        except Exception:
            pass

    rows = []
    prepaid_count = 0
    prepaid_rev = 0.0
    cod_count = 0
    cod_rev = 0.0
    cod_confirmed_count = 0
    cod_pending_wa = 0
    cod_call_flag_count = 0
    cancelled_count = 0

    for edge in (((gql.get("data") or {}).get("orders") or {}).get("edges") or []):
        o = edge["node"]
        oid = str(o.get("id") or "").split("/")[-1]
        is_cancelled = bool(o.get("cancelledAt"))
        if is_cancelled:
            cancelled_count += 1

        cust = o.get("customer") or {}
        ship = o.get("shippingAddress") or {}
        bill = o.get("billingAddress") or {}
        first = (cust.get("firstName") or ship.get("firstName") or bill.get("firstName") or "Customer").strip()
        phone = normalize_in_phone(cust.get("phone") or ship.get("phone") or bill.get("phone"))
        city = (ship.get("city") or "India").strip()
        items = [
            f"{(e.get('node') or {}).get('title', 'GRPHX Piece')} ({(e.get('node') or {}).get('variantTitle') or 'Std'})"
            for e in ((o.get("lineItems") or {}).get("edges") or [])
        ]
        amt = float(((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)
        fin = (o.get("displayFinancialStatus") or "").upper()
        fulf = (o.get("displayFulfillmentStatus") or "UNFULFILLED").upper()
        gws = " ".join(o.get("paymentGatewayNames") or []).lower()
        tags_lower = [t.lower() for t in (o.get("tags") or [])]

        is_cod = ("cash" in gws or "cod" in gws) or (fin in ("PENDING", "AUTHORIZED") and "razorpay" not in gws and "shopify_payments" not in gws)
        payment_type = "COD" if is_cod else "PREPAID"

        if not is_cancelled:
            if is_cod:
                cod_count += 1
                cod_rev += amt
            else:
                prepaid_count += 1
                prepaid_rev += amt

        led = ledger.get(oid, {})
        confirm_sent = led.get("confirm_sent_at", "")
        shipped_sent = led.get("shipped_sent_at", "")
        ugc_sent = led.get("ugc_sent_at", "")
        cod_conf = bool(led.get("cod_confirmed") or any(t in tags_lower for t in ("cod-confirmed", "cod_confirmed", "confirmed")) or fulf == "FULFILLED")
        age_h = parse_age_hours(o.get("createdAt"))
        needs_call = bool(
            is_cod and not is_cancelled and not cod_conf and fulf != "FULFILLED"
            and (led.get("needs_studio_call") or (age_h >= 2.0 and (o.get("createdAt") or "") >= "2026-12-16T11:45:00Z"))
        )

        if is_cancelled:
            cod_status = "CANCELLED"
        elif not is_cod:
            cod_status = "PREPAID CONFIRMED" if confirm_sent else ("PREPAID (HISTORICAL)" if (o.get("createdAt") or "") < "2026-12-16T11:45:00Z" else "PREPAID (QUEUED)")
        else:
            if cod_conf:
                cod_status = "COD CONFIRMED"
                cod_confirmed_count += 1
            elif needs_call:
                cod_status = "CALL BEFORE PACKING"
                cod_call_flag_count += 1
            elif confirm_sent:
                cod_status = "WA PING SENT"
                cod_pending_wa += 1
            elif (o.get("createdAt") or "") < "2026-12-16T11:45:00Z":
                cod_status = "HISTORICAL COD"
            else:
                cod_status = "WA PING QUEUED"
                cod_pending_wa += 1

        trk_url = ""
        trk_num = ""
        for fl in (o.get("fulfillments") or []):
            ti = fl.get("trackingInfo") or []
            if ti:
                trk_num = ti[0].get("number") or ""
                trk_url = ti[0].get("url") or ""
                break

        wa_msg = urllib.parse.quote(
            f"Hi {first}, reaching out from GRPHX studio to confirm your order {o.get('name')} ({' + '.join(items)}) to {city} before dispatch."
        )
        rows.append({
            "order_id": oid,
            "order_name": o.get("name") or f"#{oid}",
            "created_at": (o.get("createdAt") or "")[:16].replace("T", " "),
            "age_h": round(age_h, 1),
            "customer_name": first,
            "phone": phone,
            "city": city,
            "items": " + ".join(items) if items else "GRPHX Piece",
            "total_inr": amt,
            "payment_type": payment_type,
            "financial_status": fin,
            "fulfillment_status": fulf,
            "cancelled": is_cancelled,
            "cod_status": cod_status,
            "cod_confirmed": cod_conf,
            "needs_call": needs_call,
            "confirm_sent_at": confirm_sent,
            "shipped_sent_at": shipped_sent,
            "ugc_sent_at": ugc_sent,
            "tracking_number": trk_num,
            "tracking_url": trk_url,
            "wa_link": f"https://wa.me/{phone}?text={wa_msg}" if phone else "",
        })

    total_active = prepaid_count + cod_count
    return {
        "synced_at": now_ist(),
        "autopilot": "EVERY 30 MINS (9:00 AM – 9:30 PM IST)",
        "summary": {
            "total_orders": total_active,
            "cancelled_orders": cancelled_count,
            "total_rev": prepaid_rev + cod_rev,
            "prepaid_count": prepaid_count,
            "prepaid_rev": prepaid_rev,
            "prepaid_pct": round((prepaid_count / total_active) * 100, 1) if total_active else 0.0,
            "cod_count": cod_count,
            "cod_rev": cod_rev,
            "cod_pct": round((cod_count / total_active) * 100, 1) if total_active else 0.0,
            "cod_confirmed": cod_confirmed_count,
            "cod_pending_wa": cod_pending_wa,
            "cod_call_flag": cod_call_flag_count,
        },
        "rows": rows,
    }


def mark_cod_confirmed_in_db(order_id, order_name=""):
    os.makedirs(os.path.dirname(ORDER_DB), exist_ok=True)
    conn = sqlite3.connect(ORDER_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            order_name TEXT,
            created_at TEXT,
            customer_name TEXT,
            phone TEXT,
            city TEXT,
            items_summary TEXT,
            total_inr REAL,
            payment_type TEXT,
            is_preorder INTEGER DEFAULT 0,
            confirm_sent_at TEXT,
            confirm_msg_id TEXT,
            cod_confirmed INTEGER DEFAULT 0,
            needs_studio_call INTEGER DEFAULT 0,
            fulfilled_at TEXT,
            tracking_company TEXT,
            tracking_number TEXT,
            tracking_url TEXT,
            shipped_sent_at TEXT,
            shipped_msg_id TEXT,
            ugc_sent_at TEXT,
            ugc_msg_id TEXT,
            opted_out INTEGER DEFAULT 0,
            updated_at TEXT
        )
    """)
    ts = now_ist()
    cur = conn.execute("UPDATE orders SET cod_confirmed=1, needs_studio_call=0, updated_at=? WHERE order_id=? OR order_name=?", (ts, str(order_id), str(order_name or order_id)))
    if cur.rowcount == 0:
        conn.execute(
            "INSERT OR REPLACE INTO orders (order_id, order_name, payment_type, cod_confirmed, needs_studio_call, updated_at) VALUES (?,?,?,?,?,?)",
            (str(order_id), str(order_name or order_id), "COD", 1, 0, ts),
        )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# AGENT 4: META ADS, INSTAGRAM & WHATSAPP HEALTH
# ---------------------------------------------------------------------------
def parse_meta_actions(actions_list):
    out = {
        "link_click": 0,
        "view_content": 0,
        "add_to_cart": 0,
        "initiate_checkout": 0,
        "purchase": 0,
        "landing_page_view": 0,
        "dm_conversations": 0,
    }
    for a in (actions_list or []):
        at = a.get("action_type", "")
        val = int(float(a.get("value") or 0))
        if at == "link_click":
            out["link_click"] = max(out["link_click"], val)
        elif at in ("offsite_conversion.fb_pixel_view_content", "view_content"):
            out["view_content"] = max(out["view_content"], val)
        elif at in ("offsite_conversion.fb_pixel_add_to_cart", "add_to_cart"):
            out["add_to_cart"] = max(out["add_to_cart"], val)
        elif at in ("offsite_conversion.fb_pixel_initiate_checkout", "initiate_checkout"):
            out["initiate_checkout"] = max(out["initiate_checkout"], val)
        elif at in ("offsite_conversion.fb_pixel_purchase", "purchase"):
            out["purchase"] = max(out["purchase"], val)
        elif at == "landing_page_view":
            out["landing_page_view"] = max(out["landing_page_view"], val)
        elif at in (
            "onsite_conversion.messaging_conversation_started_7d",
            "onsite_conversion.messaging_first_reply",
        ):
            out["dm_conversations"] = max(out["dm_conversations"], val)
    return out


def sync_meta(env):
    token = env.get("META_ACCESS_TOKEN", "")
    if not token:
        raise RuntimeError("Missing META_ACCESS_TOKEN in .env.meta")
    ad_acct = env.get("META_AD_ACCOUNT_ID", "act_1016592990815999")
    ig_id = env.get("IG_USER_ID", "17841472159385447")
    waba_id = env.get("WHATSAPP_WABA_ID", "1359544169389342")
    phone_id = env.get("WHATSAPP_PHONE_NUMBER_ID", "1531170780060043")

    acct_info, _ = meta_get(token, f"{ad_acct}?fields=name,currency,funding_source_details,amount_spent")
    acct2_info, _ = meta_get(token, "act_1378676852388285?fields=name,funding_source_details")
    ins_today, _ = meta_get(token, f"{ad_acct}/insights?date_preset=today&fields=spend,impressions,clicks,ctr,cpc,actions")
    ins_7d, _ = meta_get(token, f"{ad_acct}/insights?date_preset=last_7d&fields=spend,impressions,clicks,ctr,cpc,actions")
    adsets_raw, _ = meta_get(token, f"{ad_acct}/adsets?fields=id,name,status,effective_status,daily_budget,optimization_goal&limit=20")
    ads_raw, _ = meta_get(token, f"{ad_acct}/ads?fields=id,name,effective_status,insights.date_preset(last_7d){{spend,impressions,clicks,ctr,cpc,actions}}&limit=25")

    ig_prof, _ = meta_get(token, f"{ig_id}?fields=username,followers_count,media_count")
    ig_media, _ = meta_get(token, f"{ig_id}/media?fields=id,caption,media_type,permalink,timestamp,like_count,comments_count&limit=8")

    wa_phone, _ = meta_get(token, f"{phone_id}?fields=display_phone_number,verified_name,status,name_status,quality_rating")
    wa_tpls, _ = meta_get(token, f"{waba_id}/message_templates?fields=name,status,category&limit=30")

    def unpack_ins(raw):
        d = ((raw or {}).get("data") or [{}])[0] if raw else {}
        acts = parse_meta_actions(d.get("actions"))
        return {
            "spend": round(float(d.get("spend") or 0), 2),
            "impressions": int(d.get("impressions") or 0),
            "clicks": int(d.get("clicks") or 0),
            "ctr": round(float(d.get("ctr") or 0), 2),
            "cpc": round(float(d.get("cpc") or 0), 2),
            **acts,
        }

    adsets = []
    for a in ((adsets_raw or {}).get("data") or []):
        adsets.append({
            "id": a.get("id"),
            "name": a.get("name"),
            "status": a.get("effective_status") or a.get("status"),
            "daily_budget_inr": round(int(a.get("daily_budget") or 0) / 100.0, 0),
            "goal": a.get("optimization_goal"),
        })

    ads = []
    for ad in ((ads_raw or {}).get("data") or []):
        ins = unpack_ins(ad.get("insights"))
        if ad.get("effective_status") == "ACTIVE" or ins["spend"] > 0:
            ads.append({
                "id": ad.get("id"),
                "name": ad.get("name"),
                "status": ad.get("effective_status"),
                **ins,
            })

    posts = []
    for m in ((ig_media or {}).get("data") or []):
        posts.append({
            "type": m.get("media_type"),
            "caption": ((m.get("caption") or "").splitlines()[0] if m.get("caption") else "")[:75],
            "likes": int(m.get("like_count") or 0),
            "comments": int(m.get("comments_count") or 0),
            "timestamp": (m.get("timestamp") or "")[:16].replace("T", " "),
            "permalink": m.get("permalink") or "",
        })

    cal_slots = []
    if os.path.exists(SOCIAL_CAL):
        try:
            cal_data = json.load(open(SOCIAL_CAL))
            cal_slots = cal_data if isinstance(cal_data, list) else cal_data.get("slots", [])
        except Exception:
            pass

    tpl_list = (wa_tpls or {}).get("data") or []
    return {
        "synced_at": now_ist(),
        "primary_account": {
            "id": ad_acct,
            "name": (acct_info or {}).get("name", "Graphx shopify"),
            "available_funds": ((acct_info or {}).get("funding_source_details") or {}).get("display_string", "—"),
        },
        "founder_reel_account": {
            "id": "act_1378676852388285",
            "available_funds": ((acct2_info or {}).get("funding_source_details") or {}).get("display_string", "—"),
        },
        "today": unpack_ins(ins_today),
        "last_7d": unpack_ins(ins_7d),
        "adsets": adsets,
        "ads": ads,
        "instagram": {
            "username": (ig_prof or {}).get("username", "grphx.in"),
            "followers": int((ig_prof or {}).get("followers_count") or 0),
            "media_count": int((ig_prof or {}).get("media_count") or 0),
            "recent_posts": posts,
        },
        "calendar": cal_slots[:8],
        "whatsapp": {
            "phone": (wa_phone or {}).get("display_phone_number", "+91 95992 22877"),
            "status": (wa_phone or {}).get("status", "UNKNOWN"),
            "name_status": (wa_phone or {}).get("name_status", "UNKNOWN"),
            "quality": (wa_phone or {}).get("quality_rating", "UNKNOWN"),
            "templates_approved": sum(1 for t in tpl_list if t.get("status") == "APPROVED"),
            "templates_total": len(tpl_list),
            "templates": tpl_list,
        },
    }


def sync_competitors(run_apify=False):
    if run_apify:
        res = subprocess.run(
            [sys.executable, COMP_SCRIPT, "--out-json", COMP_JSON, "--out-md", COMP_MD],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=150,
        )
        if res.returncode != 0:
            raise RuntimeError((res.stderr or res.stdout or "Apify competitor scan failed")[:250])
    if os.path.exists(COMP_JSON):
        with open(COMP_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    return {"mode": "not_run", "generated_at": "", "watchlist": [], "reel_outliers": [], "winning_ads": [], "errors": []}


def sync_video_studio():
    ssd_mounted = os.path.isdir(SSD_MODELS_DIR)
    models = []
    if ssd_mounted:
        for name in sorted(os.listdir(SSD_MODELS_DIR)):
            if name.startswith("."):
                continue
            p = os.path.join(SSD_MODELS_DIR, name)
            size_gb = 0.0
            if os.path.isfile(p):
                size_gb = round(os.path.getsize(p) / (1024 ** 3), 2)
            elif os.path.isdir(p):
                tot = 0
                for dp, _, fn in os.walk(p):
                    for f in fn:
                        try:
                            tot += os.path.getsize(os.path.join(dp, f))
                        except Exception:
                            pass
                size_gb = round(tot / (1024 ** 3), 2)
            models.append({"name": name, "size_gb": size_gb, "path": p})

    wf_dir = os.path.join(CREATIVE_OS_DIR, "workflows")
    workflows = []
    if os.path.isdir(wf_dir):
        for fn in sorted(os.listdir(wf_dir)):
            if fn.endswith(".json"):
                fp = os.path.join(wf_dir, fn)
                meta = {}
                try:
                    meta = json.load(open(fp)).get("_meta") or {}
                except Exception:
                    pass
                workflows.append({
                    "file": fn,
                    "name": meta.get("name", fn),
                    "rules": meta.get("rules", ""),
                    "est": meta.get("est_render_time", meta.get("benefits", "ComfyUI API ready")),
                })

    return {
        "synced_at": now_ist(),
        "ssd_mounted": ssd_mounted,
        "ssd_models": models,
        "workflows": workflows,
        "pilot_available": os.path.exists(PILOT_IMG_PATH),
        "vast_cmd": "bash scripts/vast_bootstrap_wan22.sh --all",
        "modal_cmd": "pip install modal && modal setup && modal run scripts/modal_wan22_worker.py::bootstrap_weights && modal deploy scripts/modal_wan22_worker.py",
        "upgrades": [
            {"name": "SageAttention v2 + TeaCache", "impact": "25-35s per 14B Wan 2.2 clip (3x faster)", "status": "READY IN V2.5 BOOTSTRAP"},
            {"name": "SAM 2 + Wan VACE 14B Inpainting", "impact": "Frame-accurate mask/garment fix (zero pixel-patch smudges)", "status": "WORKFLOW READY"},
            {"name": "MMAudio Large 44k v2 (ComfyUI-MMAudio)", "impact": "Synced footsteps, V8 engine & ambient foley at ₹0/clip", "status": "WORKFLOW READY"},
            {"name": "OpenAI Vision QA Gate (vision_qa_gate.py)", "impact": "Auto-flags eye slits, white rings & garment drift at 2fps", "status": "READY (OPENAI + LOCAL)"},
            {"name": "Wan 2.2 Animate + Fun Control 14B", "impact": "Reference motion transfer & first/last frame garment lock", "status": "26GB ON GRPHX_AI SSD"},
            {"name": "Modal L40S Serverless Worker", "impact": "Pay-per-second cloud GPU (₹0/hr idle)", "status": "DEPLOY READY"},
        ],
    }


def sync_cro():
    subprocess.run([sys.executable, CRO_SCRIPT], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
    if os.path.exists(CRO_JSON):
        return json.load(open(CRO_JSON, "r", encoding="utf-8"))
    return {}


def sync_finance():
    subprocess.run([sys.executable, FINANCE_SCRIPT], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
    if os.path.exists(FINANCE_JSON):
        return json.load(open(FINANCE_JSON, "r", encoding="utf-8"))
    return {}


def sync_creators():
    rows = []
    if os.path.exists(CREATOR_DB):
        conn = sqlite3.connect(CREATOR_DB)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT * FROM creators WHERE handle NOT LIKE '@slot_%' "
            "ORDER BY CASE status WHEN 'shipped' THEN 1 WHEN 'confirmed' THEN 2 WHEN 'outreach_sent' THEN 3 WHEN 'vetted' THEN 4 WHEN 'posted' THEN 5 ELSE 6 END, vet_score DESC"
        )
        for r in cur.fetchall():
            d = dict(r)
            first = (d.get("name") or d.get("handle", "")[1:]).split()[0]
            sku = d.get("sku") or "Contrast Stitch Trackpant"
            code = d.get("code") or "GRPHX10"
            d["tier"] = "barter" if "[BATCH-1 ZERO-BUDGET BARTER]" in (d.get("notes") or "") else "human_hardware"
            d["dm_copy"] = (
                f"Hey {first} — really like the restraint and framing on your feed. "
                f"We're building GRPHX (www.grphx.in), an architectural luxury streetwear house out of India. "
                f"We'd love to send you our {sku} (physically in stock — dispatches in 48h) with zero upfront strings; "
                f"if you love the weight and fit, we'd love to do a monochrome IG Collab Post together + set up your private code ({code}). "
                f"Can I send a piece across this week? Just reply with your size & address."
            )
            rows.append(d)
        conn.close()
    barter_cnt = sum(1 for r in rows if r["tier"] == "barter")
    hh_cnt = sum(1 for r in rows if r["tier"] == "human_hardware")
    outreach_cnt = sum(1 for r in rows if r.get("status") in ("outreach_sent", "confirmed", "shipped", "posted", "whitelisted"))
    shipped_cnt = sum(1 for r in rows if r.get("status") in ("shipped", "posted", "whitelisted"))
    posted_cnt = sum(1 for r in rows if r.get("status") in ("posted", "whitelisted"))
    return {
        "synced_at": now_ist(),
        "summary": {
            "total": len(rows),
            "barter_count": barter_cnt,
            "human_hardware_count": hh_cnt,
            "outreach_sent": outreach_cnt,
            "shipped": shipped_cnt,
            "posted": posted_cnt,
        },
        "rows": rows,
    }


def update_creator_status_in_db(handle, status):
    if not os.path.exists(CREATOR_DB):
        return
    h = handle if handle.startswith("@") else f"@{handle}"
    conn = sqlite3.connect(CREATOR_DB)
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    shipped_at = datetime.date.today().isoformat() if status == "shipped" else None
    conn.execute(
        "UPDATE creators SET status=?, shipped_at=COALESCE(?, shipped_at), updated_at=? WHERE handle=?",
        (status, shipped_at, ts, h),
    )
    conn.commit()
    conn.close()


def sync_autopilot():
    st = {}
    if os.path.exists(AUTOPILOT_STATUS_JSON):
        try:
            st = json.load(open(AUTOPILOT_STATUS_JSON, "r", encoding="utf-8"))
        except Exception:
            st = {}

    launch_labels = [
        ("in.grphx.autopilot.orders", "Order Concierge & COD Shield", "Every 30 mins (9 AM – 10 PM IST)"),
        ("in.grphx.autopilot.carts", "Abandoned Cart Recovery", "Hourly (9 AM – 10 PM IST)"),
        ("in.grphx.autopilot.ndr_shield", "1st Delivery Failure (NDR) Shield", "Every 30 mins (9 AM – 10 PM IST)"),
        ("in.grphx.autopilot.morning_brief", "Daily Founder Brief & P&L", "Daily at 09:00 IST"),
        ("in.grphx.autopilot.command_center", "GRPHX Studio OS Server (:8790)", "Always-On KeepAlive (2h auto-sync)"),
        ("in.grphx.autopilot.wa_concierge", "2-Way WhatsApp Concierge (:8791)", "Always-On KeepAlive (Qwen 3.8 + Auto-COD + NDR)"),
        ("in.grphx.autopilot.wa_tunnel", "Cloudflare HTTPS Tunnel (:8791)", "Always-On Public Webhook HTTPS"),
        ("in.grphx.autopilot.backup", "Nightly SQLite & Ledger Backup", "Daily at 23:55 IST (30d retention)"),
        ("in.grphx.autopilot.trends", "Weekly Garment Trend & Reel AI", "Every Monday at 09:30 IST (Qwen 3.8)"),
    ]
    uid = os.getuid()
    agents = []
    active_cnt = 0
    for lbl, title, sched in launch_labels:
        state_str = "INSTALLED"
        is_active = False
        try:
            res = subprocess.run(["launchctl", "print", f"gui/{uid}/{lbl}"], capture_output=True, text=True, timeout=3)
            if res.returncode == 0:
                is_active = True
                state_str = "ACTIVE"
                for line in res.stdout.splitlines():
                    if "state =" in line:
                        state_str = line.split("=", 1)[1].strip().upper()
                        break
            else:
                state_str = "NOT LOADED"
        except Exception:
            plist = os.path.expanduser(f"~/Library/LaunchAgents/{lbl}.plist")
            if os.path.exists(plist):
                is_active = True
                state_str = "PLIST INSTALLED"
        if is_active:
            active_cnt += 1
        agents.append({"label": lbl, "title": title, "schedule": sched, "state": state_str, "active": is_active})

    inbox = []
    if os.path.exists(WA_INBOX_DB):
        try:
            c = sqlite3.connect(WA_INBOX_DB)
            c.row_factory = sqlite3.Row
            inbox = [dict(r) for r in c.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 30").fetchall()]
            c.close()
        except Exception:
            pass

    brief_md = ""
    if os.path.exists(AUTOPILOT_BRIEF_MD):
        try:
            brief_md = open(AUTOPILOT_BRIEF_MD, "r", encoding="utf-8").read()
        except Exception:
            pass

    tunnel_url = ""
    tun_file = os.path.join(SCRATCH, "wa_concierge", "public_tunnel_url.txt")
    if os.path.exists(tun_file):
        try:
            tunnel_url = open(tun_file, "r", encoding="utf-8").read().strip()
        except Exception:
            pass

    return {
        "synced_at": now_ist(),
        "active_launchagents": active_cnt,
        "total_launchagents": len(launch_labels),
        "launchagents": agents,
        "jobs": st.get("jobs") or {},
        "wa_inbox_count": len(inbox),
        "wa_inbox": inbox,
        "wa_tunnel_url": tunnel_url,
        "wa_webhook_url": f"{tunnel_url}/webhook" if tunnel_url else "",
        "wa_verify_token": load_env().get("WHATSAPP_VERIFY_TOKEN", "grphx_wa_concierge_2027"),
        "brief_excerpt": brief_md[:2500],
    }


def _read_env_file(path):
    out = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _mask_secret(val):
    v = (val or "").strip()
    if not v or v.startswith("YOUR_"):
        return ""
    if len(v) <= 6:
        return "••••"
    return f"{v[:4]}••••{v[-4:]}"


def _upsert_env_keys(filename, updates):
    """Safely update keys in a chmod-600 workspace .env.* file without exposing raw secrets in STATE."""
    allowed_files = {".env.delhivery", ".env.llm", ".env.shiprocket", ".env.social"}
    if filename not in allowed_files:
        raise ValueError(f"Unsupported env file: {filename}")
    path = os.path.join(ROOT, filename)
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()

    clean_updates = {k: str(v).strip() for k, v in updates.items() if str(v).strip() != ""}
    seen = set()
    new_lines = []
    for line in lines:
        s = line.strip()
        matched = False
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in clean_updates:
                new_lines.append(f"{k}={clean_updates[k]}")
                seen.add(k)
                matched = True
        if not matched:
            new_lines.append(line)
    for k, v in clean_updates.items():
        if k not in seen:
            new_lines.append(f"{k}={v}")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines) + "\n")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass
    return list(clean_updates.keys())


def sync_integrations():
    """Return strictly MASKED key status for the UI (never writes raw secrets into STATE or static HTML)."""
    dlv = _read_env_file(os.path.join(ROOT, ".env.delhivery"))
    llm = _read_env_file(os.path.join(ROOT, ".env.llm"))
    sr = _read_env_file(os.path.join(ROOT, ".env.shiprocket"))
    meta = _read_env_file(os.path.join(ROOT, ".env.meta"))
    shop = _read_env_file(os.path.join(ROOT, ".env.shopify"))

    tun = ""
    tun_f = os.path.join(SCRATCH, "wa_concierge", "public_tunnel_url.txt")
    if os.path.exists(tun_f):
        tun = open(tun_f, "r", encoding="utf-8").read().strip()

    return {
        "synced_at": now_ist(),
        "delhivery": {
            "token_set": bool(dlv.get("DELHIVERY_API_TOKEN")),
            "token_mask": _mask_secret(dlv.get("DELHIVERY_API_TOKEN")),
            "webhook_url": f"{tun}/webhook/delhivery" if tun else "",
            "smtp_set": bool(dlv.get("SMTP_HOST") and dlv.get("SMTP_USER") and dlv.get("SMTP_PASS")),
            "smtp_host": dlv.get("SMTP_HOST", "smtp.gmail.com"),
            "smtp_user": dlv.get("SMTP_USER", ""),
            "founder_cc": dlv.get("FOUNDER_CC_EMAIL", ""),
        },
        "llm": {
            "groq_set": bool(llm.get("GROQ_API_KEY")),
            "groq_mask": _mask_secret(llm.get("GROQ_API_KEY")),
            "hf_set": bool(llm.get("HF_TOKEN")),
            "hf_mask": _mask_secret(llm.get("HF_TOKEN")),
            "openrouter_set": bool(llm.get("OPENROUTER_API_KEY")),
            "openrouter_mask": _mask_secret(llm.get("OPENROUTER_API_KEY")),
            "model": llm.get("LLM_MODEL", "qwen/qwen3.8-27b"),
        },
        "shiprocket": {
            "email": sr.get("SHIPROCKET_EMAIL", ""),
            "password_set": bool(sr.get("SHIPROCKET_PASSWORD")),
        },
        "core": {
            "shopify_shop": shop.get("SHOPIFY_SHOP", "grphx-3.myshopify.com"),
            "shopify_set": bool(shop.get("SHOPIFY_CLIENT_ID")),
            "meta_set": bool(meta.get("META_ACCESS_TOKEN")),
            "wa_phone": meta.get("WHATSAPP_DISPLAY_PHONE", "+91 95992 22877"),
            "wa_webhook_url": f"{tun}/webhook" if tun else "",
        },
    }


def test_delhivery_token():
    dlv = _read_env_file(os.path.join(ROOT, ".env.delhivery"))
    tok = (dlv.get("DELHIVERY_API_TOKEN") or "").strip()
    if not tok:
        return {"ok": False, "message": "DELHIVERY_API_TOKEN is not saved yet."}
    url = "https://track.delhivery.com/c/api/pin-codes/json/?filter_codes=110001"
    req = urllib.request.Request(url, headers={"Authorization": f"Token {tok}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode("utf-8"))
        ok = bool(body.get("delivery_codes"))
        return {"ok": ok, "message": "Delhivery One API Token VERIFIED LIVE (Pin 110001 OK)!" if ok else f"Unexpected response: {str(body)[:120]}"}
    except urllib.error.HTTPError as e:
        return {"ok": False, "message": f"Delhivery HTTP {e.code} — check token validity."}
    except Exception as e:
        return {"ok": False, "message": f"Connection error: {str(e)[:120]}"}


def sync_ndr():
    if os.path.exists(NDR_SCRIPT):
        try:
            subprocess.run([sys.executable, NDR_SCRIPT], cwd=ROOT, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=35)
        except Exception:
            pass
    if os.path.exists(NDR_JSON):
        return json.load(open(NDR_JSON, "r", encoding="utf-8"))
    return {"generated_at": now_ist(), "summary": {"total_cases": 0, "awaiting_customer_reply": 0, "fake_attempts_detected": 0, "real_attempts_rescheduled": 0, "complaints_raised": 0}, "rows": []}


def sync_trends(run_live=False):
    if run_live or not os.path.exists(TREND_JSON):
        if os.path.exists(TREND_SCRIPT):
            subprocess.run([sys.executable, TREND_SCRIPT], cwd=ROOT, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=55)
    if os.path.exists(TREND_JSON):
        return json.load(open(TREND_JSON, "r", encoding="utf-8"))
    return {}


def sync_ig_dm(run_live=True):
    if run_live or not os.path.exists(IG_DM_JSON):
        if os.path.exists(IG_DM_SCRIPT):
            subprocess.run([sys.executable, IG_DM_SCRIPT, "--sync"], cwd=ROOT, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    if os.path.exists(IG_DM_JSON):
        return json.load(open(IG_DM_JSON, "r", encoding="utf-8"))
    return {}


def sync_vip_drop(run_live=True):
    if run_live or not os.path.exists(VIP_JSON):
        if os.path.exists(VIP_SCRIPT):
            subprocess.run([sys.executable, VIP_SCRIPT, "--sync"], cwd=ROOT, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=35)
    if os.path.exists(VIP_JSON):
        return json.load(open(VIP_JSON, "r", encoding="utf-8"))
    return {}


def render_static_html(state_obj):
    if not os.path.exists(UI_HTML_PATH):
        return "<h1>UI template missing</h1>"
    tpl = open(UI_HTML_PATH, "r", encoding="utf-8").read()
    html = tpl.replace("__INITIAL_STATE_JSON__", json.dumps(state_obj))
    with open(STATIC_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    return html


def persist_state():
    os.makedirs(SCRATCH, exist_ok=True)
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(STATE, f, indent=2)
    render_static_html(STATE)


def run_sync(target="all"):
    env = load_env()
    with SYNC_LOCK:
        targets = ["inventory", "carts", "orders", "meta", "competitors", "video_studio", "cro", "finance", "creators", "autopilot", "ndr", "integrations", "trends", "ig_dm", "vip_drop"] if target == "all" else [target]
        for t in targets:
            try:
                if t == "inventory":
                    STATE["inventory"] = sync_inventory()
                elif t == "carts":
                    STATE["carts"] = sync_carts(env)
                elif t == "orders":
                    STATE["orders"] = sync_orders(env)
                elif t == "meta":
                    STATE["meta"] = sync_meta(env)
                elif t == "competitors":
                    STATE["competitors"] = sync_competitors(run_apify=(target == "competitors"))
                elif t == "video_studio":
                    STATE["video_studio"] = sync_video_studio()
                elif t == "cro":
                    STATE["cro"] = sync_cro()
                elif t == "finance":
                    STATE["finance"] = sync_finance()
                elif t == "creators":
                    STATE["creators"] = sync_creators()
                elif t == "autopilot":
                    STATE["autopilot"] = sync_autopilot()
                elif t == "ndr":
                    STATE["ndr"] = sync_ndr()
                elif t == "integrations":
                    STATE["integrations"] = sync_integrations()
                elif t == "trends":
                    STATE["trends"] = sync_trends(run_live=(target == "trends"))
                elif t == "ig_dm":
                    STATE["ig_dm"] = sync_ig_dm(run_live=True)
                elif t == "vip_drop":
                    STATE["vip_drop"] = sync_vip_drop(run_live=True)
                elif t == "decisions":
                    STATE["decisions"] = build_decision_state(STATE)
                STATE["errors"].pop(t, None)
            except Exception as exc:
                STATE["errors"][t] = str(exc)[:260]
        try:
            STATE["decisions"] = build_decision_state(STATE)
        except Exception as exc:
            STATE["errors"]["decisions"] = str(exc)[:260]
        if target == "all":
            STATE["last_full_sync"] = now_ist()
            STATE["next_auto_sync_epoch"] = int(time.time()) + AUTO_SYNC_INTERVAL_SEC
        persist_state()
        return dict(STATE)


def auto_sync_loop():
    while True:
        sleep_s = max(30, STATE.get("next_auto_sync_epoch", 0) - int(time.time()))
        time.sleep(sleep_s)
        print(f"[AUTO-SYNC] Refreshing all 4 GRPHX agents ({now_ist()})...", flush=True)
        run_sync("all")


class CommandCenterHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/state"):
            self._json(200, STATE)
            return
        if self.path.startswith("/api/inventory"):
            self._json(200, STATE.get("inventory") or {})
            return
        if self.path.startswith("/api/decisions"):
            self._json(200, STATE.get("decisions") or {})
            return
        if self.path.startswith("/api/cro"):
            self._json(200, STATE.get("cro") or {})
            return
        if self.path.startswith("/api/finance/beancount"):
            bc_path = os.path.join(SCRATCH, "finance_reports", "grphx_books.beancount")
            if os.path.exists(bc_path):
                data = open(bc_path, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="grphx_books.beancount"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._json(404, {"error": "Beancount ledger not generated yet"})
            return
        if self.path.startswith("/api/finance"):
            self._json(200, STATE.get("finance") or {})
            return
        if self.path.startswith("/api/creators"):
            self._json(200, STATE.get("creators") or {})
            return
        if self.path.startswith("/api/autopilot"):
            self._json(200, STATE.get("autopilot") or {})
            return
        if self.path.startswith("/api/ndr"):
            self._json(200, STATE.get("ndr") or {})
            return
        if self.path.startswith("/api/integrations"):
            STATE["integrations"] = sync_integrations()
            self._json(200, STATE["integrations"])
            return
        if self.path.startswith("/api/trends"):
            self._json(200, STATE.get("trends") or {})
            return
        if self.path.startswith("/api/ig-dm"):
            self._json(200, STATE.get("ig_dm") or {})
            return
        if self.path.startswith("/api/vip-drop"):
            self._json(200, STATE.get("vip_drop") or {})
            return
        if self.path.startswith("/assets/gta6_pilot.jpg") and os.path.exists(PILOT_IMG_PATH):
            data = open(PILOT_IMG_PATH, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        html = render_static_html(STATE).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
        try:
            body = json.loads(raw) if raw.strip() else {}
        except Exception:
            body = {}

        if self.path == "/api/sync/all" or self.path == "/api/sync":
            self._json(200, run_sync("all"))
            return
        if self.path.startswith("/api/sync/"):
            agent = self.path.split("/api/sync/", 1)[1].strip("/")
            if agent in ("inventory", "carts", "orders", "meta", "competitors", "video_studio", "decisions", "cro", "finance", "creators", "autopilot", "ndr", "integrations", "trends", "ig_dm", "vip_drop"):
                self._json(200, run_sync(agent))
                return
        if self.path == "/api/vip-drop/add":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-vip-drop-blast-agent", "scripts"))
            import vip_drop_blast_agent as vdb
            try:
                nm = str(body.get("name") or "").strip()
                em = str(body.get("email") or "").strip()
                ph = str(body.get("phone") or "").strip()
                nt = str(body.get("note") or "VIP 01.01 Drop").strip()
                if not em and not ph:
                    self._json(400, {"ok": False, "error": "Email or WhatsApp number required"})
                    return
                STATE["vip_drop"] = vdb.add_manual_vip(nm, em, ph, nt)
                persist_state()
                self._json(200, {"ok": True, "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/vip-drop/test-email":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-vip-drop-blast-agent", "scripts"))
            import vip_drop_blast_agent as vdb
            try:
                res = vdb.send_founder_test_email(str(body.get("wave_id") or "W1_T24H"), str(body.get("to_email") or ""))
                self._json(200, res)
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/vip-drop/dispatch":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-vip-drop-blast-agent", "scripts"))
            import vip_drop_blast_agent as vdb
            try:
                wid = str(body.get("wave_id") or "W1_T24H")
                ch = str(body.get("channel") or "email")
                dry = bool(body.get("dry_run", True))
                res = vdb.dispatch_wave(wid, channel=ch, dry_run=dry)
                STATE["vip_drop"] = res.pop("state_vip", STATE.get("vip_drop"))
                persist_state()
                self._json(200, {**res, "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/ig-dm/draft":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-ig-dm-closer-agent", "scripts"))
            import ig_dm_closer_agent as igc
            try:
                handle = str(body.get("handle") or "ig_lead").strip()
                txt = str(body.get("text") or "").strip()
                ch = str(body.get("channel") or "DM").upper()
                live = bool(body.get("send_live"))
                ig_uid = str(body.get("ig_user_id") or "").strip()
                cid = str(body.get("comment_id") or "").strip()
                if not txt:
                    self._json(400, {"ok": False, "error": "Message text is required"})
                    return
                res = igc.log_interaction(handle, txt, channel=ch, ig_user_id=ig_uid, comment_id=cid, live_reply=live)
                STATE["ig_dm"] = igc.sync_snapshot()
                persist_state()
                self._json(200, {"ok": True, "result": res, "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/ig-dm/stage":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-ig-dm-closer-agent", "scripts"))
            import ig_dm_closer_agent as igc
            try:
                STATE["ig_dm"] = igc.update_lead_stage(int(body.get("id")), str(body.get("stage") or "NEW"))
                persist_state()
                self._json(200, {"ok": True, "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/ig-dm/simulate":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-ig-dm-closer-agent", "scripts"))
            import ig_dm_closer_agent as igc
            try:
                sim = igc.run_simulation()
                STATE["ig_dm"] = sim["snapshot"]
                persist_state()
                self._json(200, {"ok": True, "simulated": sim["simulated"], "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/orders/confirm":
            oid = body.get("order_id", "")
            oname = body.get("order_name", "")
            if not oid and not oname:
                self._json(400, {"error": "Missing order_id"})
                return
            mark_cod_confirmed_in_db(oid, oname)
            self._json(200, run_sync("orders"))
            return
        if self.path == "/api/creators/status":
            handle = body.get("handle", "")
            status = body.get("status", "")
            if not handle or status not in ("vetted", "outreach_sent", "confirmed", "shipped", "posted"):
                self._json(400, {"error": "Invalid handle or status"})
                return
            update_creator_status_in_db(handle, status)
            self._json(200, run_sync("creators"))
            return
        if self.path == "/api/finance/expense":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-finance-pnl-agent", "scripts"))
            import finance_pnl_agent as fp
            try:
                amt = float(body.get("amount_inr") or 0)
                if amt <= 0:
                    self._json(400, {"ok": False, "error": "Amount must be > 0"})
                    return
                fp.add_expense(body.get("expense_date"), body.get("category"), body.get("description"), amt)
                self._json(200, {"ok": True, "state": run_sync("finance")})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
            return
        if self.path == "/api/finance/expense/delete":
            sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-finance-pnl-agent", "scripts"))
            import finance_pnl_agent as fp
            try:
                fp.delete_expense(int(body.get("id")))
                self._json(200, {"ok": True, "state": run_sync("finance")})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
            return
        if self.path == "/api/finance/upload-bill":
            import base64
            import accounts_pro_engine as ape
            try:
                b64 = body.get("pdf_base64", "")
                if "," in b64:
                    b64 = b64.split(",", 1)[1]
                pdf_bytes = base64.b64decode(b64)
                parsed = ape.parse_gst_bill_pdf(pdf_bytes, filename=body.get("filename") or "invoice.pdf")
                if float(parsed.get("total_inr") or 0) > 0:
                    ape.save_parsed_bill_to_ledger(parsed)
                self._json(200, {"ok": True, "parsed": parsed, "state": run_sync("finance")})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
            return
        if self.path == "/api/finance/reconcile-csv":
            import accounts_pro_engine as ape
            try:
                res = ape.ingest_payout_csv(body.get("csv_text") or "", source=body.get("source") or "DELHIVERY_COD")
                self._json(200, {"ok": True, "result": res, "state": run_sync("finance")})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
            return
        if self.path == "/api/wa/send":
            to_phone = normalize_in_phone(body.get("phone", ""))
            msg_text = str(body.get("text") or "").strip()
            customer_name = str(body.get("customer_name") or "Customer").strip()
            if not to_phone or not msg_text:
                self._json(400, {"ok": False, "error": "Phone and message text are required"})
                return
            try:
                sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-whatsapp-concierge-agent", "scripts"))
                import wa_concierge_server as wac
                wac.send_wa_text(load_env(), to_phone, msg_text)
                conn = wac.init_inbox_db()
                conn.execute(
                    "INSERT INTO messages (timestamp, phone, sender_name, inbound_text, detected_intent, reply_text, action_taken, sent_live) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (now_ist(), to_phone, customer_name, "[Founder Manual Reply]", "FOUNDER_MANUAL_REPLY", msg_text, "SENT_FROM_STUDIO_OS", 1),
                )
                conn.commit()
                conn.close()
                self._json(200, {"ok": True, "state": run_sync("autopilot")})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)[:220]})
            return
        if self.path == "/api/settings/save":
            env_file = body.get("env_file", "")
            updates = body.get("updates") or {}
            try:
                saved = _upsert_env_keys(env_file, updates)
                STATE["integrations"] = sync_integrations()
                persist_state()
                self._json(200, {"ok": True, "saved_keys": saved, "state": STATE})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
            return
        if self.path == "/api/settings/test":
            provider = (body.get("provider") or "").lower()
            if provider == "delhivery":
                self._json(200, test_delhivery_token())
                return
            if provider == "llm":
                from cloud_llm_client import chat_completion, resolve_cloud_llm
                cfg = resolve_cloud_llm()
                if not cfg:
                    self._json(200, {"ok": False, "message": "No Cloud LLM key saved in .env.llm"})
                    return
                res, err = chat_completion([{"role": "user", "content": "Reply OK"}], max_tokens=10, temperature=0.0)
                self._json(200, {"ok": bool(res and not err), "message": f"LIVE OK ({cfg['provider']} · {cfg['model']})" if res else str(err)})
                return
            self._json(400, {"ok": False, "message": "Unknown provider"})
            return
        self._json(404, {"error": "Unknown endpoint"})


def main():
    global AUTO_SYNC_INTERVAL_SEC
    ap = argparse.ArgumentParser(description="GRPHX Studio OS — Unified Multi-Agent Command Center")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--auto-sync-hours", type=float, default=2.0, help="Automatic background refresh interval in hours (default: 2)")
    ap.add_argument("--sync-once", action="store_true", help="Sync all 4 agents, write static HTML, and exit")
    ap.add_argument("--skip-boot-sync", action="store_true", help="Serve cached state immediately without running a blocking boot sync")
    args = ap.parse_args()

    AUTO_SYNC_INTERVAL_SEC = max(300, int(args.auto_sync_hours * 3600))
    STATE["auto_sync_hours"] = args.auto_sync_hours

    # Load previous cache immediately if present, then sync fresh
    if os.path.exists(STATE_JSON):
        try:
            prev = json.load(open(STATE_JSON))
            for k in ("inventory", "carts", "orders", "meta", "competitors", "video_studio", "decisions", "cro", "finance", "creators", "autopilot", "ndr", "integrations", "trends", "ig_dm", "vip_drop", "last_full_sync", "next_auto_sync_epoch"):
                if prev.get(k):
                    STATE[k] = prev[k]
        except Exception:
            pass

    if not args.skip_boot_sync or not STATE.get("last_full_sync"):
        print(f"[BOOT] Running initial live sync across all GRPHX agents...", flush=True)
        run_sync("all")
        print(f"[SYNCED] All agents updated at {STATE['last_full_sync']} (errors: {STATE['errors'] or 'none'})", flush=True)
    else:
        # Always refresh fast local-only SQLite/JSON views on boot (<5ms, zero network calls)
        try:
            STATE["creators"] = sync_creators()
            STATE["autopilot"] = sync_autopilot()
            STATE["integrations"] = sync_integrations()
            if os.path.exists(NDR_JSON):
                STATE["ndr"] = json.load(open(NDR_JSON, "r", encoding="utf-8"))
            if os.path.exists(TREND_JSON):
                STATE["trends"] = json.load(open(TREND_JSON, "r", encoding="utf-8"))
            if os.path.exists(IG_DM_JSON):
                STATE["ig_dm"] = json.load(open(IG_DM_JSON, "r", encoding="utf-8"))
            if os.path.exists(VIP_JSON):
                STATE["vip_drop"] = json.load(open(VIP_JSON, "r", encoding="utf-8"))
            persist_state()
        except Exception:
            pass
        print(f"[BOOT] Loaded fresh cached state from {STATE['last_full_sync']}", flush=True)

    if args.sync_once:
        return

    threading.Thread(target=auto_sync_loop, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), CommandCenterHandler)
    print(f"GRPHX STUDIO OS Command Center LIVE at http://127.0.0.1:{args.port} (auto-sync every {args.auto_sync_hours:g}h)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
