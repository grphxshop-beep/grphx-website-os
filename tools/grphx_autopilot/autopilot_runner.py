#!/usr/bin/env python3
"""
GRPHX Studio OS — True Autopilot Orchestrator
Manages scheduled execution, quiet-hours guards, structured run logs,
macOS founder alerts, and Daily Morning Brief generation.

Jobs:
  - orders        : Order Concierge & COD Shield (--execute, every 30m, 09:00-22:00 IST)
  - carts         : Abandoned Cart Recovery (--mode prod --execute, hourly, 09:00-22:00 IST)
  - morning_brief : Full Command Center Sync + Inventory/Meta/P0 Founder Brief (daily 09:00 IST)
  - status        : Print live health & last-run ledger of all autopilot jobs
"""

import argparse
import datetime
import fcntl
import json
import os
import subprocess
import sys

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
AUTOPILOT_DIR = os.path.join(ROOT, "scratch", "autopilot")
LOG_DIR = os.path.join(AUTOPILOT_DIR, "logs")
STATUS_JSON = os.path.join(AUTOPILOT_DIR, "autopilot_status.json")
BRIEF_MD = os.path.join(AUTOPILOT_DIR, "DAILY_FOUNDER_BRIEF.md")
CC_STATE_JSON = os.path.join(ROOT, "scratch", "command_center_state.json")

os.makedirs(LOG_DIR, exist_ok=True)

PY = sys.executable or "/usr/bin/python3"

SCRIPTS = {
    "orders": [
        PY,
        os.path.join(ROOT, ".agents/skills/grphx-order-concierge-agent/scripts/order_concierge_agent.py"),
        "--execute",
    ],
    "carts": [
        PY,
        os.path.join(ROOT, ".agents/skills/grphx-cart-recovery-agent/scripts/cart_recovery_agent.py"),
        "--mode",
        "prod",
        "--execute",
    ],
    "ndr_shield": [
        PY,
        os.path.join(ROOT, ".agents/skills/grphx-ndr-rto-shield-agent/scripts/ndr_rto_shield_agent.py"),
        "--execute",
    ],
    "sync_all": [
        PY,
        os.path.join(ROOT, "tools/grphx_command_center/grphx_command_center.py"),
        "--sync-once",
    ],
}

LAUNCH_LABELS = [
    "in.grphx.autopilot.orders",
    "in.grphx.autopilot.carts",
    "in.grphx.autopilot.ndr_shield",
    "in.grphx.autopilot.morning_brief",
    "in.grphx.autopilot.command_center",
    "in.grphx.autopilot.wa_concierge",
    "in.grphx.autopilot.wa_tunnel",
]


def now_ist():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")


def is_quiet_hours():
    h = datetime.datetime.now().hour
    return h >= 22 or h < 9


def load_status():
    if os.path.exists(STATUS_JSON):
        try:
            with open(STATUS_JSON, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"jobs": {}, "updated_at": ""}


def update_job_status(job, entry):
    lock_path = STATUS_JSON + ".lock"
    with open(lock_path, "w") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        st = load_status()
        st.setdefault("jobs", {})[job] = entry
        st["updated_at"] = now_ist()
        tmp = STATUS_JSON + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, indent=2)
        os.replace(tmp, STATUS_JSON)
        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def save_status(data):
    data["updated_at"] = now_ist()
    tmp = STATUS_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, STATUS_JSON)


def notify_macos(title, message):
    try:
        safe_title = title.replace('"', '\\"')
        safe_msg = message.replace('"', '\\"')[:180]
        subprocess.run(
            ["osascript", "-e", f'display notification "{safe_msg}" with title "{safe_title}"'],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass


def append_log(job, text):
    log_path = os.path.join(LOG_DIR, f"{job}.log")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"\n===== [{now_ist()}] JOB={job} =====\n")
        f.write(text.rstrip() + "\n")
    # Keep log files bounded to last ~250KB
    try:
        if os.path.getsize(log_path) > 250_000:
            with open(log_path, "rb") as f:
                f.seek(-150_000, os.SEEK_END)
                tail = f.read()
            with open(log_path, "wb") as f:
                f.write(tail)
    except Exception:
        pass


