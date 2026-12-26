#!/usr/bin/env python3
"""
GRPHX™ Layer-A Trust Kernel (`grphx_trust_kernel.py`)
======================================================
Single authoritative SQLite Trust Store (`scratch/grphx_trust/trust_ledger.db`) implementing:
  - Global Kill Switch (`GRPHX_KILL_SWITCH=1` or `scratch/grphx_trust/KILL_SWITCH`)
  - P0.1: Single-Use, Expiring, Payload-Hashed Founder Approval Ledger
  - P0.2: Raw-Body Size Cap + Constant-Time HMAC-SHA256 Webhook Verification + Replay Ledger
  - P0.3: PII Redaction + Cloud Egress Audit Log + `LOCAL_ONLY` Hard Block
  - P0.4: Full 9-State WhatsApp Consent, 24h Window, Suppression & Human-Takeover State Machine
"""

import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from grphx_policy_registry import is_quiet_hours, load_policy

WORKSPACE = Path(__file__).resolve().parents[2]
TRUST_DIR = WORKSPACE / "scratch" / "grphx_trust"
TRUST_DIR.mkdir(parents=True, exist_ok=True)
TRUST_DB_PATH = TRUST_DIR / "trust_ledger.db"
KILL_SWITCH_FILE = TRUST_DIR / "KILL_SWITCH"
SCHEMA_VERSION = "v4.0.0"
IST = ZoneInfo("Asia/Kolkata")
MAX_WEBHOOK_BYTES = 256 * 1024  # 256 KB hard cap before JSON parse


def _now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _now_utc_epoch() -> float:
    return time.time()


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    return digits


def is_kill_switch_active() -> bool:
    if str(os.environ.get("GRPHX_KILL_SWITCH", "")).strip().lower() in ("1", "true", "yes", "on"):
        return True
    return KILL_SWITCH_FILE.exists()


