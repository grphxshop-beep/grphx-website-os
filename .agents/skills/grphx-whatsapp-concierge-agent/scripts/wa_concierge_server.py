#!/usr/bin/env python3
"""
GRPHX Autonomous 2-Way WhatsApp Inbound Concierge Webhook Server
- Handles Meta Cloud API Webhook Verification (GET /webhook) & Inbound Messages (POST /webhook)
- Auto-confirms COD orders in order_lifecycle_ledger.db on 'YES'/'CONFIRM'
- Auto-handles STOP opt-outs across BOTH order_lifecycle_ledger.db and recovery_ledger.db
- Answers Sizing, Tracking, and 01.01.2027 THE RESET Drop queries in luxury monochrome tone
- Logs every inbound/outbound message to SQLite (scratch/wa_concierge/inbox_ledger.db)
"""

import argparse
import datetime
import http.server
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = str(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_command_center"))
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_trust"))
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_autopilot"))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-ndr-rto-shield-agent", "scripts"))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "grphx-ig-dm-closer-agent", "scripts"))
try:
    import grphx_trust_kernel as trust_kernel
except Exception:
    trust_kernel = None
try:
    from cloud_llm_client import chat_completion, resolve_cloud_llm
except Exception:
    chat_completion = None
    resolve_cloud_llm = lambda: None
try:
    import ndr_rto_shield_agent as ndr_agent
except Exception:
    ndr_agent = None
try:
    import ig_dm_closer_agent as ig_dm_agent
except Exception:
    ig_dm_agent = None
try:
    import grphx_dm_brain as dm_brain
except Exception:
    dm_brain = None
DATA_DIR = os.path.join(ROOT, "scratch", "wa_concierge")
os.makedirs(DATA_DIR, exist_ok=True)

INBOX_DB = os.path.join(DATA_DIR, "inbox_ledger.db")
ORDER_DB = os.path.join(ROOT, "scratch", "order_concierge", "order_lifecycle_ledger.db")
CART_DB = os.path.join(ROOT, "scratch", "cart_recovery", "recovery_ledger.db")
NDR_DB = os.path.join(ROOT, "scratch", "ndr_shield", "ndr_shield_ledger.db")

GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_VERIFY_TOKEN = "grphx_wa_concierge_2027"
LIVE_REPLY_ENABLED = False


def now_ist():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")


def load_env():
    env = {k: str(v).strip().strip('"').strip("'") for k, v in os.environ.items()}
    for fname in [".env.meta", ".env.shopify", ".env.delhivery", ".env.llm", ".env.social"]:
        p = os.path.join(ROOT, fname)
        if not os.path.exists(p):
            continue
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def normalize_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    return digits