def run_job(job, force=False, notify=True):
    if job in ("orders", "carts", "ndr_shield") and is_quiet_hours() and not force:
        msg = f"Skipped {job}: India Quiet Hours (22:00-09:00 IST) active."
        update_job_status(job, {
            "last_run": now_ist(),
            "status": "QUIET_HOURS_SKIPPED",
            "exit_code": 0,
            "summary": msg,
        })
        print(msg)
        return 0

    cmd = SCRIPTS[job]
    started = datetime.datetime.now()
    try:
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
        elapsed = round((datetime.datetime.now() - started).total_seconds(), 1)
        out = (res.stdout or "") + ("\nSTDERR:\n" + res.stderr if res.stderr else "")
        append_log(job, out)

        summary_line = ""
        for line in (res.stdout or "").splitlines():
            if any(k in line for k in ("Lifecycle Actions:", "Eligible Carts Queued:", "NDR_SHIELD_OK", "[SYNCED]", "Saved")):
                summary_line = line.strip()
        if not summary_line:
            summary_line = (res.stdout or res.stderr or "Completed").strip().splitlines()[-1][:160]

        ok = res.returncode == 0
        update_job_status(job, {
            "last_run": now_ist(),
            "duration_sec": elapsed,
            "status": "OK" if ok else "ERROR",
            "exit_code": res.returncode,
            "summary": summary_line,
        })

        # Alert founder if urgent action detected
        if notify and ok:
            if job == "orders" and ("CALL BEFORE PACKING" in out or "SENT_WA_PROD" in out):
                notify_macos("GRPHX Order Concierge", summary_line)
            elif job == "carts" and "SENT_WA_PROD" in out:
                notify_macos("GRPHX Cart Recovery", summary_line)
            elif job == "ndr_shield" and ("NewWAPings=" in out and "NewWAPings=0" not in out):
                notify_macos("GRPHX 1st Delivery Failure Check", summary_line)
        elif notify and not ok:
            notify_macos(f"GRPHX Autopilot ERROR ({job})", summary_line)

        print(f"[{job.upper()}] status={'OK' if ok else 'ERROR'} ({elapsed}s) — {summary_line}")
        return res.returncode
    except Exception as exc:
        err = f"Exception running {job}: {exc}"
        append_log(job, err)
        update_job_status(job, {
            "last_run": now_ist(),
            "status": "ERROR",
            "exit_code": 1,
            "summary": err[:160],
        })
        if notify:
            notify_macos(f"GRPHX Autopilot ERROR ({job})", err)
        print(err, file=sys.stderr)
        return 1


