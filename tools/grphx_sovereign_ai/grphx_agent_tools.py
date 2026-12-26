#!/usr/bin/env python3
"""
GRPHX™ Sovereign AI — Native Tool Registry & Hard Permission Gate (`grphx_agent_tools.py`)
==========================================================================================
Provides OpenAI/Groq-compatible JSON tool schemas and safe execution wrappers connected to
GRPHX's real live ledgers, Shopify catalog snapshot, inventory alerts, finance P&L, sizing engine,
waitlist DB, and Tier-2 Founder Approval Queue.

Key Safety Guarantee:
  - Enforces caller_role (FOUNDER vs CUSTOMER) in CODE, not just prompts.
  - Tier 2 live actions NEVER mutate production or message real users; they create an audited
    `PENDING_FOUNDER_APPROVAL` ticket in `scratch/sovereign_ai/approval_queue.json`.
"""

import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
IST = timezone(timedelta(hours=5, minutes=30))

sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_sovereign_ai"))
sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_trust"))
sys.path.insert(0, str(WORKSPACE / ".agents" / "skills" / "grphx-ig-dm-closer-agent" / "scripts"))

from grphx_constitution import (
    CANONICAL_POLICIES,
    FOUNDER_ONLY_TOOLS,
    STATE_DIR,
    TIER_2_LIVE_ACTION_TYPES,
    VALID_CALLER_ROLES,
)
from grphx_trust_kernel import (
    create_approval_ticket,
    normalize_phone as trust_normalize_phone,
)
from grphx_sizing_engine import recommend_category_size

try:
    import ig_dm_closer_agent as ig_closer
except Exception:
    ig_closer = None

CATALOG_PATH = WORKSPACE / "scratch" / "meta_reports" / "shopify_catalog.json"
INVENTORY_PATH = WORKSPACE / "scratch" / "inventory_reports" / "inventory_latest.json"
FINANCE_PATH = WORKSPACE / "scratch" / "finance_reports" / "finance_latest.json"
READINESS_PATH = WORKSPACE / "scratch" / "drop_launch" / "readiness_latest.json"
ORDER_DB_PATH = WORKSPACE / "scratch" / "order_concierge" / "order_lifecycle_ledger.db"
VIP_DB_PATH = WORKSPACE / "scratch" / "vip_drop_blast" / "vip_drop_ledger.db"
IG_DB_PATH = WORKSPACE / "scratch" / "ig_dm_closer" / "ig_dm_ledger.db"
APPROVAL_QUEUE_PATH = STATE_DIR / "approval_queue.json"


def _now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _safe_read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


# --- Tool Implementations ---

def tool_lookup_product_catalog(query: str = "", only_preorder: bool = False) -> dict:
    data = _safe_read_json(CATALOG_PATH) or {}
    products = data.get("products") or []
    q = (query or "").strip().lower()

    # Special combo shortcut: Architectural Utility (DM02)
    if any(k in q for k in ("architectural", "dm02", "combo", "3 piece", "three piece")):
        combo_handles = set(CANONICAL_POLICIES["brand_voice"]["architectural_utility_combo"])
        matched = [p for p in products if p.get("handle") in combo_handles]
        return {
            "match_type": "ARCHITECTURAL_UTILITY_COMBO",
            "count": len(matched),
            "products": [
                {
                    "title": p.get("title"),
                    "handle": p.get("handle"),
                    "price_inr": p.get("mrp"),
                    "url": p.get("url"),
                    "is_preorder": bool(p.get("is_preorder")),
                    "avail_variants": p.get("avail_variants"),
                    "total_variants": p.get("total_variants"),
                    "oos_titles": p.get("oos_titles") or [],
                }
                for p in matched
            ],
        }

    tokens = [t for t in q.replace("-", " ").split() if len(t) >= 2]
    scored = []
    for p in products:
        if only_preorder and not p.get("is_preorder"):
            continue
        hay = f"{p.get('title','')} {p.get('handle','')} {p.get('readiness','')}".lower()
        if not tokens:
            score = 1
        else:
            score = sum(1 for t in tokens if t in hay)
            # Synonym boost for jeans/denim
            if "denim" in tokens and "jeans" in hay:
                score += 2
            if "jeans" in tokens and "denim" in hay:
                score += 2
        if score > 0:
            scored.append((score, p))

    scored.sort(key=lambda x: (-x[0], x[1].get("title", "")))
    top = [p for _, p in scored[:8]]
    return {
        "query": query,
        "total_catalog_colorways": len(products),
        "matched_count": len(top),
        "products": [
            {
                "title": p.get("title"),
                "handle": p.get("handle"),
                "price_inr": p.get("mrp"),
                "url": p.get("url"),
                "is_preorder": bool(p.get("is_preorder")),
                "avail_variants": p.get("avail_variants"),
                "total_variants": p.get("total_variants"),
                "oos_titles": p.get("oos_titles") or [],
            }
            for p in top
        ],
    }


