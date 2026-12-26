#!/usr/bin/env python3
"""
GRPHX™ Layer-E Real-World Observability & Operational Health Snapshot (`grphx_observability.py`)
================================================================================================
Measures real business & trust health beyond simple HTTP 200 pings:
  - last_provider_event_ist
  - unsent_queue_count (pending IG welcomes + pending approval tickets)
  - webhook_auth_failures
  - stale_stock_age_hours
  - missed_dm_risk (poller recency + ephemeral tunnel risk)
  - consent_suppressed_count (STOPped phones across Trust Kernel + legacy ledgers)
  - manual_takeover_count
  - backup_age_hours + last_restore_verified_ist + backup_encrypted
  - cloud_egress_count + cloud_pii_redacted_total + ai_privacy_mode
  - kill_switch_active + policy_version
"""

import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_trust"))

from grphx_policy_registry import load_policy
import grphx_trust_kernel as tk

IST = ZoneInfo("Asia/Kolkata")
OBS_OUT_PATH = WORKSPACE / "scratch" / "grphx_trust" / "observability_latest.json"


def _file_age_hours(path: Path) -> float | None:
    if not path.exists():
        return None
    return round((time.time() - path.stat().st_mtime) / 3600.0, 2)


def collect_observability_snapshot() -> dict:
    pol = load_policy("IN")
    con = tk.init_trust_db()
    try:
        last_wh = con.execute("SELECT received_at, provider, sig_status FROM webhook_events ORDER BY id DESC LIMIT 1").fetchone()
        wh_fail_cnt = con.execute("SELECT COUNT(*) FROM webhook_events WHERE accepted = 0").fetchone()[0]
        pending_approvals = con.execute("SELECT COUNT(*) FROM approval_tickets WHERE status = 'PENDING_FOUNDER_APPROVAL'").fetchone()[0]
        stopped_cnt = con.execute("SELECT COUNT(*) FROM customer_consent WHERE stopped = 1").fetchone()[0]
        takeover_cnt = con.execute("SELECT COUNT(*) FROM customer_consent WHERE human_takeover = 1").fetchone()[0]
        egress_row = con.execute("SELECT COUNT(*), COALESCE(SUM(redacted_items),0) FROM cloud_egress_audit WHERE allowed = 1").fetchone()
        egress_blocked = con.execute("SELECT COUNT(*) FROM cloud_egress_audit WHERE allowed = 0").fetchone()[0]
    finally:
        con.close()

    # Check latest backup archive & restore verification
    bkp_dir = WORKSPACE / "scratch" / "backups"
    archives = sorted(
        list(bkp_dir.glob("grphx_backup_*.zip")) + list(bkp_dir.glob("grphx_backup_*.zip.enc")),
        key=lambda p: p.stat().st_mtime,
    ) if bkp_dir.exists() else []
    latest_bkp = archives[-1] if archives else None
    restore_p = bkp_dir / "last_restore_verification.json"
    restore_info = json.loads(restore_p.read_text(encoding="utf-8")) if restore_p.exists() else {}

    # Check poller & watchdog states
    poller_p = WORKSPACE / "scratch" / "autopilot" / "ig_dm_poller_state.json"
    poller = json.loads(poller_p.read_text(encoding="utf-8")) if poller_p.exists() else {}
    wd_p = WORKSPACE / "scratch" / "autopilot" / "watchdog_state.json"
    wd = json.loads(wd_p.read_text(encoding="utf-8")) if wd_p.exists() else {}
    readiness_p = WORKSPACE / "scratch" / "drop_launch" / "readiness_latest.json"
    readiness = json.loads(readiness_p.read_text(encoding="utf-8")) if readiness_p.exists() else {}

    pending_ig_welcomes = int(((readiness.get("checks") or {}).get("pending_ig_welcomes")) or 0)
    inv_age_h = _file_age_hours(WORKSPACE / "scratch" / "inventory_reports" / "inventory_latest.json")
    poller_age_h = _file_age_hours(poller_p)
    permanent_mode = bool(wd.get("permanent_mode"))

    missed_dm_risk = "LOW"
    if poller_age_h is None or poller_age_h > 0.25 or not poller.get("ok"):
        missed_dm_risk = "HIGH_POLLER_STALE"
    elif not permanent_mode:
        missed_dm_risk = "MEDIUM_EPHEMERAL_TUNNEL_REQUESTS_AT_RISK"

    snap = {
        "generated_at_ist": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
        "policy_version": pol["policy_version"],
        "kill_switch_active": tk.is_kill_switch_active(),
        "ai_privacy_mode": tk.get_ai_privacy_mode(),
        "last_provider_event": dict(last_wh) if last_wh else None,
        "webhook_auth_failures": int(wh_fail_cnt),
        "unsent_queue": {
            "pending_founder_approvals": int(pending_approvals),
            "pending_ig_welcomes": pending_ig_welcomes,
            "total": int(pending_approvals) + pending_ig_welcomes,
        },
        "stale_stock_age_hours": inv_age_h,
        "ig_poller_age_hours": poller_age_h,
        "ig_poller_ok": bool(poller.get("ok")),
        "permanent_webhook_mode": permanent_mode,
        "missed_dm_risk": missed_dm_risk,
        "consent_suppressed_count": int(stopped_cnt),
        "manual_takeover_count": int(takeover_cnt),
        "backup": {
            "latest_archive": latest_bkp.name if latest_bkp else None,
            "age_hours": _file_age_hours(latest_bkp) if latest_bkp else None,
            "encrypted": bool(latest_bkp and latest_bkp.name.endswith(".enc")),
            "last_restore_verdict": restore_info.get("verdict") or "UNVERIFIED",
            "last_restore_verified_ist": restore_info.get("verified_at_ist") or "",
            "dbs_verified": int(restore_info.get("dbs_verified") or 0),
        },
        "cloud_egress": {
            "allowed_calls": int(egress_row[0]),
            "pii_redacted_total": int(egress_row[1]),
            "blocked_local_only_calls": int(egress_blocked),
        },
    }
    OBS_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OBS_OUT_PATH.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")
    return snap


if __name__ == "__main__":
    print(json.dumps(collect_observability_snapshot(), indent=2, ensure_ascii=False))
