#!/usr/bin/env python3
"""
GRPHX Autonomous Add-to-Cart & Abandoned Checkout Recovery Agent
- Pulls abandoned checkouts from Shopify Admin API (or Shopify CSV export / --simulate)
- Cross-checks recent Shopify orders so already-converted buyers are NEVER messaged
- Deduplicates & tracks Touch 1 (45m+) and Touch 2 (20h+) in SQLite ledger
- Enforces India Quiet Hours (22:00 - 09:00 IST)
- Generates CART_RECOVERY_QUEUE.md with 1-click wa.me concierge links
- Sends official WhatsApp Cloud API template messages ONLY when --execute is explicitly passed
"""

import argparse
import csv
import datetime
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[4])
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_trust"))
try:
    import grphx_trust_kernel as trust_kernel
    from grphx_policy_registry import is_quiet_hours, load_policy
except Exception:
    trust_kernel = None
    is_quiet_hours = None
    load_policy = lambda market="IN": {"messaging_governance": {"max_cart_reminders_per_checkout": 1}}

DATA_DIR = os.path.join(ROOT, "scratch", "cart_recovery")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "recovery_ledger.db")
QUEUE_MD = os.path.join(DATA_DIR, "CART_RECOVERY_QUEUE.md")

GRAPH = "https://graph.facebook.com/v21.0"
SHOPIFY_API_VERSION = "2025-01"