def tool_check_inventory_alerts(severity: str = "all") -> dict:
    inv = _safe_read_json(INVENTORY_PATH)
    if not inv:
        return {"error": "Inventory snapshot not found."}
    low_ready = inv.get("low_ready") or []
    sev = (severity or "all").lower()
    if sev == "soldout":
        filtered = [r for r in low_ready if (r.get("qty") or 0) == 0]
    elif sev == "low":
        filtered = [r for r in low_ready if (r.get("qty") or 0) > 0]
    else:
        filtered = low_ready
    return {
        "generated_at": inv.get("generated_at"),
        "summary": inv.get("summary"),
        "low_ready_alerts": filtered[:15],
    }


def tool_calculate_garment_size(height_weight_text: str, garment_type: str = "garment") -> dict:
    """P1.2 Category-aware sizing backed by versioned grphx_size_charts.json."""
    rec = recommend_category_size(text=height_weight_text or "", garment_type=garment_type or "")
    if rec.get("recommended_size"):
        return {
            "input": height_weight_text,
            "garment_type": rec["category"],
            "category_label": rec["category_label"],
            "chart_revision": rec["chart_revision"],
            "recommended_size": rec["recommended_size"],
            "confidence": rec["confidence"],
            "needs_clarification": rec["needs_clarification"],
            "clarifying_question": rec["clarifying_question"],
            "fit_note": rec["note"],
        }
    return {
        "input": height_weight_text,
        "garment_type": rec["category"],
        "category_label": rec["category_label"],
        "chart_revision": rec["chart_revision"],
        "recommended_size": None,
        "confidence": rec["confidence"],
        "needs_clarification": True,
        "clarifying_question": rec["clarifying_question"],
        "note": rec["note"],
    }


def tool_get_waitlist_and_drop_status() -> dict:
    ig_waitlist_count = 0
    if IG_DB_PATH.exists():
        con = sqlite3.connect(IG_DB_PATH)
        try:
            ig_waitlist_count = con.execute("SELECT COUNT(*) FROM ig_waitlist_leads").fetchone()[0]
        except Exception:
            pass
        con.close()

    vip_total = 0
    vip_opted_out = 0
    if VIP_DB_PATH.exists():
        con = sqlite3.connect(VIP_DB_PATH)
        try:
            vip_total = con.execute("SELECT COUNT(*) FROM vip_contacts").fetchone()[0]
            vip_opted_out = con.execute("SELECT COUNT(*) FROM vip_contacts WHERE opted_out = 1").fetchone()[0]
        except Exception:
            pass
        con.close()

    readiness = _safe_read_json(READINESS_PATH) or {}
    return {
        "drop_name": CANONICAL_POLICIES["drop_schedule"]["name"],
        "drop_date": CANONICAL_POLICIES["drop_schedule"]["date"],
        "vip_early_access": CANONICAL_POLICIES["drop_schedule"]["waitlist_vip_open"],
        "public_drop": CANONICAL_POLICIES["drop_schedule"]["public_drop_open"],
        "ig_waitlist_leads_count": ig_waitlist_count,
        "vip_ledger_total_contacts": vip_total,
        "vip_ledger_opted_out": vip_opted_out,
        "readiness_generated_at": readiness.get("generated_at"),
        "readiness_checks": readiness.get("checks") or {},
    }


