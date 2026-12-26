#!/usr/bin/env python3
"""
GRPHX™ Central Versioned Policy Registry & Exact Decimal Commerce Math (`grphx_policy_registry.py`)
====================================================================================================
Eliminates P1 Policy Drift by serving ONE versioned policy source (`india_policy.json`) using
Python `decimal.Decimal` (zero floating-point money errors) and `zoneinfo.ZoneInfo("Asia/Kolkata")`.
Designed with Layer F International-Switch readiness (`market`, `currency`, `tax_mode`, `timezone`).
"""

import json
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

WORKSPACE = Path(__file__).resolve().parents[2]
POLICY_DIR = WORKSPACE / "tools" / "grphx_trust"
DEFAULT_POLICY_PATH = POLICY_DIR / "india_policy.json"


def load_policy(market: str = "IN") -> dict:
    m = (market or "IN").strip().upper()
    if m != "IN":
        override = POLICY_DIR / "markets" / f"{m.lower()}_policy.json"
        if override.exists():
            return json.loads(override.read_text(encoding="utf-8"))
    return json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))


def now_market(market: str = "IN") -> datetime:
    pol = load_policy(market)
    tz = ZoneInfo(pol.get("timezone", "Asia/Kolkata"))
    return datetime.now(tz)


def is_quiet_hours(now_dt: datetime | None = None, market: str = "IN") -> bool:
    pol = load_policy(market)
    mg = pol.get("messaging_governance") or {}
    start_h = int(mg.get("quiet_hours_ist_start", 22))
    end_h = int(mg.get("quiet_hours_ist_end", 9))
    dt = now_dt or now_market(market)
    return dt.hour >= start_h or dt.hour < end_h


def calculate_cod_terms(order_total_inr, market: str = "IN") -> dict:
    """
    Exact Decimal computation of COD eligibility & 10% advance rule.
    Example:
      - ₹1,599.00 -> full_cod=True,  advance=Decimal('0.00'),   balance=Decimal('1599.00')
      - ₹1,799.00 -> full_cod=False, advance=Decimal('179.90'), balance=Decimal('1619.10')
      - ₹4,999.00 -> full_cod=False, advance=Decimal('499.90'), balance=Decimal('4499.10')
    """
    pol = load_policy(market)
    cod = pol["cod_and_payment"]
    total = Decimal(str(order_total_inr)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    limit = Decimal(str(cod["full_cod_limit_inr"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    adv_pct = Decimal(str(cod["cod_advance_pct"]))

    if total <= limit:
        return {
            "policy_version": pol["policy_version"],
            "order_total_inr": str(total),
            "full_cod_limit_inr": str(limit),
            "full_cod_available": True,
            "advance_required": False,
            "advance_pct": "0",
            "advance_inr": "0.00",
            "balance_on_delivery_inr": str(total),
        }

    advance = (total * adv_pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    balance = (total - advance).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "policy_version": pol["policy_version"],
        "order_total_inr": str(total),
        "full_cod_limit_inr": str(limit),
        "full_cod_available": False,
        "advance_required": True,
        "advance_pct": str(adv_pct),
        "advance_inr": str(advance),
        "balance_on_delivery_inr": str(balance),
    }


def calculate_exchange_fee(is_defective: bool = False, days_since_delivery: int = 1, market: str = "IN") -> dict:
    pol = load_policy(market)
    ret = pol["returns_and_exchange"]
    win = int(ret["exchange_window_days"])
    defect_win = int(ret["defect_free_report_days"])
    base_fee = Decimal(str(ret["pickup_restocking_fee_inr"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if days_since_delivery > win:
        return {
            "policy_version": pol["policy_version"],
            "eligible": False,
            "reason": f"Outside {win}-day size exchange window (reported on day {days_since_delivery}).",
            "fee_inr": "0.00",
        }
    fee = Decimal("0.00") if (is_defective and days_since_delivery <= defect_win) else base_fee
    return {
        "policy_version": pol["policy_version"],
        "eligible": True,
        "fee_inr": str(fee),
        "defect_fee_waived": bool(is_defective and days_since_delivery <= defect_win),
        "prepaid_refund_window": f"{ret['prepaid_refund_business_days']} business days",
        "cod_refund_mode": ret["cod_refund_mode"],
    }


def build_canonical_policy_dict(market: str = "IN") -> dict:
    """Backward-compatible structured policy dictionary sourced strictly from india_policy.json."""
    p = load_policy(market)
    d = p["drop_schedule"]
    c = p["cod_and_payment"]
    s = p["shipping_and_dispatch"]
    r = p["returns_and_exchange"]
    b = p["brand"]
    limit_str = f"₹{int(Decimal(c['full_cod_limit_inr'])):,}"
    fee_str = f"₹{int(Decimal(r['pickup_restocking_fee_inr'])):,}"
    return {
        "policy_version": p["policy_version"],
        "market": p["market"],
        "currency": p["currency"],
        "drop_schedule": {
            "name": d["name"],
            "date": d["date"],
            "waitlist_vip_open": f"{d['waitlist_vip_open_ist']} ({d['waitlist_channel']})",
            "public_drop_open": f"{d['public_drop_open_ist']} on {b['domain']}",
            "silhouettes": d["silhouettes"],
        },
        "cod_and_payment": {
            "full_cod_limit_inr": int(Decimal(c["full_cod_limit_inr"])),
            "cod_rule": (
                f"Full COD available on orders up to {limit_str}. COD orders above {limit_str} require a "
                f"{c['cod_advance_pct']}% advance ({' / '.join(c['cod_advance_methods'])}) to confirm dispatch, "
                f"with the balance payable on delivery."
            ),
            "prepaid_offer": f"From {d['prepaid_discount_start_ist']}: prepaid orders get {d['prepaid_discount_pct']}% OFF + priority dispatch.",
            "waitlist_offer": f"Waitlist members get {d['waitlist_discount_pct']}% OFF with their WhatsApp code from {d['waitlist_vip_open_ist']}.",
            "checkout_provider": p["checkout_provider"],
        },
        "shipping_and_dispatch": {
            "shipping_cost": f"Free shipping across {s['shipping_region']}.",
            "in_stock_dispatch": f"In-stock orders dispatch within {s['in_stock_dispatch_hours']} hours.",
            "reset_dispatch": s["reset_dispatch_label"],
            "delivery_eta": f"Delivery in {s['delivery_days_min']}–{s['delivery_days_max']} business days after dispatch.",
        },
        "returns_and_exchange": {
            "window": f"{r['exchange_window_days']}-day size exchange from delivery. Item must be {r['condition']}. One exchange per order.",
            "how_to_start": f"WhatsApp order number to {b['support_whatsapp']} to start an exchange; GRPHX arranges reverse pickup.",
            "fee": f"A {fee_str} pickup/restocking fee applies, except for defective or damaged items reported within {r['defect_free_report_days']} days of delivery.",
            "prepaid_refund": f"Prepaid refunds go to the original payment method within {r['prepaid_refund_business_days']} business days after approval.",
            "cod_refund": "COD orders receive store credit only.",
        },
        "brand_voice": {
            "positioning": b["positioning"],
            "architectural_utility_combo": p["catalog_bundles"]["architectural_utility_combo"],
            "collab_email": b["collab_email"],
        },
    }
