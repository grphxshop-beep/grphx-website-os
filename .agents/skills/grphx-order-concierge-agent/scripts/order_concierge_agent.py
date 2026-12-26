#!/usr/bin/env python3
"""
GRPHX Autonomous Order Lifecycle, COD Shield, Live Tracking & Mask UGC Agent
- Pulls live Shopify orders created on/after go-live cutoff (never blasts historical orders)
- Stage 1A (Prepaid): Instant UTILITY WhatsApp confirmation (grphx_order_confirmed_v1)
- Stage 1B (COD Shield): Instant UTILITY COD verification (grphx_cod_confirm_v1)
- Stage 1C (COD Escalation > 2h unconfirmed): Flags CALL BEFORE PACKING with 1-tap tel: link (never auto-calls)
- Stage 2 (Fulfilled): Live tracking alert (grphx_order_shipped_v1)
- Stage 3 (Day +5 post-dispatch): OBJECT 00 Mask UGC check-in (grphx_mask_ugc_checkin_v1)
- SQLite deduplication ledger + India Quiet Hours (22:00 - 09:00 IST) + safe --dry-run default
"""

import argparse
import datetime
import json
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
DATA_DIR = os.path.join(ROOT, "scratch", "order_concierge")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "order_lifecycle_ledger.db")
QUEUE_MD = os.path.join(DATA_DIR, "ORDER_LIFECYCLE_QUEUE.md")

GRAPH = "https://graph.facebook.com/v21.0"
SHOPIFY_API_VERSION = "2025-01"
DEFAULT_CUTOFF_UTC = "2026-12-16T11:45:00Z"  # Strict go-live cutoff: never message historical orders

WA_PROD = {
    "waba_id": "1359544169389342",
    "phone_number_id": "1531170780060043",
    "display_phone": "+91 95992 22877",
}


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


def init_db():
    conn = sqlite3.connect(DB_PATH)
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
    conn.commit()
    return conn


def normalize_in_phone(raw):
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    if len(digits) >= 11:
        return digits
    return ""


def is_quiet_hours_ist(now_dt=None):
    now = now_dt or datetime.datetime.now()
    return now.hour >= 22 or now.hour < 9


def parse_age_hours(ts):
    if not ts:
        return 0.0
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        now = datetime.datetime.now(dt.tzinfo) if dt.tzinfo else datetime.datetime.now(datetime.timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 3600.0)
    except Exception:
        return 0.0


def get_shopify_token(shop, env):
    if env.get("SHOPIFY_ADMIN_TOKEN"):
        return env["SHOPIFY_ADMIN_TOKEN"], None
    cid = env.get("SHOPIFY_CLIENT_ID", "")
    csec = env.get("SHOPIFY_CLIENT_SECRET", "")
    if not cid or not csec:
        return "", "Missing SHOPIFY_CLIENT_ID / SHOPIFY_CLIENT_SECRET in .env.shopify"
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
            res = json.loads(r.read().decode("utf-8"))
            return res.get("access_token", ""), None
    except urllib.error.HTTPError as e:
        return "", f"Shopify OAuth HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:220]}"