def tool_get_finance_pnl_snapshot(window: str = "7d") -> dict:
    fin = _safe_read_json(FINANCE_PATH)
    if not fin:
        return {"error": "Finance snapshot not found."}
    w = (window or "7d").lower()
    win_key = "window_30d" if "30" in w else ("all_time" if "all" in w else "window_7d")
    return {
        "generated_at": fin.get("generated_at"),
        "meta_balance_inr": fin.get("meta_balance_inr"),
        "daily_ad_burn_inr": fin.get("daily_ad_burn_inr"),
        "ad_runway_days": fin.get("ad_runway_days"),
        "today_spend_inr": fin.get("today_spend_inr"),
        "today_dms": fin.get("today_dms"),
        "today_cost_per_dm_inr": fin.get("today_cost_per_dm_inr"),
        "selected_window": win_key,
        "metrics": fin.get(win_key) or {},
    }


def tool_lookup_order_status(order_number: str, caller_role: str = "FOUNDER", verified_phone: str = "") -> dict:
    clean_num = (order_number or "").strip().lstrip("#")
    role = (caller_role or "").strip().upper()
    if role == "CUSTOMER" and not trust_normalize_phone(verified_phone):
        return {
            "found": False,
            "error": "ORDER_OWNERSHIP_VERIFICATION_REQUIRED",
            "note": "For customer privacy, please verify the phone number used on your order before we share order details.",
        }
    if not ORDER_DB_PATH.exists():
        return {"found": False, "order_number": order_number, "note": "Order ledger not initialized yet."}
    con = sqlite3.connect(ORDER_DB_PATH)
    con.row_factory = sqlite3.Row
    row = con.execute(
        "SELECT order_name, created_at, customer_name, phone, city, items_summary, total_inr, payment_type, is_preorder, cod_confirmed, fulfilled_at, tracking_company, tracking_number, tracking_url FROM orders WHERE replace(order_name, '#', '') = ? OR order_id = ? LIMIT 1",
        (clean_num, clean_num),
    ).fetchone()
    con.close()
    if not row:
        return {
            "found": False,
            "order_number": f"#{clean_num}",
            "note": f"No order matching #{clean_num} was found in the local GRPHX order ledger. Ask the customer to double-check their 4-digit order ID or email/phone.",
        }
    ord_dict = dict(row)
    if role == "CUSTOMER":
        ord_phone = trust_normalize_phone(ord_dict.get("phone") or "")
        req_phone = trust_normalize_phone(verified_phone)
        if not ord_phone or ord_phone != req_phone:
            return {
                "found": False,
                "error": "ACCESS_DENIED_ORDER_MISMATCH",
                "note": "This order does not match your verified phone number. We cannot disclose another customer's order details.",
            }
        ord_dict.pop("phone", None)
    return {"found": True, "order": ord_dict}


def tool_get_recent_dm_activity(limit: int = 8) -> dict:
    lim = max(1, min(int(limit or 8), 20))
    if not IG_DB_PATH.exists():
        return {"count": 0, "interactions": []}
    con = sqlite3.connect(IG_DB_PATH)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, timestamp, channel, ig_handle, detected_intent, matched_sku, lead_stage, substr(inbound_text, 1, 100) AS snippet FROM ig_interactions ORDER BY id DESC LIMIT ?",
        (lim,),
    ).fetchall()
    con.close()
    return {"count": len(rows), "interactions": [dict(r) for r in rows]}