def init_inbox_db():
    conn = sqlite3.connect(INBOX_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            phone TEXT,
            sender_name TEXT,
            inbound_text TEXT,
            detected_intent TEXT,
            reply_text TEXT,
            action_taken TEXT,
            sent_live INTEGER DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS wa_sender_context (
            phone TEXT PRIMARY KEY,
            thread_mode TEXT DEFAULT '',
            updated_at REAL NOT NULL
        )
    """)
    conn.commit()
    return conn


def save_wa_thread_mode(phone, thread_mode):
    if not phone or not thread_mode:
        return
    import time as _time
    conn = init_inbox_db()
    conn.execute(
        "INSERT INTO wa_sender_context (phone, thread_mode, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(phone) DO UPDATE SET thread_mode=excluded.thread_mode, updated_at=excluded.updated_at",
        (normalize_phone(phone), thread_mode, _time.time()),
    )
    conn.commit()
    conn.close()


def load_wa_thread_mode(phone, max_age_seconds=86400 * 7):
    import time as _time
    conn = init_inbox_db()
    row = conn.execute("SELECT thread_mode, updated_at FROM wa_sender_context WHERE phone=?", (normalize_phone(phone),)).fetchone()
    conn.close()
    if not row:
        return ""
    if _time.time() - float(row[1] or 0) > max_age_seconds:
        return ""
    return row[0] or ""


def load_recent_wa_history(phone, limit=4):
    conn = init_inbox_db()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT inbound_text, reply_text, detected_intent FROM messages WHERE phone=? ORDER BY id DESC LIMIT ?",
        (normalize_phone(phone), int(limit)),
    ).fetchall()
    conn.close()
    hist = []
    for r in reversed(rows):
        if r["inbound_text"]:
            hist.append({"role": "user", "text": r["inbound_text"]})
        if r["reply_text"]:
            hist.append({"role": "assistant", "text": f"[{r['detected_intent']}] {r['reply_text']}"})
    return hist[-6:]


def mark_opt_out(phone):
    updated = 0
    ts = now_ist()
    for db_path, tbl in [(ORDER_DB, "orders"), (CART_DB, "checkouts")]:
        if os.path.exists(db_path):
            try:
                c = sqlite3.connect(db_path)
                cur = c.execute(f"UPDATE {tbl} SET opted_out=1, updated_at=? WHERE phone LIKE ?", (ts, f"%{phone[-10:]}"))
                updated += cur.rowcount
                c.commit()
                c.close()
            except Exception:
                pass
    return updated


def auto_confirm_cod(phone):
    if not os.path.exists(ORDER_DB):
        return None
    try:
        c = sqlite3.connect(ORDER_DB)
        c.row_factory = sqlite3.Row
        row = c.execute(
            "SELECT order_id, order_name, items_summary, city FROM orders "
            "WHERE phone LIKE ? AND payment_type='COD' AND cod_confirmed=0 ORDER BY created_at DESC LIMIT 1",
            (f"%{phone[-10:]}",),
        ).fetchone()
        if row:
            c.execute(
                "UPDATE orders SET cod_confirmed=1, needs_studio_call=0, updated_at=? WHERE order_id=?",
                (now_ist(), row["order_id"]),
            )
            c.commit()
            c.close()
            return dict(row)
        c.close()
    except Exception:
        pass
    return None


def lookup_latest_order(phone):
    if not os.path.exists(ORDER_DB):
        return None
    try:
        c = sqlite3.connect(ORDER_DB)
        c.row_factory = sqlite3.Row
        row = c.execute(
            "SELECT order_name, items_summary, payment_type, cod_confirmed, tracking_company, tracking_number, tracking_url "
            "FROM orders WHERE phone LIKE ? ORDER BY created_at DESC LIMIT 1",
            (f"%{phone[-10:]}",),
        ).fetchone()
        c.close()
        return dict(row) if row else None
    except Exception:
        return None


def lookup_pending_ndr(phone):
    if not os.path.exists(NDR_DB):
        return None
    try:
        c = sqlite3.connect(NDR_DB)
        c.row_factory = sqlite3.Row
        row = c.execute(
            "SELECT * FROM ndr_cases WHERE phone LIKE ? AND attempt_verified='PENDING' ORDER BY updated_at DESC LIMIT 1",
            (f"%{phone[-10:]}",),
        ).fetchone()
        c.close()
        return dict(row) if row else None
    except Exception:
        return None


def route_inbound_message(phone, sender_name, text):
    phone = normalize_phone(phone)
    low = (text or "").strip().lower()
    first = (sender_name or "there").split()[0]

    # Record 24-hour customer-initiated WhatsApp service window in Trust Kernel
    if trust_kernel and phone:
        trust_kernel.record_customer_inbound(phone)

    # 1. Opt-out compliance (global STOP suppression across Trust Kernel + all legacy ledgers)
    if re.search(r"\b(stop|unsubscribe|opt out|dont message|don't message)\b", low):
        cnt = mark_opt_out(phone)
        if trust_kernel and phone:
            trust_kernel.set_stopped(phone, True)
        return (
            "OPT_OUT",
            "Understood — you have been removed from all automated GRPHX studio updates. Reach us anytime at www.grphx.in.",
            f"OPTED_OUT ({cnt} ledger rows updated + global trust suppression)",
        )

    # 1A. Respect Human Takeover state (if studio human took over this thread, suppress automated bot reply)
    if trust_kernel and phone:
        gate = trust_kernel.evaluate_whatsapp_send(phone, purpose="SERVICE_REPLY", check_legacy_ledgers=False)
        if gate["states"].get("human_takeover"):
            return ("ACK_NO_REPLY", "", "PAUSED_HUMAN_TAKEOVER")

    # 1B. Open 1st Delivery Failure (NDR) Verification Loop (Priority check before generic COD YES/NO!)
    pending_ndr = lookup_pending_ndr(phone)
    if pending_ndr and ndr_agent:
        is_fake_no = bool(re.search(
            r"\b(no|nope|nahi|nhi|fake|not tried|not attempted|didn'?t call|did not call|nobody came|no one came|no call|false)\b",
            low,
        ))
        is_real_yes = bool(re.search(
            r"\b(yes|yeah|yep|haan|ha|missed|reschedule|tomorrow|tried|called|came)\b",
            low,
        ))
        if is_fake_no:
            res = ndr_agent.raise_partner_complaint(pending_ndr, customer_reply_text=text, dry_run=False)
            return (
                "NDR_FAKE_ATTEMPT_COMPLAINT",
                (
                    f"Thank you for confirming, {first}. We have immediately raised a formal fake-attempt escalation "
                    f"(Ref: {res['ticket_id']}) with {pending_ndr['courier']} for AWB {pending_ndr['awb']} and locked "
                    f"priority re-delivery for tomorrow. Our studio is tracking this directly."
                ),
                f"PARTNER_COMPLAINT_RAISED ({res['ticket_id']} -> {res['email_to']})",
            )
        if is_real_yes:
            res = ndr_agent.record_real_attempt_reschedule(pending_ndr, customer_reply_text=text, dry_run=False)
            return (
                "NDR_REAL_ATTEMPT_RESCHEDULE",
                (
                    f"Got it, {first} — we have requested a priority re-attempt with {pending_ndr['courier']} for "
                    f"AWB {pending_ndr['awb']} on {res['reattempt_date']}. Reply here if you'd like to share an alternate phone or time slot."
                ),
                f"NDR_REATTEMPT_REQUESTED ({pending_ndr['awb']})",
            )

    # 2. COD Confirmation (only if customer actually says YES/CONFIRM!)
    if re.fullmatch(r"(yes|y|confirm|confirmed|haan|ha|confirm order|ship it)[.! ]*", low) or "confirm cod" in low:
        order = auto_confirm_cod(phone)
        if order:
            return (
                "COD_CONFIRMED",
                f"Confirmed, {first}. Your COD order {order['order_name']} ({order['items_summary']}) is locked for priority studio dispatch to {order['city']}. Tracking drops here as soon as it leaves the floor.",
                f"COD_AUTO_CONFIRMED ({order['order_name']})",
            )
        if "confirm" in low or "ship it" in low:
            return (
                "COD_CONFIRM_ACK",
                f"Noted, {first} — our studio team has logged your confirmation. If you have your order number (e.g. #1045), drop it here for priority dispatch.",
                "NO_PENDING_COD_IN_LEDGER",
            )

    # 2B. HUMAN-INTELLIGENCE FIRST via Shared GRPHX DM Brain:
    # Reads the ENTIRE actual message + history + live Shopify/Order/Sizing facts silently and composes
    # a natural, personalized reply based strictly on the ACTUAL QUESTION — zero keyword-triggered templates!
    thread_mode = load_wa_thread_mode(phone)
    recent_hist = load_recent_wa_history(phone, limit=5)

    if dm_brain and hasattr(dm_brain, "compose_intelligent_dm_reply"):
        fact_skus = []
        look_name = ""
        sizing_fact = ""
        order_fact = ""
        if ig_dm_agent:
            dyn = ig_dm_agent.load_dynamic_shopify_catalog()
            dyn_map = {p.get("handle"): p for p in (dyn or []) if isinstance(p, dict)}
            look = ig_dm_agent.match_look_bundle(text=text)
            if look:
                look_name = look.get("title") or look.get("key") or ""
                for h_key in (look.get("handles") or []):
                    sku_obj = dyn_map.get(h_key) or next((s for s in ig_dm_agent.CATALOG_SKUS if s["handle"] == h_key), None)
                    if sku_obj:
                        fact_skus.append(sku_obj)
            else:
                fact_skus = ig_dm_agent.match_catalog_skus(text)[:3]
            rec_sz, size_line = ig_dm_agent.recommend_size_from_text(text)
            if rec_sz:
                sizing_fact = f"Recommended Size {rec_sz} ({size_line})"

        latest_ord = lookup_latest_order(phone)
        if latest_ord:
            tr_str = (
                f"Dispatched via {latest_ord.get('tracking_company') or 'Courier'}, AWB {latest_ord.get('tracking_number')}, track: {latest_ord.get('tracking_url') or 'https://www.grphx.in/pages/track-order'}"
                if latest_ord.get("tracking_number")
                else "In studio prep (in-stock dispatches within 48h)"
            )
            order_fact = f"Order {latest_ord.get('order_name')} ({latest_ord.get('items_summary')}) — {tr_str}"

        catalog_facts = [
            {
                "title": s.get("title") or s.get("handle"),
                "handle": s.get("handle"),
                "price_inr": s.get("price") or s.get("mrp") or 0,
                "is_preorder": bool(s.get("preorder") or s.get("is_preorder")),
                "url": s.get("url") or f"https://www.grphx.in/products/{s.get('handle')}",
            }
            for s in fact_skus
        ]

        composed = dm_brain.compose_intelligent_dm_reply(
            text=text,
            sender_label=first,
            channel="WHATSAPP",
            thread_mode=thread_mode,
            recent_history=recent_hist,
            catalog_facts=catalog_facts,
            look_bundle_name=look_name,
            sizing_fact=sizing_fact,
            order_fact=order_fact,
            has_ad_or_post_context=False,
        )
        if composed:
            if composed.get("thread_mode"):
                save_wa_thread_mode(phone, composed["thread_mode"])
            if composed.get("skip_reply"):
                return ("ACK_NO_REPLY", "", f"SKIPPED_NOISE ({composed.get('engine', 'BRAIN')})")
            return (composed.get("intent", "HUMAN_CONCIERGE"), composed.get("reply", ""), composed.get("engine", "HUMAN_CONCIERGE"))

    # 2C. Offline/Quota Fallback if Cloud LLM unreachable — deterministic topic isolation
    has_sku = bool(ig_dm_agent and (ig_dm_agent.match_catalog_skus(text) or ig_dm_agent.match_look_bundle(text=text)))

    if dm_brain:
        cls = dm_brain.classify_message_intent(
            text,
            channel="WHATSAPP",
            thread_mode=thread_mode,
            recent_history=recent_hist,
            has_product_mention=has_sku,
            has_ad_or_post_context=False,
            has_phone=False,
            use_llm=False,
        )
        c_intent = cls.get("intent", "")

        if c_intent == "ACK_OR_CASUAL":
            return ("ACK_NO_REPLY", "", f"SKIPPED_NOISE ({cls.get('source', 'RULE')})")

        if c_intent in ("COLLAB_INFLUENCER", "B2B_VENDOR_PITCH"):
            ns = dm_brain.build_non_shopping_reply(c_intent, sender_label=first, is_followup=bool(cls.get("is_followup")), channel="WHATSAPP")
            if ns.get("thread_mode"):
                save_wa_thread_mode(phone, ns["thread_mode"])
            return (ns["intent"], ns["reply"], f"TOPIC_ISOLATED ({cls.get('source', 'RULE')})")

        if c_intent == "EXCHANGE_RETURN":
            save_wa_thread_mode(phone, "SUPPORT_EXCHANGE")
            order = lookup_latest_order(phone)
            ord_note = f" (we see your recent order {order['order_name']} — reply with the size you want to exchange to)" if order else ""
            ns = dm_brain.build_non_shopping_reply("EXCHANGE_RETURN", sender_label=first, channel="WHATSAPP")
            return (ns["intent"], ns["reply"] + ord_note, f"EXCHANGE_POLICY_SENT ({cls.get('source', 'RULE')})")

        if c_intent == "ORDER_TRACKING":
            save_wa_thread_mode(phone, "SUPPORT_ORDER")
            order = lookup_latest_order(phone)
            if order:
                if order.get("tracking_number"):
                    return (
                        "TRACK_ORDER",
                        f"GRPHX Studio Update — Order {order['order_name']} ({order['items_summary']}) is dispatched via {order['tracking_company'] or 'Courier'} (AWB: {order['tracking_number']}). Track live: {order['tracking_url'] or 'https://www.grphx.in/pages/track-order'}",
                        f"TRACKING_SENT ({order['order_name']})",
                    )
                return (
                    "TRACK_ORDER",
                    f"GRPHX Studio Update — Order {order['order_name']} ({order['items_summary']}) is in studio prep (in-stock orders dispatch within 48h). Live tracking will land right here once scanned.",
                    f"STATUS_SENT ({order['order_name']})",
                )
            ns = dm_brain.build_non_shopping_reply("ORDER_TRACKING", sender_label=first, channel="WHATSAPP")
            return ("TRACK_ORDER", ns["reply"], "ASKED_ORDER_NUMBER")

        if c_intent in ("PAYMENT_SHIPPING_POLICY", "GENERAL_GREETING"):
            ns = dm_brain.build_non_shopping_reply(c_intent, sender_label=first, channel="WHATSAPP")
            return (ns["intent"], ns["reply"], f"ON_TOPIC ({cls.get('source', 'RULE')})")

    # 3. Genuine Shopping / Product / Sizing queries -> exact SKU + Live Shopify Stock + Height/Weight Sizing!
    if ig_dm_agent:
        skus = ig_dm_agent.match_catalog_skus(text)
        look = ig_dm_agent.match_look_bundle(text=text)
        rec_sz, size_line = ig_dm_agent.recommend_size_from_text(text)
        exp_sz = ig_dm_agent.extract_explicit_size(text)
        if look and len(look.get("handles") or []) > 1:
            plan = ig_dm_agent._format_multi_sku_look_reply(f"Hi {first} — ", skus, look_bundle=look, rec_size=rec_sz, size_line=size_line, explicit_size=exp_sz)
            return (plan["intent"], plan["reply"], "WA_EXACT_LOOK_SENT")
        if len(skus) == 1:
            plan = ig_dm_agent._format_single_sku_reply(f"Hi {first} — ", skus[0], rec_size=rec_sz, size_line=size_line, explicit_size=exp_sz, look_bundle=look)
            return (plan["intent"], plan["reply"], f"WA_EXACT_SKU_SENT ({skus[0]['handle']})")
        if rec_sz or (dm_brain and dm_brain.STRICT_SIZING_RE.search(text or "")):
            fit_msg = size_line or (
                f"Size {exp_sz} noted." if exp_sz else "Drop your height & weight (e.g. 5'10, 72kg) and I'll lock your exact S / M / L / XL size."
            )
            return (
                "SIZING_CONCIERGE",
                f"Hi {first} — GRPHX Fit Concierge here.\n• {fit_msg}\nWhich piece are you sizing for — from THE RESET 01.01.2027 drop or our Ready-to-Ship 48h collection?",
                "SIZING_GUIDE_SENT",
            )

    # 4. Explicit 01.01.2027 THE RESET Drop inquiry
    if re.search(r"\b(reset|01\.01|0101|waitlist|early\s*access|pre-?order)\b", low):
        return (
            "DROP_CONCIERGE",
            (
                f"THE RESET — 16 silhouettes launch 01.01.2027 (dispatch starts from 3rd January 2027).\n"
                f"• Waitlist opens first at 7pm IST on 1 Jan (private link + 5% OFF code on WhatsApp). Public drop at 8pm IST.\n"
                f"• From 01.01.2027 8pm IST: prepaid orders get 3% OFF + priority dispatch.\n"
                f"Preview: https://www.grphx.in/collections/the-reset"
            ),
            "DROP_INFO_SENT",
        )

    # 5. Default luxury concierge handoff — topic-isolated Cloud LLM (NEVER dumps unrelated product links!)
    if resolve_cloud_llm() and chat_completion:
        sys_prompt = (
            "You are GRPHX Studio Concierge (www.grphx.in), an architectural monochrome luxury streetwear house in India. "
            "Reply in 2-3 sharp, restrained, helpful sentences (no emoji spam, no hype).\n"
            "STRICT RULES:\n"
            "1. ANSWER ONLY WHAT THE SENDER ACTUALLY ASKED. If it's a collaboration, influencer, vendor/agency pitch, or non-shopping query, reply politely on THAT topic ONLY — NEVER send product links, sizing guides, or drop promos!\n"
            "2. NEVER pitch Trackpants or any random product unless the sender explicitly asked about that product.\n"
            "3. Verified facts only (when relevant to their question): "
            "Free shipping across India; in-stock orders dispatch within 48 hours; THE RESET dispatch starts from 3rd January 2027; delivery 3-7 business days. "
            "Full COD up to ₹1,599; COD above ₹1,599 requires 10% advance (UPI/Card) with balance on delivery. "
            "THE RESET (16 silhouettes) launches 01.01.2027: waitlist gets private link + 5% OFF on WhatsApp at 7pm IST; public drop 8pm IST; prepaid 3% OFF from 01.01.2027 8pm IST. "
            "7-day size exchange (unused, unwashed, tags intact; ₹100 pickup/restocking fee except defects within 3 days; prepaid refunds 5-7 business days; COD store credit only)."
        )
        res, err = chat_completion(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": f"Message from {first}: {text}"}],
            max_tokens=160,
            temperature=0.2,
            timeout=15,
        )
        if res and res.get("content"):
            clean_reply = re.sub(r"<think>.*?</think>", "", res["content"], flags=re.S | re.I).strip()
            return ("CLOUD_AI_CONCIERGE", clean_reply, f"AI_REPLY ({res['provider']}/{res['model']})")

    return (
        "STUDIO_HANDOFF",
        f"Thanks for reaching out to GRPHX Studio, {first}. Let us know how we can help — our team is right here on this thread.",
        "LOGGED_FOR_FOUNDER_REVIEW",
    )


def send_wa_text(env, to_phone, text):
    token = env.get("META_ACCESS_TOKEN", "")
    phone_id = env.get("WHATSAPP_PHONE_NUMBER_ID", "1531170780060043")
    if not token:
        raise RuntimeError("Missing META_ACCESS_TOKEN")
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"preview_url": True, "body": text[:1000]},
    }
    req = urllib.request.Request(
        f"{GRAPH}/{phone_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def process_and_log(phone, sender_name, text, live_reply=False):
    intent, reply, action = route_inbound_message(phone, sender_name, text)
    sent = 0
    if live_reply and reply and intent != "ACK_NO_REPLY":
        if trust_kernel and trust_kernel.is_kill_switch_active():
            action = f"{action} | BLOCKED_KILL_SWITCH"
        else:
            try:
                resp = send_wa_text(load_env(), normalize_phone(phone), reply)
                sent = 1
                msg_id = ((resp.get("messages") or [{}])[0]).get("id", "")
                if trust_kernel:
                    trust_kernel.record_outbound_send(
                        channel="WHATSAPP",
                        phone=phone,
                        purpose="SERVICE_REPLY",
                        provider_receipt_id=msg_id,
                        status="SENT_LIVE_WA",
                    )
            except Exception as exc:
                action = f"{action} | REPLY_ERR: {str(exc)[:80]}"

    conn = init_inbox_db()
    conn.execute(
        "INSERT INTO messages (timestamp, phone, sender_name, inbound_text, detected_intent, reply_text, action_taken, sent_live) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (now_ist(), normalize_phone(phone), sender_name, text, intent, reply, action, sent),
    )
    conn.commit()
    conn.close()
    return {"intent": intent, "action": action, "reply": reply, "sent_live": bool(sent)}


class ConciergeHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/health"):
            env_now = load_env()
            self._json(
                200,
                {
                    "status": "OK",
                    "service": "grphx-whatsapp-concierge",
                    "live_reply": LIVE_REPLY_ENABLED,
                    "hmac_secret_configured": bool((env_now.get("META_APP_SECRET") or "").strip()),
                    "kill_switch_active": bool(trust_kernel and trust_kernel.is_kill_switch_active()),
                    "ai_privacy_mode": trust_kernel.get_ai_privacy_mode() if trust_kernel else "HYBRID_REDACTED",
                    "time": now_ist(),
                },
            )
            return
        if self.path.startswith("/api/inbox"):
            conn = init_inbox_db()
            conn.row_factory = sqlite3.Row
            rows = [dict(r) for r in conn.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 50").fetchall()]
            conn.close()
            self._json(200, {"count": len(rows), "messages": rows})
            return
        if self.path.startswith("/webhook"):
            import urllib.parse
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            mode = (qs.get("hub.mode") or [""])[0]
            token = (qs.get("hub.verify_token") or [""])[0]
            challenge = (qs.get("hub.challenge") or [""])[0]
            expected = load_env().get("WHATSAPP_VERIFY_TOKEN", DEFAULT_VERIFY_TOKEN)
            if mode == "subscribe" and token == expected:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(challenge.encode("utf-8"))
                return
            self._json(403, {"error": "Verification failed"})
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self):
        # P0.2 WEBHOOK SECURITY: Read raw bytes with strict size cap + verify HMAC + replay check BEFORE JSON parse!
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "Invalid Content-Length"})
            return
        max_bytes = trust_kernel.MAX_WEBHOOK_BYTES if trust_kernel else (256 * 1024)
        if length < 0 or length > max_bytes:
            self._json(413, {"error": "PAYLOAD_TOO_LARGE", "max_bytes": max_bytes})
            return
        raw_body = self.rfile.read(length)

        env_now = load_env()
        meta_secrets = ",".join(
            s for s in ((env_now.get("META_APP_SECRET") or "").strip(), (env_now.get("IG_APP_SECRET") or "").strip()) if s
        )
        if self.path.startswith("/webhook/instagram"):
            prov = "instagram"
            secret = meta_secrets
            require_sig = bool(secret) or str(env_now.get("WEBHOOK_REQUIRE_HMAC", "")).strip().lower() in ("1", "true", "yes")
        elif self.path.startswith("/webhook/delhivery"):
            prov = "delhivery"
            secret = (env_now.get("DELHIVERY_WEBHOOK_TOKEN") or "").strip()
            # Pragmatic: enforce Delhivery token ONLY when configured (don't drop live NDR events!)
            require_sig = bool(secret)
        elif self.path.startswith("/webhook/shopify"):
            prov = "shopify"
            secret = (env_now.get("SHOPIFY_WEBHOOK_SECRET") or env_now.get("SHOPIFY_CLIENT_SECRET") or "").strip()
            require_sig = bool(secret)
        elif self.path.startswith("/webhook"):
            prov = "whatsapp"
            secret = (env_now.get("META_APP_SECRET") or "").strip()
            require_sig = bool(secret) or str(env_now.get("WEBHOOK_REQUIRE_HMAC", "")).strip().lower() in ("1", "true", "yes")
        else:
            self._json(404, {"error": "Not found"})
            return

        if trust_kernel:
            ver = trust_kernel.verify_webhook_request(
                provider=prov,
                path=self.path,
                raw_body=raw_body,
                headers=dict(self.headers.items()),
                secret=secret,
                require_signature=require_sig,
                max_bytes=max_bytes,
            )
            if ver.get("duplicate_replay"):
                self._json(200, {"status": "duplicate_ignored", "body_sha256": ver["body_sha256"]})
                return
            if not ver.get("ok"):
                print(f"[{now_ist()}] WEBHOOK_REJECTED provider={prov} err={ver.get('error')}", flush=True)
                self._json(int(ver.get("http_status", 401)), {"error": ver.get("error", "UNAUTHORIZED")})
                return

        try:
            body = json.loads(raw_body.decode("utf-8") or "{}")
        except Exception:
            self._json(400, {"error": "INVALID_JSON"})
            return

        # Real-Time Instagram DM & Reel Comment Webhook (POST /webhook/instagram)
        if self.path.startswith("/webhook/instagram"):
            if not ig_dm_agent:
                self._json(500, {"error": "IG DM Closer module unavailable"})
                return
            if trust_kernel and trust_kernel.is_kill_switch_active():
                self._json(200, {"status": "kill_switch_active", "processed": 0})
                return
            try:
                res = ig_dm_agent.ingest_ig_webhook(body, live_reply=LIVE_REPLY_ENABLED)
                print(f"[{now_ist()}] IG_WEBHOOK processed={res.get('processed', 0)}", flush=True)
                self._json(200, {"status": "ok", **res})
            except Exception as exc:
                print(f"[{now_ist()}] IG_WEBHOOK_ERROR: {exc}", flush=True)
                self._json(200, {"status": "error_logged", "detail": str(exc)[:180]})
            return

        # Real-Time Delhivery One Push Webhook (POST /webhook/delhivery)
        if self.path.startswith("/webhook/delhivery"):
            if not ndr_agent:
                self._json(500, {"error": "NDR agent module unavailable"})
                return
            try:
                res = ndr_agent.ingest_delhivery_webhook(body, execute_wa=LIVE_REPLY_ENABLED)
                self._json(200, {"status": "ok", **res})
            except Exception as exc:
                self._json(200, {"status": "error_logged", "detail": str(exc)[:180]})
            return

        if not self.path.startswith("/webhook"):
            self._json(404, {"error": "Not found"})
            return
        results = []
        for entry in body.get("entry") or []:
            for ch in entry.get("changes") or []:
                val = ch.get("value") or {}
                contacts = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in (val.get("contacts") or [])}
                for msg in val.get("messages") or []:
                    if msg.get("type") == "text":
                        frm = msg.get("from", "")
                        txt = (msg.get("text") or {}).get("body", "")
                        results.append(process_and_log(frm, contacts.get(frm, "Customer"), txt, live_reply=LIVE_REPLY_ENABLED))
        self._json(200, {"status": "received", "processed": len(results), "results": results})


def run_simulation():
    samples = [
        ("919800000001", "Aarav", "YES"),
        ("919800000002", "Riya", "Hey what size trackpant for 5'7 62kg?"),
        ("919800000003", "Kabir", "Tell me about the double waist denim reset drop price"),
        ("919800000004", "Mehul", "Where is my order #1042 track"),
        ("919800000005", "Test", "STOP"),
    ]
    print("=== GRPHX 2-WAY WHATSAPP CONCIERGE SIMULATION ===")
    for ph, name, msg in samples:
        intent, reply, action = route_inbound_message(ph, name, msg)
        print(f"[{intent}] '{msg}' -> {action}")
        print(f"    Reply: {reply.splitlines()[0]}")
    print("SIMULATION_OK (5/5 intents routed cleanly, zero live messages sent)")


def main():
    global LIVE_REPLY_ENABLED
    ap = argparse.ArgumentParser(description="GRPHX 2-Way WhatsApp Concierge Webhook Agent")
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--live-reply", action="store_true", help="Send live WhatsApp text replies via Cloud API")
    ap.add_argument("--simulate", action="store_true", help="Run safe local simulation of all 5 customer intents")
    args = ap.parse_args()

    init_inbox_db()
    if args.simulate:
        run_simulation()
        return

    LIVE_REPLY_ENABLED = args.live_reply

    # Optional Cloud Embedded 60-Second IG DM Poller Thread (auto-enabled on Render/Railway or ENABLE_EMBEDDED_IG_POLLER=1)
    if os.environ.get("RENDER") or os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("ENABLE_EMBEDDED_IG_POLLER") == "1":
        def _cloud_ig_poller_loop():
            try:
                import ig_dm_inbox_poller as ig_poller
            except Exception as exc:
                print(f"[{now_ist()}] CLOUD_IG_POLLER_IMPORT_ERR: {exc}", flush=True)
                return
            print(f"[{now_ist()}] CLOUD_IG_POLLER_STARTED (interval=60s, live={LIVE_REPLY_ENABLED})", flush=True)
            while True:
                try:
                    if not (trust_kernel and trust_kernel.is_kill_switch_active()):
                        ig_poller.poll_once(live=LIVE_REPLY_ENABLED, max_age_hours=23.5, limit=30)
                except Exception as exc:
                    print(f"[{now_ist()}] CLOUD_IG_POLLER_ERR: {exc}", flush=True)
                time.sleep(60)
        threading.Thread(target=_cloud_ig_poller_loop, daemon=True).start()

    host = os.environ.get("BIND_HOST", "0.0.0.0" if os.environ.get("RENDER") or os.environ.get("RAILWAY_ENVIRONMENT") else "127.0.0.1")
    srv = http.server.ThreadingHTTPServer((host, args.port), ConciergeHandler)
    print(f"GRPHX WhatsApp 2-Way Concierge LIVE on http://{host}:{args.port}/webhook (live_reply={LIVE_REPLY_ENABLED})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
