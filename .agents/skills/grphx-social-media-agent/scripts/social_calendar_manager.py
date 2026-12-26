#!/usr/bin/env python3
"""
GRPHX Weekly Multi-Platform Content Calendar Manager
Manages scratch/social_reports/weekly_calendar_current.json and renders Markdown schedule.
"""

import argparse
import datetime
import json
import os

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
CAL_JSON = os.path.join(ROOT, "scratch", "social_reports", "weekly_calendar_current.json")
CAL_MD = os.path.join(ROOT, "scratch", "social_reports", "WEEKLY_SOCIAL_CALENDAR.md")


def load_cal():
    if not os.path.exists(CAL_JSON):
        raise FileNotFoundError(f"Calendar not found at {CAL_JSON}")
    return json.load(open(CAL_JSON))


def save_cal(data):
    os.makedirs(os.path.dirname(CAL_JSON), exist_ok=True)
    with open(CAL_JSON, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def render_md(data):
    lines = [
        f"# GRPHX Multi-Platform Social Calendar ({data.get('week_label')})",
        f"> **Goal:** {data.get('goal')}",
        "",
        "| ID | Day & Time (IST) | Platforms | Format | Asset / Shoot | Status |",
        "| :---: | :--- | :--- | :--- | :--- | :---: |",
    ]
    for s in data.get("slots", []):
        lines.append(
            f"| `{s['id']}` | **{s['day']} · {s['date']}** · `{s['time_ist']}` | {s['platforms']} | {s['format']} | {s['asset_label']} | **{s['status']}** |"
        )
    lines.append("")
    lines.append("## Copy-Paste Captions, Stickers & Asset Paths")
    for s in data.get("slots", []):
        lines.extend([
            f"### `{s['id']}` — {s['day']} ({s['date']}) · {s['time_ist']} · {s['title']}",
            f"- **Platforms:** {s['platforms']} | **Format:** {s['format']} | **Status:** `{s['status']}`",
            f"- **Asset:** `{s['asset_path']}`",
            f"- **Goal / Signal:** {s['signal_goal']}",
            f"- **Stickers / Notes:** {s['notes']}",
            "```text",
            s["caption"],
            "```",
            "",
        ])
    with open(CAL_MD, "w") as f:
        f.write("\n".join(lines))
    return CAL_MD


def main():
    ap = argparse.ArgumentParser(description="GRPHX Social Calendar Manager")
    ap.add_argument("--week", action="store_true", help="Print full week summary")
    ap.add_argument("--today", action="store_true", help="Print today's slots only")
    ap.add_argument("--mark-posted", metavar="SLOT_ID", help="Mark a slot ID as POSTED")
    ap.add_argument("--render", action="store_true", help="Re-render Markdown calendar")
    args = ap.parse_args()

    data = load_cal()
    if args.mark_posted:
        found = False
        for s in data["slots"]:
            if s["id"] == args.mark_posted:
                s["status"] = "POSTED"
                s["posted_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
                found = True
        if not found:
            raise SystemExit(f"Slot ID not found: {args.mark_posted}")
        save_cal(data)
        render_md(data)
        print(f"Marked {args.mark_posted} as POSTED.")
        return

    if args.render:
        p = render_md(data)
        print(f"Rendered Markdown calendar: {p}")

    today_str = datetime.date.today().isoformat()
    slots = [s for s in data["slots"] if (not args.today or s["date"] == today_str)]
    if not slots:
        print(f"No slots scheduled for {today_str}.")
        return

    for s in slots:
        print(f"[{s['status']}] {s['id']} | {s['day']} {s['date']} {s['time_ist']} | {s['platforms']} | {s['title']}")
        print(f"    Asset: {s['asset_path']}")


if __name__ == "__main__":
    main()