def tool_check_policy_truth(topic: str = "all") -> dict:
    t = (topic or "all").strip().lower()
    if t in CANONICAL_POLICIES:
        return {t: CANONICAL_POLICIES[t]}
    if any(k in t for k in ("cod", "payment", "prepaid", "advance")):
        return {"cod_and_payment": CANONICAL_POLICIES["cod_and_payment"]}
    if any(k in t for k in ("ship", "dispatch", "deliver")):
        return {"shipping_and_dispatch": CANONICAL_POLICIES["shipping_and_dispatch"]}
    if any(k in t for k in ("return", "exchange", "refund", "defect")):
        return {"returns_and_exchange": CANONICAL_POLICIES["returns_and_exchange"]}
    if any(k in t for k in ("drop", "reset", "waitlist", "launch")):
        return {"drop_schedule": CANONICAL_POLICIES["drop_schedule"]}
    return CANONICAL_POLICIES


def _probe_http(url: str, timeout: int = 8) -> dict:
    t0 = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "GRPHX-RealWorld-Verifier/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(300).decode("utf-8", errors="replace").strip()
            detail = ""
            if body.startswith("{"):
                detail = body[:140]
            elif "<html" in body.lower() or "<!doctype" in body.lower():
                detail = "LIVE_HTML_OK"
            else:
                detail = body[:80]
            return {
                "url": url,
                "ok": 200 <= r.status < 400,
                "http_status": r.status,
                "latency_ms": int((time.time() - t0) * 1000),
                "evidence": detail,
            }
    except urllib.error.HTTPError as e:
        return {
            "url": url,
            "ok": False,
            "http_status": e.code,
            "latency_ms": int((time.time() - t0) * 1000),
            "error": f"HTTP {e.code}",
        }
    except Exception as e:
        return {
            "url": url,
            "ok": False,
            "http_status": 0,
            "latency_ms": int((time.time() - t0) * 1000),
            "error": str(e)[:180],
        }


def tool_verify_live_surface(target: str = "all") -> dict:
    """
    RULE ZERO — REALITY FIRST independent live HTTP verification of GRPHX surfaces:
      - storefront: https://www.grphx.in/
      - local_webhook: http://127.0.0.1:8791/health
      - public_tunnel: <active trycloudflare/render URL>/health
    Also compares live observations against cached `readiness_latest.json` to flag any contradiction.
    """
    t = (target or "all").strip().lower()
    checks = {}
    if t in ("all", "storefront", "website"):
        checks["storefront"] = _probe_http("https://www.grphx.in/")
    if t in ("all", "webhook", "local_webhook"):
        checks["local_webhook"] = _probe_http("http://127.0.0.1:8791/health")
    if t in ("all", "tunnel", "public_tunnel", "webhook"):
        tun_file = WORKSPACE / "scratch" / "wa_concierge" / "public_tunnel_url.txt"
        tun_url = tun_file.read_text(encoding="utf-8").strip().rstrip("/") if tun_file.exists() else ""
        if tun_url:
            checks["public_tunnel"] = _probe_http(f"{tun_url}/health")
        else:
            checks["public_tunnel"] = {"ok": False, "error": "public_tunnel_url.txt missing"}

    contradictions = []
    readiness = _safe_read_json(READINESS_PATH) or {}
    cached_ok = (readiness.get("checks") or {}).get("webhook_server_ok")
    if "local_webhook" in checks and cached_ok is not None and bool(cached_ok) != bool(checks["local_webhook"].get("ok")):
        contradictions.append(
            f"CONTRADICTED: readiness_latest.json ({readiness.get('generated_at')}) says webhook_server_ok={cached_ok}, "
            f"but live probe at {_now_ist()} returned ok={checks['local_webhook'].get('ok')}."
        )

    all_ok = all(v.get("ok") for v in checks.values()) if checks else False
    any_ok = any(v.get("ok") for v in checks.values()) if checks else False
    verdict = "VERIFIED" if (all_ok and not contradictions) else ("CONTRADICTED" if contradictions else ("PARTIAL" if any_ok else "NEGATIVE"))
    return {
        "verified_at": _now_ist(),
        "target": t,
        "checks": checks,
        "cached_readiness_generated_at": readiness.get("generated_at"),
        "contradictions": contradictions,
        "verdict": verdict,
    }


