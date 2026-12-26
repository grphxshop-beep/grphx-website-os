#!/usr/bin/env python3
"""
GRPHX Autonomous Full-Funnel Weekly Growth Command Center (v2 Orchestrator).

Runs all 6 GRPHX growth modules in one command:
  1. Meta Ads Insights pull (live API if token in .env.meta, --csv, or cached latest_insights.json)
  2. Paid Diagnostics + 30/60/90-Day Blended MER & Contribution Profit Forecast
  3. Live Shopify Storefront Catalog & Ad-Readiness Audit (16 THE RESET SKUs)
  4. Official Instagram Graph API Organic Insights (@grphx.in — Views, Shares, Watch Time, Best Hours)
  5. Competitor Outlier Radar (Global + India Ad Library & Viral Reels via Apify or Zero-Key Board)
  6. Weekly Content, Posting, Collab & Meta Andromeda Budget Plans

Writes the unified executive dashboard:
  scratch/meta_reports/GRPHX_WEEKLY_GROWTH_DASHBOARD.md
"""
import argparse
import datetime as dt
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def run_step(cmd, allow_fail=False):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 and not allow_fail:
        raise RuntimeError(f"Command failed ({' '.join(cmd)}):\n{proc.stderr}\n{proc.stdout}")
    return proc.returncode, proc.stdout, proc.stderr


def load_text(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


def main():
    ap = argparse.ArgumentParser(description="Run GRPHX Autonomous Weekly Growth Command Center (v2)")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--csv", default="")
    ap.add_argument("--live-apify", action="store_true", help="Run live Apify competitor scrape if APIFY_API_TOKEN is configured")
    ap.add_argument("--monthly-budget", type=float, default=35000.0)
    ap.add_argument("--aov", type=float, default=2600.0)
    ap.add_argument("--cogs-pct", type=float, default=35.0)
    ap.add_argument("--cod-pct", type=float, default=25.0)
    ap.add_argument("--rto-pct", type=float, default=15.0)
    ap.add_argument("--repeat-rev-pct", type=float, default=20.0)
    ap.add_argument("--skip-network", action="store_true", help="Skip live HTTP calls when running offline")
    ap.add_argument("--out", default="scratch/meta_reports/GRPHX_WEEKLY_GROWTH_DASHBOARD.md")
    args = ap.parse_args()

    os.makedirs("scratch/meta_reports", exist_ok=True)
    sections = [
        f"# GRPHX — Autonomous Weekly Growth Command Center ({dt.date.today().isoformat()})",
        "",
        "> **Brand North Star:** International luxury streetwear operating from India (`www.grphx.in` · `@grphx.in`).  ",
        "> **Generated Action Pack:** [Weekly Content & Collab Plan](./WEEKLY_CONTENT_AND_COLLAB_PLAN.md) · [Ad Budget & Andromeda Plan](./AD_BUDGET_AND_ANDROMEDA_PLAN.md) · [Competitor Outlier Radar](./competitor_outlier_radar.md) · [IG Organic Insights](./ig_organic_latest.md)",
        "",
    ]

    # 1. Meta Ads Insights (CSV -> Live API -> Existing cached insights -> Simulation)
    has_meta_input = False
    if args.csv:
        run_step([sys.executable, os.path.join(SCRIPT_DIR, "meta_pull_insights.py"), "--csv", args.csv])
        has_meta_input = True
    elif os.path.exists(".env.meta") and not args.skip_network:
        rc, _, _ = run_step([sys.executable, os.path.join(SCRIPT_DIR, "meta_pull_insights.py"), "--days", str(args.days)], allow_fail=True)
        if rc == 0 and os.path.exists("scratch/meta_reports/latest_insights.json"):
            has_meta_input = True
    if not has_meta_input and os.path.exists("scratch/meta_reports/latest_insights.json"):
        has_meta_input = True

    # 2. Meta Ads Diagnostics + Blended MER Forecast
    diag_cmd = [
        sys.executable, os.path.join(SCRIPT_DIR, "meta_diagnose_and_forecast.py"),
        "--monthly-budget", str(args.monthly_budget),
        "--aov", str(args.aov),
        "--cogs-pct", str(args.cogs_pct),
        "--cod-pct", str(args.cod_pct),
        "--rto-pct", str(args.rto_pct),
        "--repeat-rev-pct", str(args.repeat_rev_pct),
        "--out", "scratch/meta_reports/latest_report.md",
    ]
    if has_meta_input:
        diag_cmd.extend(["--input", "scratch/meta_reports/latest_insights.json"])
    else:
        diag_cmd.append("--simulate")
    run_step(diag_cmd)

    # 3. Live Shopify Storefront Catalog & Video Readiness Audit
    if not args.skip_network:
        run_step([sys.executable, os.path.join(SCRIPT_DIR, "shopify_catalog_audit.py")], allow_fail=True)

    # 4. Instagram Organic Insights (@grphx.in)
    run_step([sys.executable, os.path.join(SCRIPT_DIR, "ig_organic_insights.py")], allow_fail=True)

    # 5. Competitor Outlier Radar (preserve live Apify scrape from today unless --live-apify requested)
    radar_path = "scratch/meta_reports/competitor_outlier_radar.md"
    if args.live_apify and not args.skip_network:
        run_step([sys.executable, os.path.join(SCRIPT_DIR, "competitor_outlier_radar.py"), "--live"], allow_fail=True)
    elif not os.path.exists(radar_path):
        run_step([sys.executable, os.path.join(SCRIPT_DIR, "competitor_outlier_radar.py")], allow_fail=True)

    # 6. Weekly Content, Collab & Meta Andromeda Budget Plans
    run_step([sys.executable, os.path.join(SCRIPT_DIR, "weekly_content_and_budget_planner.py")], allow_fail=True)

    # 7. Auto-Build Interactive Visual HTML Executive Dashboard
    run_step([sys.executable, os.path.join(SCRIPT_DIR, "render_dashboard_html.py")], allow_fail=True)

    # Assemble Executive Dashboard
    for path in [
        "scratch/meta_reports/AD_BUDGET_AND_ANDROMEDA_PLAN.md",
        "scratch/meta_reports/WEEKLY_CONTENT_AND_COLLAB_PLAN.md",
        "scratch/meta_reports/ig_organic_latest.md",
        "scratch/meta_reports/competitor_outlier_radar.md",
        "scratch/meta_reports/latest_report.md",
        "scratch/meta_reports/shopify_ad_readiness.md",
    ]:
        txt = load_text(path)
        if txt:
            sections.append(txt)
            sections.append("\n---\n")

    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(sections))
    print(f"GRPHX AUTONOMOUS GROWTH DASHBOARD READY: {args.out}")


if __name__ == "__main__":
    main()