WA_CONFIG = {
    "prod": {
        "waba_id": "1359544169389342",
        "phone_number_id": "1531170780060043",
        "display_phone": "+91 95992 22877",
        "template_t1": "grphx_cart_recovery_v1",
        "template_t2": "grphx_cart_sizing_concierge_v1",
    },
    "dev": {
        "waba_id": "1312919680808389",
        "phone_number_id": "1069253879613541",
        "display_phone": "+1 555-652-1408",
        "template_t1": "grphx_abandoned_checkout_dev_v1",
        "template_t2": "grphx_abandoned_checkout_dev_v1",
    },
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
        CREATE TABLE IF NOT EXISTS checkouts (
            checkout_id TEXT PRIMARY KEY,
            created_at TEXT,
            customer_name TEXT,
            phone TEXT,
            email TEXT,
            items_summary TEXT,
            total_inr REAL,
            checkout_url TEXT,
            touch1_sent_at TEXT,
            touch2_sent_at TEXT,
            touch1_msg_id TEXT,
            touch2_msg_id TEXT,
            recovered_order_id TEXT,
            recovered_inr REAL DEFAULT 0,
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


def shopify_get(shop, token, path, params=None):
    q = f"?{urllib.parse.urlencode(params)}" if params else ""
    url = f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/{path}{q}"
    req = urllib.request.Request(url, headers={
        "X-Shopify-Access-Token": token,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def get_shopify_token(shop, env):
    """Support either static SHOPIFY_ADMIN_TOKEN or 2026 Dev Dashboard client_credentials exchange."""
    if env.get("SHOPIFY_ADMIN_TOKEN"):
        return env["SHOPIFY_ADMIN_TOKEN"], None
    cid = env.get("SHOPIFY_CLIENT_ID", "")
    csec = env.get("SHOPIFY_CLIENT_SECRET", "")
    if not cid or not csec:
        return "", "Set SHOPIFY_CLIENT_ID + SHOPIFY_CLIENT_SECRET (or SHOPIFY_ADMIN_TOKEN) in .env.shopify"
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
        body = e.read().decode("utf-8", errors="replace")
        return "", f"Shopify OAuth HTTP {e.code}: {body[:250]}"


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


def fetch_shopify_live(env, hours_back=48):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok, err = get_shopify_token(shop, env)
    if err or not tok:
        return None, set(), err or "Unable to obtain Shopify Admin token"

    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours_back)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = """
    query($ordQuery: String!) {
      abandonedCheckouts(first: 50, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            createdAt
            abandonedCheckoutUrl
            totalPriceSet { shopMoney { amount } }
            customer { firstName email phone }
            shippingAddress { firstName phone }
            billingAddress { firstName phone }
            lineItems(first: 5) { edges { node { title variantTitle quantity } } }
          }
        }
      }
      orders(first: 100, query: $ordQuery, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            email
            phone
            customer { email phone }
            shippingAddress { phone }
          }
        }
      }
    }
    """
    gql = shopify_graphql(shop, tok, q, {"ordQuery": f"created_at:>={since}"})
    level2_ok = True
    if gql.get("errors"):
        err_msg = gql["errors"][0].get("message", "")
        if "not approved to use" in err_msg:
            level2_ok = False
            q_l1 = """
            {
              abandonedCheckouts(first: 50, sortKey: CREATED_AT, reverse: true) {
                edges {
                  node {
                    id
                    createdAt
                    abandonedCheckoutUrl
                    totalPriceSet { shopMoney { amount } }
                    lineItems(first: 5) { edges { node { title variantTitle quantity } } }
                  }
                }
              }
            }
            """
            gql = shopify_graphql(shop, tok, q_l1)
            if gql.get("errors"):
                return None, set(), f"Shopify GraphQL error: {gql['errors'][0].get('message')}"
        else:
            return None, set(), f"Shopify GraphQL error: {err_msg}"

    if not level2_ok:
        print("[NOTE] Shopify Level 1 active (checkouts & recovery URLs live). Level 2 (Name/Email/Phone) is pending approval on Dev Dashboard.")

    data = gql.get("data") or {}
    converted = set()
    for edge in (data.get("orders") or {}).get("edges", []):
        o = edge.get("node") or {}
        for em in [o.get("email"), (o.get("customer") or {}).get("email")]:
            if em:
                converted.add(em.strip().lower())
        for ph in [o.get("phone"), (o.get("customer") or {}).get("phone"), (o.get("shippingAddress") or {}).get("phone")]:
            np = normalize_in_phone(ph)
            if np:
                converted.add(np)

    checkouts = []
    for edge in (data.get("abandonedCheckouts") or {}).get("edges", []):
        c = edge.get("node") or {}
        if parse_age_hours(c.get("createdAt")) > hours_back:
            continue
        cust = c.get("customer") or {}
        ship = c.get("shippingAddress") or {}
        bill = c.get("billingAddress") or {}
        first = cust.get("firstName") or ship.get("firstName") or bill.get("firstName") or "there"
        phone = normalize_in_phone(cust.get("phone") or ship.get("phone") or bill.get("phone"))
        items = [
            f"{(e.get('node') or {}).get('title', 'GRPHX Piece')} ({(e.get('node') or {}).get('variantTitle') or 'Standard'})"
            for e in (c.get("lineItems") or {}).get("edges", [])
        ]
        amt = ((c.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0
        raw_id = str(c.get("id") or "").split("/")[-1]
        checkouts.append({
            "checkout_id": raw_id,
            "created_at": c.get("createdAt"),
            "customer_name": first.strip(),
            "phone": phone,
            "email": (cust.get("email") or "").strip().lower(),
            "items_summary": " + ".join(items) if items else "GRPHX Piece",
            "total_inr": float(amt),
            "checkout_url": c.get("abandonedCheckoutUrl") or "https://www.grphx.in/cart",
        })
    return checkouts, converted, None


def load_from_csv(csv_path):
    checkouts = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, 1):
            cid = row.get("Checkout ID") or row.get("Id") or row.get("Name") or f"csv-{idx}"
            first = (row.get("Shipping Name") or row.get("Billing Name") or row.get("Customer Name") or "there").split()[0]
            phone = normalize_in_phone(row.get("Phone") or row.get("Shipping Phone") or row.get("Billing Phone") or "")
            email = (row.get("Email") or "").strip().lower()
            item = row.get("Lineitem name") or row.get("Items") or "GRPHX Piece"
            total = float(re.sub(r"[^\d.]", "", row.get("Total") or "0") or 0)
            url = row.get("Checkout URL") or row.get("Abandoned Checkout URL") or "https://www.grphx.in/cart"
            created = row.get("Created at") or datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            checkouts.append({
                "checkout_id": str(cid),
                "created_at": created,
                "customer_name": first,
                "phone": phone,
                "email": email,
                "items_summary": item,
                "total_inr": total,
                "checkout_url": url,
            })
    return checkouts, set()


def simulated_checkouts():
    t1_time = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    t2_time = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=22)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [
        {
            "checkout_id": "SIM-GX-1001",
            "created_at": t1_time,
            "customer_name": "Aarav",
            "phone": "919876543210",
            "email": "aarav.test@example.com",
            "items_summary": "Contrast Stitch Trackpant (Black / L) + Signature Tee (Black / L)",
            "total_inr": 2898.0,
            "checkout_url": "https://www.grphx.in/checkouts/cn/sim-gx-1001",
        },
        {
            "checkout_id": "SIM-GX-1002",
            "created_at": t2_time,
            "customer_name": "Rhea",
            "phone": "919811223344",
            "email": "rhea.test@example.com",
            "items_summary": "Double-Waist Stripe Cutout Jeans — Ice Blue (M)",
            "total_inr": 4999.0,
            "checkout_url": "https://www.grphx.in/checkouts/cn/sim-gx-1002",
        },
    ], set()


def parse_age_hours(ts):
    if not ts:
        return 2.0
    try:
        clean = ts.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(clean)
        now = datetime.datetime.now(dt.tzinfo) if dt.tzinfo else datetime.datetime.now(datetime.timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 3600.0)
    except Exception:
        return 2.0


def build_luxury_message(c, touch_num):
    if touch_num == 1:
        return (
            f"GRPHX — RESERVED IN YOUR BAG\n\n"
            f"Hi {c['customer_name']},\n\n"
            f"Your {c['items_summary']} (₹{c['total_inr']:,.0f}) is still held in your GRPHX bag:\n"
            f"{c['checkout_url']}\n\n"
            f"If you have any question on sizing, fabric weight, or delivery time to your city, just reply here — our studio team will help directly."
        )
    return (
        f"GRPHX — FIT & SIZING CONCIERGE\n\n"
        f"Hi {c['customer_name']},\n\n"
        f"Quick check-in on the {c['items_summary']} in your bag. Unsure between two sizes? "
        f"Reply with your height & weight and we'll confirm your exact fit before dispatch.\n\n"
        f"Resume anytime: {c['checkout_url']}"
    )


def build_wa_me_link(phone, text):
    if not phone:
        return ""
    return f"https://wa.me/{phone}?text={urllib.parse.quote(text)}"


def extract_url_suffix(full_url):
    m = re.match(r"https?://[^/]+/(.*)", full_url or "")
    return m.group(1) if m else "cart"


def send_wa_template(token, mode, to_phone, c, touch_num):
    cfg = WA_CONFIG[mode]
    tpl_name = cfg["template_t1"] if touch_num == 1 else cfg["template_t2"]
    suffix = extract_url_suffix(c["checkout_url"])

    if mode == "dev":
        components = [{
            "type": "button",
            "sub_type": "url",
            "index": "0",
            "parameters": [{"type": "text", "text": suffix}],
        }]
    else:
        # Production grphx_cart_recovery_v1: {{1}}=first_name, {{2}}=items_summary, button {{1}}=url_suffix
        components = [
            {
                "type": "body",
                "parameters": [
                    {"type": "text", "text": c["customer_name"]},
                    {"type": "text", "text": c["items_summary"][:120]},
                ],
            },
            {
                "type": "button",
                "sub_type": "url",
                "index": "0",
                "parameters": [{"type": "text", "text": suffix}],
            },
        ]

    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": tpl_name,
            "language": {"code": "en_US"},
            "components": components,
        },
    }
    req = urllib.request.Request(
        f"{GRAPH}/{cfg['phone_number_id']}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"WhatsApp API HTTP {e.code}: {body}")


def main():
    ap = argparse.ArgumentParser(description="GRPHX Abandoned Cart Recovery Agent")
    ap.add_argument("--csv", default="", help="Optional Shopify Abandoned Checkouts CSV path")
    ap.add_argument("--simulate", action="store_true", help="Run safe simulation with realistic GRPHX carts")
    ap.add_argument("--mode", choices=["prod", "dev"], default="prod", help="WhatsApp WABA mode")
    ap.add_argument("--execute", action="store_true", help="Send live WhatsApp messages (omit for safe dry-run)")
    ap.add_argument("--ignore-quiet-hours", action="store_true", help="Override 10 PM - 9 AM IST quiet hours guard")
    args = ap.parse_args()

    env = load_env()
    conn = init_db()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
    quiet = is_quiet_hours_ist() and not args.ignore_quiet_hours

    source_label = ""
    if args.simulate:
        checkouts, converted = simulated_checkouts()
        source_label = "SIMULATION (2 sample GRPHX abandoned carts)"
    elif args.csv:
        checkouts, converted = load_from_csv(args.csv)
        source_label = f"CSV ({args.csv})"
    else:
        checkouts, converted, err = fetch_shopify_live(env)
        if err:
            print(f"[INFO] {err}")
            print("Tip: Add SHOPIFY_ADMIN_TOKEN to .env.shopify, OR pass --csv <file>, OR run --simulate.")
            return
        source_label = f"LIVE SHOPIFY ({env.get('SHOPIFY_SHOP', 'grphx-3.myshopify.com')})"

    actions = []
    total_at_risk = 0.0

    for c in checkouts:
        cid = c["checkout_id"]
        if (c["email"] and c["email"] in converted) or (c["phone"] and c["phone"] in converted):
            continue

        cur = conn.execute("SELECT touch1_sent_at, touch2_sent_at, opted_out FROM checkouts WHERE checkout_id=?", (cid,))
        row = cur.fetchone()
        if not row:
            if not args.simulate:
                conn.execute(
                    "INSERT INTO checkouts (checkout_id, created_at, customer_name, phone, email, items_summary, total_inr, checkout_url, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (cid, c["created_at"], c["customer_name"], c["phone"], c["email"], c["items_summary"], c["total_inr"], c["checkout_url"], now_str),
                )
            t1_sent, t2_sent, opted_out = None, None, 0
        else:
            t1_sent, t2_sent, opted_out = row

        if opted_out:
            continue

        # P0.4 POLICY CAP: Strictly ONE eligible cart reminder per checkout (Touch 2 disabled by central policy)
        pol_cfg = load_policy("IN")
        max_reminders = int((pol_cfg.get("messaging_governance") or {}).get("max_cart_reminders_per_checkout", 1))
        age_h = parse_age_hours(c["created_at"])
        touch = None
        if not t1_sent and age_h >= 0.75:  # 45+ mins old -> Touch 1 (single approved reminder)
            touch = 1
        elif max_reminders >= 2 and t1_sent and not t2_sent and age_h >= 20.0:
            touch = 2
        elif args.simulate and not t1_sent:
            touch = 1

        if not touch:
            continue

        # P0.4 FULL 9-STATE WHATSAPP CONSENT & SUPPRESSION GATE
        consent_gate = None
        if trust_kernel and c["phone"]:
            consent_gate = trust_kernel.evaluate_whatsapp_send(
                phone=c["phone"],
                purpose="CART_RECOVERY",
                checkout_id=cid,
                already_purchased=False,
                template_approved=True,
                ignore_quiet_hours=args.ignore_quiet_hours,
            )

        total_at_risk += c["total_inr"]
        msg_text = build_luxury_message(c, touch)
        wa_link = build_wa_me_link(c["phone"], msg_text)
        status = "DRY_RUN_QUEUED"
        if consent_gate and not consent_gate["allowed"]:
            status = f"BLOCKED_CONSENT ({', '.join(consent_gate['block_reasons'])})"
        msg_id = ""

        if args.execute:
            if args.simulate:
                status = "BLOCKED_SIMULATE_NO_LIVE_SEND"
            elif consent_gate and not consent_gate["allowed"]:
                status = f"BLOCKED_CONSENT ({', '.join(consent_gate['block_reasons'])})"
            elif quiet:
                status = "DEFERRED_QUIET_HOURS_IST"
            elif not c["phone"]:
                status = "SKIPPED_NO_PHONE"
            else:
                try:
                    res = send_wa_template(env.get("META_ACCESS_TOKEN", ""), args.mode, c["phone"], c, touch)
                    msg_id = (res.get("messages") or [{}])[0].get("id", "")
                    status = f"SENT_WA_{args.mode.upper()}"
                    col_ts = "touch1_sent_at" if touch == 1 else "touch2_sent_at"
                    col_id = "touch1_msg_id" if touch == 1 else "touch2_msg_id"
                    conn.execute(f"UPDATE checkouts SET {col_ts}=?, {col_id}=?, updated_at=? WHERE checkout_id=?", (now_str, msg_id, now_str, cid))
                    conn.commit()
                    if trust_kernel:
                        trust_kernel.record_outbound_send(
                            channel="WHATSAPP",
                            phone=c["phone"],
                            purpose="CART_RECOVERY",
                            ref_id=cid,
                            template_name=WA_CONFIG[args.mode]["template_t1"],
                            provider_receipt_id=msg_id,
                            status=status,
                        )
                except Exception as exc:
                    status = f"SEND_FAILED: {str(exc)[:120]}"

        actions.append({
            "checkout": c,
            "touch": touch,
            "age_h": round(age_h, 1),
            "status": status,
            "msg_id": msg_id,
            "msg_text": msg_text,
            "wa_link": wa_link,
        })

    conn.commit()

    # Render Markdown Recovery Queue
    lines = [
        f"# GRPHX Abandoned Cart Recovery Queue ({now_str})",
        f"- **Source:** `{source_label}`",
        f"- **Mode:** `{'LIVE EXECUTE (' + args.mode + ')' if args.execute else 'SAFE DRY-RUN'}` | **Quiet Hours Active:** `{quiet}`",
        f"- **Eligible Carts Queued:** `{len(actions)}` | **Revenue Recoverable:** `₹{total_at_risk:,.0f}`",
        "",
    ]
    if not actions:
        lines.append("_No eligible abandoned checkouts requiring a recovery touch right now._")
    else:
        lines.append("| Checkout | Customer | Phone | Cart Value | Age | Touch | Status | 1-Click Concierge |")
        lines.append("| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |")
        for a in actions:
            c = a["checkout"]
            link_md = f"[Open WhatsApp ↗]({a['wa_link']})" if a["wa_link"] else "No phone"
            lines.append(f"| `{c['checkout_id']}` | {c['customer_name']} | `+{c['phone']}` | ₹{c['total_inr']:,.0f} | {a['age_h']}h | T{a['touch']} | **{a['status']}** | {link_md} |")
        lines.append("")
        lines.append("## Exact Message Previews")
        for a in actions:
            c = a["checkout"]
            lines.extend([
                f"### `{c['checkout_id']}` — {c['customer_name']} (Touch {a['touch']} · ₹{c['total_inr']:,.0f})",
                "```text",
                a["msg_text"],
                "```",
                "",
            ])

    with open(QUEUE_MD, "w") as f:
        f.write("\n".join(lines))
    print(f"Saved Queue Report: {QUEUE_MD}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