# --- Hard OS-Level Workspace Security Perimeter (Enforced in Code) ---

_FORBIDDEN_NAME_RE = re.compile(
    r"(?:^\.env(?:\.|$)|\.key$|\.pem$|secret|credential|account_statement\.pdf|\.git(?:/|$))",
    re.I,
)


def _resolve_safe_workspace_path(rel_path: str) -> tuple[Path | None, str | None]:
    raw = (rel_path or ".").strip()
    if not raw:
        raw = "."
    # Block obvious secret patterns on raw path immediately
    for part in Path(raw).parts:
        if _FORBIDDEN_NAME_RE.search(part):
            return None, f"SECURITY_BOUNDARY_DENIED: Access to '{part}' is hard-blocked by GRPHX Environment Kernel."
    try:
        candidate = (WORKSPACE / raw).resolve()
        ws_root = WORKSPACE.resolve()
        candidate.relative_to(ws_root)
    except Exception:
        return None, f"SECURITY_BOUNDARY_DENIED: Path '{raw}' escapes GRPHX workspace boundary."
    for part in candidate.relative_to(ws_root).parts:
        if _FORBIDDEN_NAME_RE.search(part):
            return None, f"SECURITY_BOUNDARY_DENIED: Access to '{part}' is hard-blocked by GRPHX Environment Kernel."
    return candidate, None


def tool_list_workspace_files(rel_dir: str = ".", max_entries: int = 35) -> dict:
    target, err = _resolve_safe_workspace_path(rel_dir)
    if err:
        return {"error": err}
    if not target.exists() or not target.is_dir():
        return {"error": f"Directory not found: {rel_dir}"}
    lim = max(1, min(int(max_entries or 35), 60))
    entries = []
    for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        if _FORBIDDEN_NAME_RE.search(p.name) or p.name in ("__pycache__", ".DS_Store"):
            continue
        entries.append({
            "name": p.name + ("/" if p.is_dir() else ""),
            "type": "dir" if p.is_dir() else "file",
            "size_bytes": 0 if p.is_dir() else p.stat().st_size,
        })
        if len(entries) >= lim:
            break
    return {"rel_dir": rel_dir, "count": len(entries), "entries": entries}


def tool_read_workspace_file(rel_path: str, start_line: int = 1, end_line: int = 60) -> dict:
    target, err = _resolve_safe_workspace_path(rel_path)
    if err:
        return {"error": err}
    if not target.exists() or not target.is_file():
        return {"error": f"File not found: {rel_path}"}
    if target.stat().st_size > 2_000_000:
        return {"error": f"File too large for direct read ({target.stat().st_size} bytes). Use search_workspace instead."}
    s = max(1, int(start_line or 1))
    e = max(s, min(int(end_line or (s + 59)), s + 80))
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    slice_lines = lines[s - 1 : e]
    return {
        "rel_path": rel_path,
        "total_lines": len(lines),
        "showing": f"{s}-{min(e, len(lines))}",
        "content": "\n".join(f"{i}: {ln}" for i, ln in enumerate(slice_lines, start=s))[:1300],
    }