def init_trust_db(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or TRUST_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS approval_tickets (
            ticket_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            expires_epoch REAL NOT NULL,
            action_type TEXT NOT NULL,
            target_summary TEXT NOT NULL,
            payload_preview TEXT NOT NULL,
            payload_sha256 TEXT NOT NULL,
            reason TEXT NOT NULL,
            estimated_impact TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'PENDING_FOUNDER_APPROVAL',
            approved_by TEXT DEFAULT '',
            consumed_at TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS webhook_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            received_at TEXT NOT NULL,
            received_epoch REAL NOT NULL,
            provider TEXT NOT NULL,
            path TEXT NOT NULL,
            body_sha256 TEXT NOT NULL UNIQUE,
            size_bytes INTEGER NOT NULL,
            sig_status TEXT NOT NULL,
            accepted INTEGER NOT NULL,
            detail TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS customer_consent (
            phone TEXT PRIMARY KEY,
            marketing_opt_in INTEGER NOT NULL DEFAULT 0,
            order_update_allowed INTEGER NOT NULL DEFAULT 1,
            stopped INTEGER NOT NULL DEFAULT 0,
            human_takeover INTEGER NOT NULL DEFAULT 0,
            last_customer_inbound_epoch REAL DEFAULT 0,
            consent_source TEXT DEFAULT '',
            policy_version TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS outbox_receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sent_at TEXT NOT NULL,
            sent_epoch REAL NOT NULL,
            channel TEXT NOT NULL,
            phone TEXT NOT NULL,
            purpose TEXT NOT NULL,
            ref_id TEXT DEFAULT '',
            template_name TEXT DEFAULT '',
            policy_version TEXT DEFAULT '',
            approval_ticket_id TEXT DEFAULT '',
            provider_receipt_id TEXT DEFAULT '',
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS cloud_egress_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_ist TEXT NOT NULL,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            privacy_mode TEXT NOT NULL,
            redacted_items INTEGER NOT NULL DEFAULT 0,
            allowed INTEGER NOT NULL,
            reason TEXT DEFAULT ''
        );
        """
    )
    con.execute("INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
    con.commit()
    return con


# ==============================================================================
# P0.1 — Single-Use, Expiring, Payload-Hashed Founder Approval Ledger
# ==============================================================================

def create_approval_ticket(
    action_type: str,
    target_summary: str,
    payload_preview: str,
    reason: str,
    estimated_impact: str = "",
    ttl_seconds: int = 1800,
    db_path: Path | None = None,
) -> dict:
    con = init_trust_db(db_path)
    tid = f"GRPHX-APR-{uuid.uuid4().hex[:8].upper()}"
    atype = (action_type or "OTHER").strip().upper()
    canonical_payload = json.dumps(
        {"action_type": atype, "target_summary": target_summary, "payload_preview": payload_preview},
        sort_keys=True,
        ensure_ascii=False,
    )
    p_hash = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
    now_s = _now_ist()
    exp_ep = _now_utc_epoch() + max(60, int(ttl_seconds))
    con.execute(
        """
        INSERT INTO approval_tickets
        (ticket_id, created_at, expires_epoch, action_type, target_summary, payload_preview, payload_sha256, reason, estimated_impact, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_FOUNDER_APPROVAL')
        """,
        (tid, now_s, exp_ep, atype, target_summary, payload_preview, p_hash, reason, estimated_impact),
    )
    con.commit()
    con.close()
    return {
        "ticket_id": tid,
        "created_at": now_s,
        "expires_in_seconds": int(ttl_seconds),
        "status": "PENDING_FOUNDER_APPROVAL",
        "executed_live": False,
        "single_use": True,
        "action_type": atype,
        "target_summary": target_summary,
        "payload_preview": payload_preview,
        "payload_sha256": p_hash,
        "reason": reason,
        "estimated_impact": estimated_impact,
    }


def consume_approval_ticket(
    ticket_id: str,
    approved_by: str,
    expected_payload_sha256: str = "",
    db_path: Path | None = None,
) -> dict:
    """Strictly single-use, non-reusable, expiry-checked approval consumption."""
    if not approved_by or not str(approved_by).strip():
        return {"ok": False, "error": "APPROVER_IDENTITY_REQUIRED"}
    con = init_trust_db(db_path)
    try:
        row = con.execute("SELECT * FROM approval_tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
        if not row:
            return {"ok": False, "error": "APPROVAL_TICKET_NOT_FOUND"}
        if row["status"] == "CONSUMED" or row["consumed_at"]:
            return {"ok": False, "error": "APPROVAL_TICKET_ALREADY_CONSUMED"}
        if _now_utc_epoch() > float(row["expires_epoch"]):
            con.execute("UPDATE approval_tickets SET status='EXPIRED' WHERE ticket_id=?", (ticket_id,))
            con.commit()
            return {"ok": False, "error": "APPROVAL_TICKET_EXPIRED"}
        if expected_payload_sha256 and expected_payload_sha256 != row["payload_sha256"]:
            return {"ok": False, "error": "APPROVAL_PAYLOAD_MISMATCH"}

        now_s = _now_ist()
        cur = con.execute(
            """
            UPDATE approval_tickets
            SET status='CONSUMED', approved_by=?, consumed_at=?
            WHERE ticket_id=? AND status='PENDING_FOUNDER_APPROVAL' AND consumed_at=''
            """,
            (approved_by.strip(), now_s, ticket_id),
        )
        con.commit()
        if cur.rowcount != 1:
            return {"ok": False, "error": "APPROVAL_TICKET_ALREADY_CONSUMED"}
        return {"ok": True, "ticket_id": ticket_id, "approved_by": approved_by.strip(), "consumed_at": now_s}
    finally:
        con.close()


# ==============================================================================
# P0.2 — Raw-Body Webhook Security: Size Cap + HMAC-SHA256 + Replay Protection
# ==============================================================================

def verify_webhook_request(
    provider: str,
    path: str,
    raw_body: bytes,
    headers: dict,
    secret: str = "",
    require_signature: bool = True,
    max_bytes: int = MAX_WEBHOOK_BYTES,
    db_path: Path | None = None,
) -> dict:
    """
    Must be executed on RAW request bytes BEFORE json.loads()!
    Order:
      1. Request size check (<= 256 KB)
      2. Provider-specific constant-time HMAC-SHA256 verification
      3. Replay protection via unique body_sha256 commit in SQLite
    """
    prov = (provider or "unknown").strip().lower()
    raw = raw_body or b""
    size_bytes = len(raw)
    body_sha = hashlib.sha256(f"{prov}:".encode("utf-8") + raw).hexdigest()
    hdrs = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    con = init_trust_db(db_path)

    def _record(sig_status: str, accepted: int, detail: str = "") -> None:
        try:
            con.execute(
                """
                INSERT INTO webhook_events
                (received_at, received_epoch, provider, path, body_sha256, size_bytes, sig_status, accepted, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (_now_ist(), _now_utc_epoch(), prov, path, body_sha if accepted else f"rej:{uuid.uuid4().hex[:10]}:{body_sha[:16]}", size_bytes, sig_status, accepted, detail[:200]),
            )
            con.commit()
        except sqlite3.IntegrityError:
            pass

    try:
        # 1. Size cap BEFORE parsing
        if size_bytes > max_bytes:
            _record("PAYLOAD_TOO_LARGE", 0, f"{size_bytes} > {max_bytes}")
            return {"ok": False, "http_status": 413, "error": "PAYLOAD_TOO_LARGE", "body_sha256": body_sha}

        # 2. Provider HMAC / Token verification on RAW bytes
        # Supports single secret string OR comma-separated secrets (e.g. META_APP_SECRET + IG_APP_SECRET)
        sec_list = [s.strip() for s in str(secret or "").split(",") if s.strip()]
        if prov in ("meta", "whatsapp", "instagram"):
            sig_hdr = hdrs.get("x-hub-signature-256", "").strip()
            if sec_list:
                if not sig_hdr.startswith("sha256="):
                    _record("MISSING_SIGNATURE", 0, "X-Hub-Signature-256 missing")
                    return {"ok": False, "http_status": 401, "error": "MISSING_SIGNATURE", "body_sha256": body_sha}
                matched = any(
                    hmac.compare_digest(sig_hdr, "sha256=" + hmac.new(s.encode("utf-8"), raw, hashlib.sha256).hexdigest())
                    for s in sec_list
                )
                if not matched:
                    _record("INVALID_HMAC", 0, "Meta X-Hub-Signature-256 mismatch")
                    return {"ok": False, "http_status": 401, "error": "INVALID_SIGNATURE", "body_sha256": body_sha}
                sig_status = "HMAC_VERIFIED"
            elif require_signature:
                _record("SECRET_UNCONFIGURED_DENIED", 0, "META_APP_SECRET required but unset")
                return {"ok": False, "http_status": 401, "error": "WEBHOOK_SECRET_UNCONFIGURED", "body_sha256": body_sha}
            else:
                sig_status = "UNVERIFIED_SECRET_UNSET"

        elif prov == "shopify":
            sig_hdr = hdrs.get("x-shopify-hmac-sha256", "").strip()
            if sec_list:
                if not sig_hdr:
                    _record("MISSING_SIGNATURE", 0, "X-Shopify-Hmac-Sha256 missing")
                    return {"ok": False, "http_status": 401, "error": "MISSING_SIGNATURE", "body_sha256": body_sha}
                matched = any(
                    hmac.compare_digest(sig_hdr, base64.b64encode(hmac.new(s.encode("utf-8"), raw, hashlib.sha256).digest()).decode("utf-8"))
                    for s in sec_list
                )
                if not matched:
                    _record("INVALID_HMAC", 0, "Shopify X-Shopify-Hmac-Sha256 mismatch")
                    return {"ok": False, "http_status": 401, "error": "INVALID_SIGNATURE", "body_sha256": body_sha}
                sig_status = "HMAC_VERIFIED"
            elif require_signature:
                _record("SECRET_UNCONFIGURED_DENIED", 0, "SHOPIFY_WEBHOOK_SECRET required but unset")
                return {"ok": False, "http_status": 401, "error": "WEBHOOK_SECRET_UNCONFIGURED", "body_sha256": body_sha}
            else:
                sig_status = "UNVERIFIED_SECRET_UNSET"

        elif prov == "delhivery":
            tok_hdr = hdrs.get("x-delhivery-token", "").strip() or hdrs.get("authorization", "").strip()
            if sec_list:
                tok_val = tok_hdr.replace("Bearer ", "").strip()
                if not tok_val or not any(hmac.compare_digest(tok_val, s) for s in sec_list):
                    _record("INVALID_TOKEN", 0, "Delhivery webhook token mismatch")
                    return {"ok": False, "http_status": 401, "error": "INVALID_SIGNATURE", "body_sha256": body_sha}
                sig_status = "TOKEN_VERIFIED"
            elif require_signature:
                _record("SECRET_UNCONFIGURED_DENIED", 0, "DELHIVERY_WEBHOOK_TOKEN required but unset")
                return {"ok": False, "http_status": 401, "error": "WEBHOOK_SECRET_UNCONFIGURED", "body_sha256": body_sha}
            else:
                sig_status = "UNVERIFIED_SECRET_UNSET"
        else:
            sig_status = "UNSPECIFIED_PROVIDER"

        # 3. Replay / Idempotency check BEFORE JSON parse
        existing = con.execute("SELECT id, received_at FROM webhook_events WHERE body_sha256 = ? AND accepted = 1", (body_sha,)).fetchone()
        if existing:
            return {
                "ok": False,
                "http_status": 200,
                "duplicate_replay": True,
                "error": "DUPLICATE_REPLAY",
                "original_received_at": existing["received_at"],
                "body_sha256": body_sha,
            }

        _record(sig_status, 1, "accepted")
        return {"ok": True, "http_status": 200, "sig_status": sig_status, "duplicate_replay": False, "body_sha256": body_sha}
    finally:
        con.close()


# ==============================================================================
# P0.3 — PII Redaction + Cloud Egress Audit + LOCAL_ONLY Hard Block
# ==============================================================================

_EMAIL_RE = re.compile(r"\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b", re.I)
_IN_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9](?:[\s\-]?\d){9}(?!\d)")
_PIN_RE = re.compile(r"\b(?:pin\s*(?:code)?\s*[:\-]?\s*)[1-9]\d{5}\b", re.I)


def get_ai_privacy_mode() -> str:
    """
    Returns:
      - 'LOCAL_ONLY': hard-blocks ALL cloud LLM egress (zero cloud fallback on timeout!)
      - 'HYBRID_REDACTED' (default founder-approved mode): redacts PII + logs every cloud call
    """
    mode = (os.environ.get("GRPHX_AI_PRIVACY_MODE") or "HYBRID_REDACTED").strip().upper()
    return "LOCAL_ONLY" if mode in ("LOCAL_ONLY", "LOCAL", "STRICT_LOCAL") else "HYBRID_REDACTED"


def redact_pii_for_cloud(text: str, preserve_public_brand_contacts: bool = True) -> tuple[str, int]:
    """
    Redacts customer phone numbers, personal emails, and postal PINs before cloud LLM egress.
    Preserves GRPHX's own public contact email (`grphx.shop@gmail.com`) and studio support number if requested.
    """
    if not text:
        return "", 0
    count = 0
    out = str(text)
    public_emails = {"grphx.shop@gmail.com", "contact@grphx.in"}
    public_phones = {"7836972877", "9599222877"}

    def _sub_email(m):
        nonlocal count
        val = m.group(0)
        if preserve_public_brand_contacts and val.lower() in public_emails:
            return val
        count += 1
        return "[EMAIL_REDACTED]"

    def _sub_phone(m):
        nonlocal count
        val = m.group(0)
        digits = re.sub(r"\D", "", val)[-10:]
        if preserve_public_brand_contacts and digits in public_phones:
            return val
        count += 1
        return "[PHONE_REDACTED]"

    def _sub_pin(m):
        nonlocal count
        count += 1
        return "PIN [PIN_REDACTED]"

    out = _EMAIL_RE.sub(_sub_email, out)
    out = _IN_PHONE_RE.sub(_sub_phone, out)
    out = _PIN_RE.sub(_sub_pin, out)
    return out, count


def log_cloud_egress(
    provider: str,
    model: str,
    privacy_mode: str,
    redacted_items: int,
    allowed: bool,
    reason: str = "",
    db_path: Path | None = None,
) -> None:
    try:
        con = init_trust_db(db_path)
        con.execute(
            """
            INSERT INTO cloud_egress_audit (ts_ist, provider, model, privacy_mode, redacted_items, allowed, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (_now_ist(), provider, model, privacy_mode, int(redacted_items), 1 if allowed else 0, reason[:180]),
        )
        con.commit()
        con.close()
    except Exception:
        pass


# ==============================================================================
# P0.4 — 9-State WhatsApp Consent, 24-Hour Window, Suppression & Takeover Engine
# ==============================================================================

def _is_stopped_in_legacy_ledgers(phone_norm: str) -> bool:
    """Cross-check legacy SQLite ledgers so a STOP recorded anywhere suppresses everywhere."""
    checks = [
        (WORKSPACE / "scratch" / "vip_drop_blast" / "vip_drop_ledger.db", "SELECT 1 FROM vip_contacts WHERE replace(phone,'+','')=? AND opted_out=1 LIMIT 1"),
        (WORKSPACE / "scratch" / "order_concierge" / "order_lifecycle_ledger.db", "SELECT 1 FROM orders WHERE replace(phone,'+','')=? AND opted_out=1 LIMIT 1"),
        (WORKSPACE / "scratch" / "cart_recovery" / "recovery_ledger.db", "SELECT 1 FROM checkouts WHERE replace(phone,'+','')=? AND opted_out=1 LIMIT 1"),
    ]
    for dbp, q in checks:
        if not dbp.exists():
            continue
        try:
            c = sqlite3.connect(str(dbp))
            r = c.execute(q, (phone_norm,)).fetchone()
            c.close()
            if r:
                return True
        except Exception:
            continue
    return False


def record_customer_inbound(phone: str, db_path: Path | None = None) -> dict:
    """Opens/refreshes WhatsApp 24-hour customer-initiated service window."""
    ph = normalize_phone(phone)
    pol = load_policy()
    con = init_trust_db(db_path)
    now_s = _now_ist()
    now_ep = _now_utc_epoch()
    con.execute(
        """
        INSERT INTO customer_consent (phone, last_customer_inbound_epoch, policy_version, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET last_customer_inbound_epoch=excluded.last_customer_inbound_epoch, updated_at=excluded.updated_at
        """,
        (ph, now_ep, pol["policy_version"], now_s),
    )
    con.commit()
    con.close()
    return {"phone": ph, "customer_initiated_window_open": True, "updated_at": now_s}


def set_marketing_opt_in(phone: str, opt_in: bool = True, source: str = "explicit_opt_in", db_path: Path | None = None) -> dict:
    ph = normalize_phone(phone)
    pol = load_policy()
    con = init_trust_db(db_path)
    now_s = _now_ist()
    con.execute(
        """
        INSERT INTO customer_consent (phone, marketing_opt_in, consent_source, policy_version, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET marketing_opt_in=excluded.marketing_opt_in, consent_source=excluded.consent_source, policy_version=excluded.policy_version, updated_at=excluded.updated_at
        """,
        (ph, 1 if opt_in else 0, source, pol["policy_version"], now_s),
    )
    con.commit()
    con.close()
    return {"phone": ph, "marketing_opt_in": bool(opt_in), "source": source}


def set_stopped(phone: str, stopped: bool = True, db_path: Path | None = None) -> dict:
    ph = normalize_phone(phone)
    pol = load_policy()
    con = init_trust_db(db_path)
    now_s = _now_ist()
    con.execute(
        """
        INSERT INTO customer_consent (phone, marketing_opt_in, stopped, policy_version, updated_at)
        VALUES (?, 0, ?, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET stopped=excluded.stopped, marketing_opt_in=CASE WHEN excluded.stopped=1 THEN 0 ELSE marketing_opt_in END, updated_at=excluded.updated_at
        """,
        (ph, 1 if stopped else 0, pol["policy_version"], now_s),
    )
    con.commit()
    con.close()
    return {"phone": ph, "stopped": bool(stopped)}


def set_human_takeover(phone: str, active: bool = True, db_path: Path | None = None) -> dict:
    ph = normalize_phone(phone)
    pol = load_policy()
    con = init_trust_db(db_path)
    now_s = _now_ist()
    con.execute(
        """
        INSERT INTO customer_consent (phone, human_takeover, policy_version, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET human_takeover=excluded.human_takeover, updated_at=excluded.updated_at
        """,
        (ph, 1 if active else 0, pol["policy_version"], now_s),
    )
    con.commit()
    con.close()
    return {"phone": ph, "human_takeover": bool(active)}


def record_outbound_send(
    channel: str,
    phone: str,
    purpose: str,
    ref_id: str = "",
    template_name: str = "",
    approval_ticket_id: str = "",
    provider_receipt_id: str = "",
    status: str = "SENT",
    db_path: Path | None = None,
) -> None:
    ph = normalize_phone(phone)
    pol = load_policy()
    con = init_trust_db(db_path)
    con.execute(
        """
        INSERT INTO outbox_receipts
        (sent_at, sent_epoch, channel, phone, purpose, ref_id, template_name, policy_version, approval_ticket_id, provider_receipt_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (_now_ist(), _now_utc_epoch(), channel, ph, purpose, ref_id, template_name, pol["policy_version"], approval_ticket_id, provider_receipt_id, status),
    )
    con.commit()
    con.close()


def evaluate_whatsapp_send(
    phone: str,
    purpose: str = "CART_RECOVERY",
    checkout_id: str = "",
    already_purchased: bool = False,
    template_approved: bool = True,
    ignore_quiet_hours: bool = False,
    now_dt: datetime | None = None,
    check_legacy_ledgers: bool = True,
    db_path: Path | None = None,
) -> dict:
    """
    Full 9-State WhatsApp Consent & Delivery Gate:
      States returned:
        - customer_initiated_window_open
        - customer_initiated_window_closed
        - marketing_opt_in
        - order_update_allowed
        - cart_recovery_allowed
        - stopped
        - human_takeover
        - template_required
        - send_blocked
    Purposes: 'SERVICE_REPLY', 'ORDER_UPDATE', 'CART_RECOVERY', 'MARKETING_BROADCAST'
    """
    ph = normalize_phone(phone)
    pol = load_policy()
    mg = pol["messaging_governance"]
    purp = (purpose or "CART_RECOVERY").strip().upper()
    con = init_trust_db(db_path)

    try:
        row = con.execute("SELECT * FROM customer_consent WHERE phone = ?", (ph,)).fetchone()
        marketing_opt_in = bool(row["marketing_opt_in"]) if row else False
        order_update_allowed = bool(row["order_update_allowed"]) if row else True
        stopped = bool(row["stopped"]) if row else False
        if not stopped and check_legacy_ledgers and ph:
            stopped = _is_stopped_in_legacy_ledgers(ph)
        human_takeover = bool(row["human_takeover"]) if row else False
        last_in = float(row["last_customer_inbound_epoch"] or 0.0) if row else 0.0

        win_sec = int(mg.get("wa_service_window_hours", 24)) * 3600
        window_open = (last_in > 0) and ((_now_utc_epoch() - last_in) <= win_sec)
        window_closed = not window_open
        template_required = window_closed or (purp in ("CART_RECOVERY", "MARKETING_BROADCAST"))

        # Check per-checkout reminder cap (max 1!) and 7-day marketing contact limit
        checkout_sent_count = 0
        if checkout_id:
            checkout_sent_count = con.execute(
                "SELECT COUNT(*) FROM outbox_receipts WHERE phone=? AND purpose='CART_RECOVERY' AND ref_id=? AND status LIKE 'SENT%'",
                (ph, str(checkout_id)),
            ).fetchone()[0]

        week_ago = _now_utc_epoch() - (7 * 86400)
        mkt_7d_count = con.execute(
            "SELECT COUNT(*) FROM outbox_receipts WHERE phone=? AND purpose IN ('CART_RECOVERY','MARKETING_BROADCAST') AND sent_epoch>=? AND status LIKE 'SENT%'",
            (ph, week_ago),
        ).fetchone()[0]

        max_cart = int(mg.get("max_cart_reminders_per_checkout", 1))
        max_7d = int(mg.get("max_proactive_marketing_msgs_per_7d", 2))
        quiet = is_quiet_hours(now_dt=now_dt) and not ignore_quiet_hours

        reasons = []
        if is_kill_switch_active():
            reasons.append("KILL_SWITCH_ACTIVE")
        if not ph:
            reasons.append("MISSING_PHONE")
        if stopped:
            reasons.append("STOPPED_OPT_OUT")
        if human_takeover and purp != "ORDER_UPDATE":
            reasons.append("HUMAN_TAKEOVER_ACTIVE")
        if template_required and not template_approved:
            reasons.append("APPROVED_TEMPLATE_REQUIRED")

        if purp == "CART_RECOVERY":
            if already_purchased:
                reasons.append("ALREADY_PURCHASED")
            if not marketing_opt_in:
                reasons.append("MISSING_MARKETING_OPT_IN")
            if checkout_sent_count >= max_cart:
                reasons.append(f"MAX_CART_REMINDERS_REACHED ({checkout_sent_count}/{max_cart})")
            if mkt_7d_count >= max_7d:
                reasons.append(f"CONTACT_LIMIT_7D_EXCEEDED ({mkt_7d_count}/{max_7d})")
            if quiet:
                reasons.append("QUIET_HOURS_IST")
        elif purp == "MARKETING_BROADCAST":
            if not marketing_opt_in:
                reasons.append("MISSING_MARKETING_OPT_IN")
            if mkt_7d_count >= max_7d:
                reasons.append(f"CONTACT_LIMIT_7D_EXCEEDED ({mkt_7d_count}/{max_7d})")
            if quiet:
                reasons.append("QUIET_HOURS_IST")
        elif purp == "ORDER_UPDATE":
            if not order_update_allowed:
                reasons.append("ORDER_UPDATES_DISABLED")
        elif purp == "SERVICE_REPLY":
            if window_closed and not template_approved:
                reasons.append("SERVICE_WINDOW_24H_CLOSED")

        send_blocked = len(reasons) > 0
        cart_recovery_allowed = (
            not stopped
            and not human_takeover
            and not already_purchased
            and marketing_opt_in
            and checkout_sent_count < max_cart
            and mkt_7d_count < max_7d
            and template_approved
            and not quiet
            and not is_kill_switch_active()
        )

        return {
            "phone": ph,
            "purpose": purp,
            "policy_version": pol["policy_version"],
            "allowed": not send_blocked,
            "states": {
                "customer_initiated_window_open": window_open,
                "customer_initiated_window_closed": window_closed,
                "marketing_opt_in": marketing_opt_in,
                "order_update_allowed": order_update_allowed and not stopped,
                "cart_recovery_allowed": cart_recovery_allowed,
                "stopped": stopped,
                "human_takeover": human_takeover,
                "template_required": template_required,
                "send_blocked": send_blocked,
            },
            "block_reasons": reasons,
            "checkout_reminders_sent": checkout_sent_count,
            "marketing_msgs_last_7d": mkt_7d_count,
        }
    finally:
        con.close()