def shopify_graphql(shop, token, query, variables=None):
    url = f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json"
    body = {"query": query}
    if variables:
        body["variables"] = variables
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "X-Shopify-Access-Token": token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_shopify_orders(env, since_utc=DEFAULT_CUTOFF_UTC):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok, err = get_shopify_token(shop, env)
    if err or not tok:
        return None, err or "Unable to obtain Shopify Admin token"

    q = """
    query($ordQuery: String!) {
      orders(first: 50, query: $ordQuery, sortKey: CREATED_AT, reverse: true) {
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
    gql = shopify_graphql(shop, tok, q, {"ordQuery": f"created_at:>={since_utc}"})
    if gql.get("errors"):
        return None, f"Shopify GraphQL error: {gql['errors'][0].get('message')}"

    orders = []
    for edge in ((gql.get("data") or {}).get("orders") or {}).get("edges", []):
        o = edge.get("node") or {}
        if o.get("cancelledAt"):
            continue
        cust = o.get("customer") or {}
        ship = o.get("shippingAddress") or {}
        bill = o.get("billingAddress") or {}
        first = (cust.get("firstName") or ship.get("firstName") or bill.get("firstName") or "there").strip()
        phone = normalize_in_phone(cust.get("phone") or ship.get("phone") or bill.get("phone"))
        city = (ship.get("city") or "India").strip()

        items = [
            f"{(e.get('node') or {}).get('title', 'GRPHX Piece')} ({(e.get('node') or {}).get('variantTitle') or 'Standard'})"
            for e in (o.get("lineItems") or {}).get("edges", [])
        ]
        items_summary = " + ".join(items) if items else "GRPHX Piece"
        amt = float(((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)

        fin = (o.get("displayFinancialStatus") or "").upper()
        gws = " ".join(o.get("paymentGatewayNames") or []).lower()
        is_cod = (fin in ("PENDING", "AUTHORIZED")) and (
            "cash" in gws or "cod" in gws or "manual" in gws or fin == "PENDING"
        )
        tags_lower = [t.lower() for t in (o.get("tags") or [])]
        is_preorder = ("pre-order" in tags_lower) or ("preorder" in tags_lower)

        fulf_at = ""
        trk_co = ""
        trk_num = ""
        trk_url = ""
        for fl in (o.get("fulfillments") or []):
            if (fl.get("status") or "").upper() in ("SUCCESS", "OPEN", "IN_TRANSIT", "DELIVERED", ""):
                fulf_at = fl.get("createdAt") or fulf_at
                tinfo = fl.get("trackingInfo") or []
                if tinfo:
                    trk_co = (tinfo[0].get("company") or "").strip()
                    trk_num = (tinfo[0].get("number") or "").strip()
                    trk_url = (tinfo[0].get("url") or "").strip()
                    break

        raw_id = str(o.get("id") or "").split("/")[-1]
        orders.append({
            "order_id": raw_id,
            "order_name": o.get("name") or f"#{raw_id}",
            "created_at": o.get("createdAt") or "",
            "customer_name": first,
            "phone": phone,
            "city": city,
            "items_summary": items_summary[:120],
            "total_inr": amt,
            "payment_type": "COD" if is_cod else "PREPAID",
            "is_preorder": 1 if is_preorder else 0,
            "fulfillment_status": (o.get("displayFulfillmentStatus") or "UNFULFILLED").upper(),
            "fulfilled_at": fulf_at,
            "tracking_company": trk_co or "GRPHX Express Courier",
            "tracking_number": trk_num or "Updating",
            "tracking_url": trk_url or "https://www.grphx.in/pages/track-order",
            "cod_tag_confirmed": any(t in tags_lower for t in ("cod-confirmed", "cod_confirmed", "confirmed")),
        })
    return orders, None


def simulated_orders():
    now = datetime.datetime.now(datetime.timezone.utc)
    return [
        {
            "order_id": "SIM-ORD-1042",
            "order_name": "#1042",
            "created_at": (now - datetime.timedelta(minutes=12)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "customer_name": "Aarav",
            "phone": "919876543210",
            "city": "Mumbai",
            "items_summary": "Contrast Stitch Trackpant (Black / L)",
            "total_inr": 1999.0,
            "payment_type": "PREPAID",
            "is_preorder": 0,
            "fulfillment_status": "UNFULFILLED",
            "fulfilled_at": "",
            "tracking_company": "",
            "tracking_number": "",
            "tracking_url": "",
            "cod_tag_confirmed": False,
        },
        {
            "order_id": "SIM-ORD-1043",
            "order_name": "#1043",
            "created_at": (now - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "customer_name": "Rohan",
            "phone": "919811223344",
            "city": "Bengaluru",
            "items_summary": "Signature Heavyweight Terry Tee (Black / XL)",
            "total_inr": 1499.0,
            "payment_type": "COD",
            "is_preorder": 0,
            "fulfillment_status": "UNFULFILLED",
            "fulfilled_at": "",
            "tracking_company": "",
            "tracking_number": "",
            "tracking_url": "",
            "cod_tag_confirmed": False,
        },
        {
            "order_id": "SIM-ORD-1039",
            "order_name": "#1039",
            "created_at": (now - datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "customer_name": "Kabir",
            "phone": "919822334455",
            "city": "New Delhi",
            "items_summary": "4-Pocket Utility Shirt (Black / L)",
            "total_inr": 3499.0,
            "payment_type": "PREPAID",
            "is_preorder": 0,
            "fulfillment_status": "FULFILLED",
            "fulfilled_at": (now - datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tracking_company": "BlueDart",
            "tracking_number": "BD774920183",
            "tracking_url": "https://www.grphx.in/pages/track-order",
            "cod_tag_confirmed": False,
        },
        {
            "order_id": "SIM-ORD-1028",
            "order_name": "#1028",
            "created_at": (now - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "customer_name": "Rhea",
            "phone": "919833445566",
            "city": "Pune",
            "items_summary": "Double-Waist Stripe Cutout Jeans (Ice Blue / M)",
            "total_inr": 4999.0,
            "payment_type": "PREPAID",
            "is_preorder": 0,
            "fulfillment_status": "FULFILLED",
            "fulfilled_at": (now - datetime.timedelta(days=6)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tracking_company": "Delhivery",
            "tracking_number": "DL149082736",
            "tracking_url": "https://www.grphx.in/pages/track-order",
            "cod_tag_confirmed": False,
        },
    ]


def send_wa_template(token, to_phone, tpl_name, body_params):
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": tpl_name,
            "language": {"code": "en_US"},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)[:120]} for p in body_params],
                }
            ],
        },
    }
    req = urllib.request.Request(
        f"{GRAPH}/{WA_PROD['phone_number_id']}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"WhatsApp HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:220]}")


def main():
    ap = argparse.ArgumentParser(description="GRPHX Order Lifecycle, COD Shield & Mask UGC Agent")
    ap.add_argument("--simulate", action="store_true", help="Run safe simulation across all 4 lifecycle stages")
    ap.add_argument("--execute", action="store_true", help="Send live WhatsApp messages (omit for safe dry-run)")
    ap.add_argument("--since", default=DEFAULT_CUTOFF_UTC, help="UTC ISO timestamp cutoff for live Shopify orders")
    ap.add_argument("--ignore-quiet-hours", action="store_true", help="Override 10 PM - 9 AM IST quiet hours guard")
    ap.add_argument("--mark-cod-confirmed", default="", help="Mark an order name (e.g. #1043) COD-confirmed in SQLite")
    args = ap.parse_args()

    conn = init_db()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")

    if args.mark_cod_confirmed:
        target = args.mark_cod_confirmed.strip()
        cur = conn.execute(
            "UPDATE orders SET cod_confirmed=1, needs_studio_call=0, updated_at=? WHERE order_name=? OR order_id=?",
            (now_str, target, target),
        )
        conn.commit()
        print(f"Marked {cur.rowcount} order(s) matching '{target}' as COD CONFIRMED.")
        return

    env = load_env()
    token = env.get("META_ACCESS_TOKEN", "")
    quiet = is_quiet_hours_ist() and not args.ignore_quiet_hours

    if args.simulate:
        orders = simulated_orders()
        source_label = "SIMULATION (4 sample GRPHX orders across all lifecycle stages)"
    else:
        orders, err = fetch_shopify_orders(env, since_utc=args.since)
        if err:
            print(f"[INFO] {err}")
            return
        source_label = f"LIVE SHOPIFY ({env.get('SHOPIFY_SHOP', 'grphx-3.myshopify.com')} since {args.since})"

    actions = []
    cod_call_list = []

    for o in orders:
        oid = o["order_id"]
        row = conn.execute(
            "SELECT confirm_sent_at, cod_confirmed, shipped_sent_at, ugc_sent_at, opted_out FROM orders WHERE order_id=?",
            (oid,),
        ).fetchone()

        if not row:
            if not args.simulate:
                conn.execute(
                    """INSERT INTO orders (
                        order_id, order_name, created_at, customer_name, phone, city, items_summary,
                        total_inr, payment_type, is_preorder, cod_confirmed, fulfilled_at,
                        tracking_company, tracking_number, tracking_url, updated_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        oid, o["order_name"], o["created_at"], o["customer_name"], o["phone"], o["city"],
                        o["items_summary"], o["total_inr"], o["payment_type"], o["is_preorder"],
                        1 if o["cod_tag_confirmed"] else 0, o["fulfilled_at"],
                        o["tracking_company"], o["tracking_number"], o["tracking_url"], now_str,
                    ),
                )
                conn.commit()
            confirm_sent, cod_confirmed, shipped_sent, ugc_sent, opted_out = (
                None, 1 if o["cod_tag_confirmed"] else 0, None, None, 0
            )
        else:
            confirm_sent, cod_confirmed, shipped_sent, ugc_sent, opted_out = row
            if o["cod_tag_confirmed"] and not cod_confirmed:
                cod_confirmed = 1
                if not args.simulate:
                    conn.execute("UPDATE orders SET cod_confirmed=1, needs_studio_call=0, updated_at=? WHERE order_id=?", (now_str, oid))
                    conn.commit()

        if opted_out:
            continue

        order_age_h = parse_age_hours(o["created_at"])
        fulf_age_h = parse_age_hours(o["fulfilled_at"]) if o["fulfilled_at"] else 0.0
        is_fulfilled = o["fulfillment_status"] in ("FULFILLED", "PARTIALLY_FULFILLED") or bool(o["fulfilled_at"])

        # Determine lifecycle action(s)
        # Stage 1: Order Confirmation or COD Shield
        if not confirm_sent and not is_fulfilled:
            if o["payment_type"] == "COD":
                tpl = "grphx_cod_confirm_v1"
                params = [o["order_name"], o["customer_name"], f"Rs. {o['total_inr']:,.0f}", o["items_summary"], o["city"]]
                stage = "COD_SHIELD_CONFIRM"
            else:
                tpl = "grphx_order_confirmed_v1"
                dispatch_eta = "starting 1st Jan (Pre-Order)" if o["is_preorder"] else "within 48 hours"
                params = [o["order_name"], o["customer_name"], o["items_summary"], dispatch_eta]
                stage = "PREPAID_ORDER_CONFIRM"

            status = "DRY_RUN_QUEUED"
            msg_id = ""
            if args.execute and not args.simulate:
                if not o["phone"]:
                    status = "SKIPPED_NO_PHONE"
                else:
                    try:
                        res = send_wa_template(token, o["phone"], tpl, params)
                        msg_id = (res.get("messages") or [{}])[0].get("id", "")
                        status = "SENT_WA_PROD"
                        conn.execute(
                            "UPDATE orders SET confirm_sent_at=?, confirm_msg_id=?, updated_at=? WHERE order_id=?",
                            (now_str, msg_id, now_str, oid),
                        )
                        conn.commit()
                    except Exception as exc:
                        status = f"SEND_FAILED: {str(exc)[:110]}"
            actions.append({"order": o, "stage": stage, "tpl": tpl, "status": status, "msg_id": msg_id})

        # Stage 1C: Unconfirmed COD > 2h -> Flag CALL BEFORE PACKING (never auto-call)
        if o["payment_type"] == "COD" and not cod_confirmed and not is_fulfilled and order_age_h >= 2.0:
            if not args.simulate:
                conn.execute("UPDATE orders SET needs_studio_call=1, updated_at=? WHERE order_id=?", (now_str, oid))
                conn.commit()
            cod_call_list.append({"order": o, "age_h": round(order_age_h, 1)})

        # Stage 2: Dispatched + Live Tracking Alert
        if is_fulfilled and not shipped_sent and fulf_age_h < 96.0:
            tpl = "grphx_order_shipped_v1"
            params = [o["order_name"], o["customer_name"], o["tracking_company"], o["tracking_number"], o["tracking_url"]]
            status = "DRY_RUN_QUEUED"
            msg_id = ""
            if args.execute and not args.simulate:
                if quiet:
                    status = "DEFERRED_QUIET_HOURS_IST"
                elif not o["phone"]:
                    status = "SKIPPED_NO_PHONE"
                else:
                    try:
                        res = send_wa_template(token, o["phone"], tpl, params)
                        msg_id = (res.get("messages") or [{}])[0].get("id", "")
                        status = "SENT_WA_PROD"
                        conn.execute(
                            "UPDATE orders SET shipped_sent_at=?, shipped_msg_id=?, fulfilled_at=?, tracking_company=?, tracking_number=?, tracking_url=?, updated_at=? WHERE order_id=?",
                            (now_str, msg_id, o["fulfilled_at"], o["tracking_company"], o["tracking_number"], o["tracking_url"], now_str, oid),
                        )
                        conn.commit()
                    except Exception as exc:
                        status = f"SEND_FAILED: {str(exc)[:110]}"
            actions.append({"order": o, "stage": "SHIPPED_TRACKING", "tpl": tpl, "status": status, "msg_id": msg_id})

        # Stage 3: Day +5 Post-Dispatch OBJECT 00 Mask UGC Check-In
        if is_fulfilled and not ugc_sent and fulf_age_h >= 120.0:
            tpl = "grphx_mask_ugc_checkin_v1"
            params = [o["customer_name"], o["items_summary"]]
            status = "DRY_RUN_QUEUED"
            msg_id = ""
            if args.execute and not args.simulate:
                if quiet:
                    status = "DEFERRED_QUIET_HOURS_IST"
                elif not o["phone"]:
                    status = "SKIPPED_NO_PHONE"
                else:
                    try:
                        res = send_wa_template(token, o["phone"], tpl, params)
                        msg_id = (res.get("messages") or [{}])[0].get("id", "")
                        status = "SENT_WA_PROD"
                        conn.execute(
                            "UPDATE orders SET ugc_sent_at=?, ugc_msg_id=?, updated_at=? WHERE order_id=?",
                            (now_str, msg_id, now_str, oid),
                        )
                        conn.commit()
                    except Exception as exc:
                        status = f"SEND_FAILED: {str(exc)[:110]}"
            actions.append({"order": o, "stage": "DAY5_MASK_UGC", "tpl": tpl, "status": status, "msg_id": msg_id})

    # Write ORDER_LIFECYCLE_QUEUE.md
    lines = [
        f"# GRPHX Order Lifecycle & COD Shield Queue ({now_str})",
        f"- **Source:** `{source_label}`",
        f"- **Mode:** `{'LIVE EXECUTE (prod +91 95992 22877)' if args.execute else 'SAFE DRY-RUN'}` | **Quiet Hours Active:** `{quiet}`",
        f"- **Lifecycle Actions:** `{len(actions)}` | **Unconfirmed COD Flagged for 15-Sec Studio Call:** `{len(cod_call_list)}`",
        "",
    ]

    if cod_call_list:
        lines.extend([
            "## CALL BEFORE PACKING — Unconfirmed COD Orders (> 2 hrs)",
            "| Order | Customer | City | Value | Age | 1-Tap Call | 1-Tap WhatsApp |",
            "| :--- | :--- | :--- | :---: | :---: | :--- | :--- |",
        ])
        for item in cod_call_list:
            o = item["order"]
            tel_link = f"[Call +{o['phone']}](tel:+{o['phone']})" if o["phone"] else "No phone"
            wa_msg = urllib.parse.quote(f"Hi {o['customer_name']}, calling/messaging from GRPHX studio to confirm your COD order {o['order_name']} ({o['items_summary']}) to {o['city']} before dispatch.")
            wa_link = f"[WhatsApp ↗](https://wa.me/{o['phone']}?text={wa_msg})" if o["phone"] else "No phone"
            lines.append(f"| `{o['order_name']}` | {o['customer_name']} | {o['city']} | ₹{o['total_inr']:,.0f} | {item['age_h']}h | {tel_link} | {wa_link} |")
        lines.append("")

    if not actions:
        lines.append("_No new live orders requiring a lifecycle touch since the go-live cutoff._")
    else:
        lines.extend([
            "## WhatsApp Lifecycle Actions",
            "| Order | Customer | Payment | Stage | Template | Value | Status |",
            "| :--- | :--- | :---: | :--- | :--- | :---: | :--- |",
        ])
        for a in actions:
            o = a["order"]
            lines.append(f"| `{o['order_name']}` | {o['customer_name']} | `{o['payment_type']}` | **{a['stage']}** | `{a['tpl']}` | ₹{o['total_inr']:,.0f} | **{a['status']}** |")

    with open(QUEUE_MD, "w") as f:
        f.write("\n".join(lines))
    print(f"Saved Lifecycle Queue: {QUEUE_MD}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