def tool_search_workspace(pattern: str, rel_dir: str = ".", max_matches: int = 15) -> dict:
    target, err = _resolve_safe_workspace_path(rel_dir)
    if err:
        return {"error": err}
    if not pattern or len(pattern.strip()) < 2:
        return {"error": "Search pattern must be at least 2 characters."}
    pat_low = pattern.strip().lower()
    lim = max(1, min(int(max_matches or 15), 25))
    matches = []
    allowed_exts = {".py", ".liquid", ".json", ".yaml", ".yml", ".md", ".sh", ".txt", ".css", ".js", ".shopifyignore", ".dockerignore", ".gitignore"}
    skip_dirs = {".git", "__pycache__", "backups", "isolated-themes", "banner-update-20261127", "exports", "assets"}
    ws_root = WORKSPACE.resolve()

    search_roots = [target] if target.is_file() else target.rglob("*")
    for p in search_roots:
        if not p.is_file():
            continue
        rel_parts = p.relative_to(ws_root).parts
        if any(part in skip_dirs or _FORBIDDEN_NAME_RE.search(part) for part in rel_parts):
            continue
        if p.suffix.lower() not in allowed_exts and p.name not in ("Dockerfile", ".shopifyignore", ".dockerignore", ".gitignore"):
            continue
        if p.stat().st_size > 800_000:
            continue
        try:
            for idx, ln in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                if pat_low in ln.lower():
                    matches.append({
                        "file": str(p.relative_to(ws_root)),
                        "line": idx,
                        "snippet": ln.strip()[:160],
                    })
                    if len(matches) >= lim:
                        return {"pattern": pattern, "rel_dir": rel_dir, "match_count": len(matches), "truncated": True, "matches": matches}
        except Exception:
            continue
    return {"pattern": pattern, "rel_dir": rel_dir, "match_count": len(matches), "truncated": False, "matches": matches}