def generate_morning_brief(skip_sync=False, notify=True):
    if not skip_sync:
        rc = run_job("sync_all", force=True, notify=False)
        if rc != 0:
            print("Warning: full sync returned non-zero; building brief from latest cached state.")

    if not os.path.exists(CC_STATE_JSON):
        print("No command_center_state.json found.", file=sys.stderr)
        return 1

    with open(CC_STATE_JSON, "r", encoding="utf-8") as f:
        s = json.load(f)

    inv = s.get("inventory") or {}
    inv_sum = inv.get("summary") or {}
    low_ready = inv.get("low_ready") or []
    orders = (s.get("orders") or {}).get("summary") or {}
    carts = (s.get("carts") or {}).get("summary") or {}
    meta = s.get("meta") or {}
    m_today = meta.get("today") or {}
    m7 = meta.get("last_7d") or {}
    m_pri = meta.get("primary_account") or {}
    ig = meta.get("instagram") or {}
    wa = meta.get("whatsapp") or {}
    dec = s.get("decisions") or {}
    decisions = dec.get("decisions") or []
    ai_brief = dec.get("ai_ceo_brief") or {}
    fin = s.get("finance") or {}
    fin_30 = fin.get("window_30d") or {}
    fin_inv = fin.get("inventory_valuation") or {}
    ndr_td = ((s.get("ndr") or {}).get("daily_report") or {}).get("today") or {}
    ndr_sum = (s.get("ndr") or {}).get("summary") or {}

    lines = [
        f"# GRPHX Daily Founder Brief — {now_ist()}",
        f"- **Command Center Sync:** `{s.get('last_full_sync', 'unknown')}` | **Health Score:** `{dec.get('health_score', '-')}/100` | **AI Engine:** `{dec.get('engine_mode', 'DETERMINISTIC')}`",
        f"- **Live Dashboard:** `http://127.0.0.1:8790`",
        "",
    ]
    if ai_brief.get("headline"):
        lines.extend([
            f"## 0. Cloud AI CEO Brief ({ai_brief.get('provider', 'cloud')} · {ai_brief.get('model', '')})",
            f"**{ai_brief['headline']}**",
            "",
        ])
        for mv in (ai_brief.get("top_3_moves_today") or []):
            lines.append(f"- {mv}")
        if ai_brief.get("do_not_do_today"):
            lines.append(f"- **DO NOT DO TODAY:** {ai_brief['do_not_do_today']}")
        lines.append("")

    lines.append("## 1. Priority Verdicts (Decision Engine)")
    if decisions:
        for d in decisions:
            lines.append(f"- **[{d.get('priority')}] {d.get('category')}** — {d.get('verdict')} (`{d.get('metric')}`)")
    else:
        lines.append("- No active alerts.")

    lines.extend([
        "",
        "## 2. Finance, Cashflow & Ad Runway",
        f"- **Meta Prepaid Balance:** `₹{fin.get('meta_balance_inr', 0):,.2f}` | **Daily Burn:** `₹{fin.get('daily_ad_burn_inr', 0):,.2f}/day` | **Ad Runway:** **`{fin.get('ad_runway_days', '-')} days`**",
        f"- **Today's Click-to-IG-DM:** `{fin.get('today_dms', 0)} DMs` (`₹{fin.get('today_cost_per_dm_inr', 0):,.2f}/DM` on `₹{fin.get('today_spend_inr', 0):,.2f}`)",
        f"- **30d Unit Economics:** Rev `₹{fin_30.get('gross_rev', 0):,.0f}` · Ad Spend `₹{fin_30.get('ad_spend', 0):,.0f}` · CM2 `₹{fin_30.get('cm2', 0):,.0f}` · CM3 `₹{fin_30.get('cm3', 0):,.0f}` · MER `{fin_30.get('mer', 0):.2f}x`",
        f"- **Ready Stock Capital:** `{fin_inv.get('ready_units', 0)} units` · Cost `₹{fin_inv.get('cost_value_inr', 0):,.0f}` · **Retail Value `₹{fin_inv.get('retail_value_inr', 0):,.0f}`**",
        "",
        "## 3. Revenue, Orders, Carts & Daily Delivery Report",
        f"- **Orders Loaded:** `{orders.get('total_orders', 0)}` · Revenue `₹{orders.get('total_rev', 0):,.0f}` (Prepaid `{orders.get('prepaid_pct', 0)}%` / COD `{orders.get('cod_pct', 0)}%`) · COD Call Flags: `{orders.get('cod_call_flag', 0)}`",
        f"- **Daily Delivery Report (Delhivery One):** Attempts `{ndr_td.get('total_attempts', 0)}` · **Successful `{ndr_td.get('successful', 0)}`** · **Failed (NDR) `{ndr_td.get('failed', 0)}`** · Success Rate `{ndr_td.get('success_rate_pct', 0)}%` · Fake Attempts Confirmed `{ndr_sum.get('fake_attempts_detected', 0)}` · Out for Delivery `{ndr_td.get('out_for_delivery', 0)}`",
        f"- **Active Abandoned Carts (<48h):** `{carts.get('active_48h_count', 0)}` (`₹{carts.get('active_48h_value', 0):,.0f}`) · Touches Sent: `{carts.get('touches_sent', 0)}` · Recovered: `₹{carts.get('recovered_inr', 0):,.0f}`",
        "",
        "## 3. Meta Ads, IG & WhatsApp",
        f"- **Meta Balance:** `{m_pri.get('available_funds', 'N/A')}`",
        f"- **Today:** Spend `₹{m_today.get('spend', 0):,.2f}` · Clicks `{m_today.get('clicks', 0)}` · CTR `{m_today.get('ctr', 0)}%` · LPV `{m_today.get('landing_page_view', 0)}` · VC `{m_today.get('view_content', 0)}` · ATC `{m_today.get('add_to_cart', 0)}` · Purchases `{m_today.get('purchase', 0)}`",
        f"- **Last 7d:** Spend `₹{m7.get('spend', 0):,.2f}` · Clicks `{m7.get('clicks', 0)}` → LPV `{m7.get('landing_page_view', 0)}` → VC `{m7.get('view_content', 0)}` → ATC `{m7.get('add_to_cart', 0)}` → IC `{m7.get('initiate_checkout', 0)}` → Purchases `{m7.get('purchase', 0)}`",
        f"- **Instagram (`@{ig.get('username', 'grphx.in')}`):** `{ig.get('followers', 0)}` followers · `{ig.get('media_count', 0)}` posts",
        f"- **WhatsApp (`{wa.get('phone', '')}`):** `{wa.get('status', '')}` · Quality `{wa.get('quality', '')}` · Display Name `{wa.get('name_status', '')}` · Templates `{wa.get('templates_approved', 0)}/{wa.get('templates_total', 0)}`",
        "",
        "## 4. Inventory & Low-Stock Alerts (<2 Ready Units)",
        f"- **Total Ready Units:** `{inv_sum.get('ready_units', 0)}` across `{inv_sum.get('ready_colorways', 0)}` colorways (`{inv_sum.get('soldout_ready_count', 0)}` Sold Out · `{inv_sum.get('lastpiece_ready_count', 0)}` Last Piece)",
    ])
    for item in low_ready:
        lines.append(f"  - `{item.get('severity')}` **{item.get('title')}** — {item.get('color')} / {item.get('size')} (`{item.get('qty')}` left)")

    with open(BRIEF_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    p0s = [d for d in decisions if d.get("priority") == "P0"]
    summary = f"Health {dec.get('health_score', '-')}/100 · {len(p0s)} P0 · 7d Spend ₹{m7.get('spend', 0):,.0f} · {inv_sum.get('lastpiece_ready_count', 0)} last-piece SKUs"
    update_job_status("morning_brief", {
        "last_run": now_ist(),
        "status": "OK",
        "exit_code": 0,
        "summary": summary,
        "brief_path": BRIEF_MD,
    })

    if notify:
        notify_macos("GRPHX Morning Brief Ready", summary)

    print(f"[MORNING_BRIEF] Saved {BRIEF_MD} — {summary}")
    return 0


def show_status():
    st = load_status()
    print(f"GRPHX AUTOPILOT STATUS (updated: {st.get('updated_at') or 'never'})")
    print("-" * 72)
    for k in ("orders", "carts", "ndr_shield", "morning_brief", "sync_all"):
        info = st.get("jobs", {}).get(k)
        if not info:
            print(f"  {k:15s} : NEVER RUN")
        else:
            print(f"  {k:15s} : {info.get('status'):20s} | {info.get('last_run')} | {info.get('summary')}")
    print("-" * 72)
    print("macOS LaunchAgents:")
    uid = os.getuid()
    for lbl in LAUNCH_LABELS:
        try:
            res = subprocess.run(["launchctl", "print", f"gui/{uid}/{lbl}"], capture_output=True, text=True)
            if res.returncode == 0:
                state = "LOADED"
                for line in res.stdout.splitlines():
                    if "state =" in line:
                        state = line.strip()
                        break
                print(f"  {lbl:38s} : ACTIVE ({state})")
            else:
                print(f"  {lbl:38s} : NOT LOADED")
        except PermissionError:
            print(f"  {lbl:38s} : (launchctl restricted in current shell)")


def main():
    ap = argparse.ArgumentParser(description="GRPHX Studio OS Autopilot Orchestrator")
    ap.add_argument("job", choices=["orders", "carts", "ndr_shield", "morning_brief", "sync_all", "status"])
    ap.add_argument("--force", action="store_true", help="Ignore quiet hours for manual test")
    ap.add_argument("--skip-sync", action="store_true", help="For morning_brief: use cached command center state")
    ap.add_argument("--no-notify", action="store_true", help="Disable macOS notification")
    args = ap.parse_args()

    if args.job == "status":
        show_status()
        return
    if args.job == "morning_brief":
        sys.exit(generate_morning_brief(skip_sync=args.skip_sync, notify=not args.no_notify))
    sys.exit(run_job(args.job, force=args.force, notify=not args.no_notify))


if __name__ == "__main__":
    main()