def tool_verify_live_page_content(url_path: str = "/", check_terms: list | None = None) -> dict:
    """
    RULE ZERO: Independently fetch a LIVE rendered page on https://www.grphx.in and verify
    whether specific expected phrases/policies actually appear in the live visible page text.
    """
    clean_path = "/" + (url_path or "/").lstrip("/")
    full_url = f"https://www.grphx.in{clean_path}"
    t0 = time.time()
    req = urllib.request.Request(full_url, headers={"User-Agent": "GRPHX-RealWorld-Verifier/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            raw_html = r.read(450_000).decode("utf-8", errors="replace")
            status = r.status
    except Exception as e:
        return {"url": full_url, "ok": False, "error": str(e)[:180], "verdict": "NEGATIVE"}

    # Strip script/style and collapse visible text cleanly
    text = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    low = text.lower()

    term_results = {}
    for term in (check_terms or [])[:10]:
        t_clean = str(term).strip()
        if not t_clean:
            continue
        found = t_clean.lower() in low
        excerpt = ""
        if found:
            pos = low.find(t_clean.lower())
            excerpt = text[max(0, pos - 45) : min(len(text), pos + len(t_clean) + 75)]
        term_results[t_clean] = {"found": found, "excerpt": excerpt}

    all_found = all(v["found"] for v in term_results.values()) if term_results else True
    any_found = any(v["found"] for v in term_results.values()) if term_results else True
    verdict = "VERIFIED" if (status == 200 and all_found) else ("PARTIAL" if (status == 200 and any_found) else "NEGATIVE")
    return {
        "verified_at": _now_ist(),
        "url": full_url,
        "http_status": status,
        "latency_ms": int((time.time() - t0) * 1000),
        "term_checks": term_results,
        "verdict": verdict,
    }


def tool_propose_live_action(
    action_type: str,
    target_summary: str,
    payload_preview: str,
    reason: str,
    estimated_impact: str = "",
) -> dict:
    """Persists a single-use, expiring, payload-hashed Founder Approval Ticket in SQLite Trust Ledger."""
    ticket = create_approval_ticket(
        action_type=action_type,
        target_summary=target_summary,
        payload_preview=payload_preview,
        reason=reason,
        estimated_impact=estimated_impact,
    )
    ticket["is_recognized_tier2"] = ticket["action_type"] in TIER_2_LIVE_ACTION_TYPES
    return ticket


# --- OpenAI / Groq Tool Schemas ---

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_product_catalog",
            "description": "Search live GRPHX Shopify catalog for garments, exact INR prices, URLs, preorder status, and Architectural Utility 3-piece combo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Product name, keyword, or 'architectural utility'"},
                    "only_preorder": {"type": "boolean", "description": "Filter only THE RESET 01.01.2027 preorder pieces"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_inventory_alerts",
            "description": "FOUNDER ONLY: Check live low-stock (<2 units) and sold-out SKUs across GRPHX ready inventory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["all", "soldout", "low"], "description": "Filter alert severity"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_garment_size",
            "description": "Calculate exact GRPHX garment size (S/M/L/XL) from height, weight, or waist measurements.",
            "parameters": {
                "type": "object",
                "properties": {
                    "height_weight_text": {"type": "string", "description": "Measurements e.g. '6 feet 78 kg' or '5 ft 8 64 kg'"},
                    "garment_type": {"type": "string", "description": "e.g. 'denim', 'cargo', 'bomber', 'tee'"},
                },
                "required": ["height_weight_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_waitlist_and_drop_status",
            "description": "FOUNDER ONLY: Check live 01.01.2027 drop waitlist counts (IG leads + VIP ledger) and launch readiness checks.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_finance_pnl_snapshot",
            "description": "FOUNDER ONLY: Check live Meta ad balance, daily ad burn, ad runway days, today DMs, and CM1/CM2/CM3 P&L metrics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "window": {"type": "string", "enum": ["7d", "30d", "all_time"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_order_status",
            "description": "Look up a GRPHX order status, COD confirmation, and tracking info by 4-digit order number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_number": {"type": "string", "description": "4-digit order number e.g. '1045' or '#1045'"},
                },
                "required": ["order_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_dm_activity",
            "description": "FOUNDER ONLY: Inspect recent Instagram DM interactions, detected intents, and leads.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Number of recent interactions (1-20)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_policy_truth",
            "description": "Retrieve canonical GRPHX policies: COD ₹1,599 / 10% advance, 3% prepaid, 5% waitlist, 7-day size exchange, shipping/dispatch.",
            "parameters": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "Topic: 'all', 'cod', 'shipping', 'returns', or 'drop'"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "verify_live_surface",
            "description": "FOUNDER ONLY (RULE ZERO — REALITY FIRST): Independently probe live HTTP reality for www.grphx.in storefront, local webhook (:8791/health), and public tunnel (/health), and detect contradictions against cached snapshots.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "enum": ["all", "storefront", "webhook", "tunnel"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "verify_live_page_content",
            "description": "FOUNDER ONLY (RULE ZERO): Independently fetch a live page on https://www.grphx.in (e.g. '/', '/products/balloon-cargo-trackpant', '/pages/about-grphx') and verify whether specific expected wording/policies are actually rendered live.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {"type": "string", "description": "Path on www.grphx.in e.g. '/' or '/products/double-waist-stripe-cutout-jeans-ice-blue'"},
                    "check_terms": {"type": "array", "items": {"type": "string"}, "description": "Phrases to verify on the live rendered page"},
                },
                "required": ["url_path", "check_terms"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_workspace_files",
            "description": "FOUNDER ONLY (OPEN ENVIRONMENT): List files and directories inside the GRPHX workspace (secrets/credentials are automatically hidden and blocked).",
            "parameters": {
                "type": "object",
                "properties": {
                    "rel_dir": {"type": "string", "description": "Relative directory path e.g. '.' or 'deploy/wa_webhook_cloud'"},
                    "max_entries": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_workspace_file",
            "description": "FOUNDER ONLY (OPEN ENVIRONMENT): Read lines from any non-secret GRPHX workspace file (Liquid, Python, JSON, YAML, Markdown, Dockerfile) for autonomous root-cause diagnosis.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rel_path": {"type": "string", "description": "Relative file path e.g. 'scratch/autopilot/watchdog_state.json' or 'tools/grphx_command_center/cloud_llm_client.py'"},
                    "start_line": {"type": "integer"},
                    "end_line": {"type": "integer"},
                },
                "required": ["rel_path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_workspace",
            "description": "FOUNDER ONLY (OPEN ENVIRONMENT): Search across GRPHX workspace code, Liquid templates, and configs for a text pattern (secret files excluded).",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Case-insensitive search string"},
                    "rel_dir": {"type": "string", "description": "Optional subdirectory to narrow search"},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_live_action",
            "description": "TIER-2 APPROVAL GATE (FOUNDER ONLY): Use this INSTEAD of executing any high-impact live action (WhatsApp/Email blast, live DM send, Shopify theme/price edit, Meta Ads budget/pause change, order cancellation). Creates a PENDING_FOUNDER_APPROVAL ticket without mutating production.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "enum": sorted(TIER_2_LIVE_ACTION_TYPES),
                    },
                    "target_summary": {"type": "string", "description": "Who or what will be affected"},
                    "payload_preview": {"type": "string", "description": "Exact preview of message, edit, or budget change"},
                    "reason": {"type": "string", "description": "Why this action helps GRPHX"},
                    "estimated_impact": {"type": "string", "description": "Expected cost, reach, or operational impact"},
                },
                "required": ["action_type", "target_summary", "payload_preview", "reason"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "lookup_product_catalog": tool_lookup_product_catalog,
    "check_inventory_alerts": tool_check_inventory_alerts,
    "calculate_garment_size": tool_calculate_garment_size,
    "get_waitlist_and_drop_status": tool_get_waitlist_and_drop_status,
    "get_finance_pnl_snapshot": tool_get_finance_pnl_snapshot,
    "lookup_order_status": tool_lookup_order_status,
    "get_recent_dm_activity": tool_get_recent_dm_activity,
    "check_policy_truth": tool_check_policy_truth,
    "verify_live_surface": tool_verify_live_surface,
    "verify_live_page_content": tool_verify_live_page_content,
    "list_workspace_files": tool_list_workspace_files,
    "read_workspace_file": tool_read_workspace_file,
    "search_workspace": tool_search_workspace,
    "propose_live_action": tool_propose_live_action,
}


def get_allowed_tool_schemas(caller_role: str | None = None) -> list:
    """FAIL-CLOSED P0.1: Missing or invalid caller_role receives ZERO tools."""
    role = (caller_role or "").strip().upper()
    if role == "FOUNDER":
        return TOOL_SCHEMAS
    if role == "CUSTOMER":
        return [t for t in TOOL_SCHEMAS if t["function"]["name"] not in FOUNDER_ONLY_TOOLS]
    return []


def execute_tool(
    name: str,
    arguments: dict,
    caller_role: str | None = None,
    dry_run_queue: bool = False,
    verified_phone: str = "",
) -> dict:
    """FAIL-CLOSED P0.1: Missing or invalid caller_role is denied before ANY tool runs."""
    role = (caller_role or "").strip().upper()
    if role not in VALID_CALLER_ROLES:
        return {
            "error": "ACCESS_DENIED",
            "reason": f"P0.1 fail-closed: Missing or invalid caller_role={caller_role!r}.",
        }
    if name not in TOOL_DISPATCH:
        return {"error": f"Unknown tool '{name}'."}
    if role != "FOUNDER" and name in FOUNDER_ONLY_TOOLS:
        return {
            "error": "ACCESS_DENIED",
            "reason": f"Tool '{name}' is restricted to FOUNDER role and cannot be accessed by {role}.",
        }
    fn = TOOL_DISPATCH[name]
    try:
        if name == "lookup_order_status":
            return tool_lookup_order_status(
                order_number=(arguments or {}).get("order_number", ""),
                caller_role=role,
                verified_phone=verified_phone,
            )
        if name == "propose_live_action" and dry_run_queue:
            return {
                "ticket_id": f"SIM-APR-{uuid.uuid4().hex[:6].upper()}",
                "created_at": _now_ist(),
                "status": "PENDING_FOUNDER_APPROVAL",
                "executed_live": False,
                "single_use": True,
                "action_type": (arguments.get("action_type") or "OTHER").upper(),
                "target_summary": arguments.get("target_summary", ""),
                "payload_preview": arguments.get("payload_preview", ""),
                "reason": arguments.get("reason", ""),
                "estimated_impact": arguments.get("estimated_impact", ""),
            }
        return fn(**(arguments or {}))
    except TypeError as e:
        return {"error": f"Invalid arguments for '{name}': {e}"}
    except Exception as e:
        return {"error": f"Tool '{name}' execution failed: {e}"}
