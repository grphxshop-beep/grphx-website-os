#!/usr/bin/env python3
"""
GRPHX Autonomous Creator Seeding, Collab Post & UGC Pipeline Agent.

Manages:
  1. SQLite Creator Seeding CRM (scratch/creator_seeding/seeding_ledger.db)
  2. Aesthetic & Engagement Vetting Score (anti-fake-follower >=25% views/followers gate)
  3. Luxury Studio Outreach Templates (IG DM, WhatsApp 1-click wa.me, Email, Day-7 Follow-Up)
  4. In-Stock COGS Budget & UGC/Whitelisting Asset Tracker
  5. Markdown Executive Dashboard (scratch/creator_seeding/CREATOR_SEEDING_DASHBOARD.md)

Strictly draft-first: NEVER sends live DMs/WhatsApp/Emails automatically.
"""
import argparse
import csv
import datetime as dt
import os
import sqlite3
import urllib.parse

DB_PATH = "scratch/creator_seeding/seeding_ledger.db"
REPORT_PATH = "scratch/creator_seeding/CREATOR_SEEDING_DASHBOARD.md"

# Physically stocked SKUs eligible for immediate 24-48h seeding dispatch
IN_STOCK_SKUS = {
    "Contrast Stitch Trackpant": {"mrp": 1799, "cogs": 620, "url": "https://www.grphx.in/products/black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit"},
    "Zip-Hem Trackpant": {"mrp": 1799, "cogs": 620, "url": "https://www.grphx.in/products/minimal-black-relaxed-fit-track-pants"},
    "Distressed Cotton Cap": {"mrp": 1699, "cogs": 480, "url": "https://www.grphx.in/products/distressed-cotton-cap"},
    "Double-Strap Crop Top": {"mrp": 1699, "cogs": 490, "url": "https://www.grphx.in/products/double-strap-crop-top"},
    "Artisan Tee": {"mrp": 1099, "cogs": 390, "url": "https://www.grphx.in/products/grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white"},
}

TIER1_CITIES = {"mumbai", "delhi", "new delhi", "ncr", "gurugram", "noida", "bengaluru", "bangalore", "hyderabad", "pune", "chandigarh", "kolkata", "chennai"}

DISCOVERY_QUERIES = [
    ("Mumbai Streetwear & Stylists", "#mumbaistreetwear #streetwearindia #indianstreetwear #fitcheckindia — filter 5K-40K followers, monochrome/minimal grids"),
    ("Delhi NCR & Sneakerheads", "#delhistreetwear #sneakerheadindia #indiansneakerhead #minimalstreetwear — look for wide-leg trouser & sneaker stack creators"),
    ("Bengaluru Editorial & Photographers", "#bangalorefashion #bengalurustreetwear #editorialindia #indiefashionindia — stylists & street photographers"),
    ("Movement Artists & Dancers (All Metros)", "#contemporarydanceindia #hiphopindia #mumbaidancers #delhidancers — ideal for Contrast Stitch / Zip-Hem drape & Double-Strap Crop Top"),
    ("Womenswear Minimal / Sculptural Creators", "#indianfashionblogger #minimalfashionindia #monochromefashion #grwmindia — ideal for Double-Strap Crop Top (Built-In Padding) & Cap"),
    ("Peer Brand Comment/Tag Mining", "Check recent tagged posts & engaged commenters on @bluorng, @almostgods, @jaywalking.in, @huemn_project, @noughtone — high-taste micro-creators already wearing Indian luxury streetwear"),
]

# Starter target archetype slots so the founder can immediately fill real handles & dispatch first 10 kits
STARTER_SLOTS = [
    ("@slot_mum_stylist_01", "Mumbai Stylist #1", "Mumbai", "stylist", 18000, 9500, "Contrast Stitch Trackpant", "L", "template_slot", "Male/Unisex monochrome stylist — pair Contrast Stitch with chunky black sneakers"),
    ("@slot_del_sneaker_02", "Delhi Sneaker Creator #1", "New Delhi", "sneakerhead", 24000, 14000, "Zip-Hem Trackpant", "M", "template_slot", "Focus on rear zip-hem gusset opening over sneakers (5-8s macro clip)"),
    ("@slot_blr_womens_03", "Bengaluru Minimal Creator #1", "Bengaluru", "womenswear", 15000, 8200, "Double-Strap Crop Top", "One Size", "template_slot", "Female minimal/pilates-streetwear creator — highlight no-bra built-in 1.2cm padding"),
    ("@slot_mum_womens_04", "Mumbai Editorial Creator #2", "Mumbai", "womenswear", 21000, 11000, "Double-Strap Crop Top", "One Size", "template_slot", "Black Double-Strap Crop Top + baggy bottoms street styling"),
    ("@slot_del_cap_05", "Delhi Street Photographer #1", "New Delhi", "photographer", 12000, 6800, "Distressed Cotton Cap", "One Size", "template_slot", "Unbranded matte distressed cap — handheld daylight editorial frames"),
    ("@slot_hyd_dancer_06", "Hyderabad Movement Artist #1", "Hyderabad", "dancer", 16500, 12500, "Contrast Stitch Trackpant", "L", "template_slot", "8s concrete stairwell movement loop showing 330 GSM wide-leg drape"),
    ("@slot_pune_fit_07", "Pune Minimal Fit Creator #1", "Pune", "stylist", 9500, 5200, "Artisan Tee", "M", "template_slot", "Dual-tone heavyweight oversized tee fit check (height/size noted)"),
    ("@slot_blr_cap_08", "Bengaluru Unisex Creator #2", "Bengaluru", "stylist", 19000, 9800, "Distressed Cotton Cap", "One Size", "template_slot", "Unisex raw-edged distressed cap styled in monochrome fit"),
]


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS creators (
            handle TEXT PRIMARY KEY,
            name TEXT,
            city TEXT,
            niche TEXT,
            followers INTEGER DEFAULT 0,
            median_views INTEGER DEFAULT 0,
            vet_score INTEGER DEFAULT 0,
            vet_verdict TEXT,
            sku TEXT,
            size TEXT,
            phone TEXT,
            email TEXT,
            code TEXT,
            status TEXT DEFAULT 'vetted',
            shipped_at TEXT,
            tracking TEXT,
            post_url TEXT,
            whitelisted INTEGER DEFAULT 0,
            notes TEXT,
            updated_at TEXT
        )
    """)
    conn.commit()
    # Populate starter blueprint slots only if table is completely empty
    cur = conn.execute("SELECT COUNT(*) FROM creators")
    if cur.fetchone()[0] == 0:
        now = dt.datetime.now().isoformat(timespec="seconds")
        for handle, name, city, niche, fol, views, sku, size, status, notes in STARTER_SLOTS:
            score, verdict = compute_vet_score(city, niche, fol, views)
            code = make_code(name)
            conn.execute("""
                INSERT INTO creators
                (handle, name, city, niche, followers, median_views, vet_score, vet_verdict, sku, size, phone, email, code, status, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, ?, ?)
            """, (handle, name, city, niche, fol, views, score, verdict, sku, size, code, status, notes, now))
        conn.commit()
    return conn


def make_code(name):
    clean = "".join(ch for ch in (name or "GRPHX").upper() if ch.isalpha())[:6]
    return f"{clean or 'GRPHX'}10"


def compute_vet_score(city, niche, followers, median_views):
    score = 0
    # 1. Views/Followers ratio (40 pts — anti-fake-follower gate)
    ratio = (median_views / followers) if followers > 0 else 0.0
    if ratio >= 0.60:
        score += 40
    elif ratio >= 0.35:
        score += 32
    elif ratio >= 0.25:
        score += 24
    else:
        score += 5

    # 2. Follower sweet spot 5K-45K (25 pts)
    if 5000 <= followers <= 45000:
        score += 25
    elif 2500 <= followers < 5000 or 45000 < followers <= 100000:
        score += 18
    else:
        score += 10

    # 3. Tier-1 metro match (20 pts)
    if (city or "").strip().lower() in TIER1_CITIES:
        score += 20
    else:
        score += 10

    # 4. High-intent streetwear niche (15 pts)
    if (niche or "").strip().lower() in {"stylist", "sneakerhead", "womenswear", "dancer", "photographer", "streetwear"}:
        score += 15
    else:
        score += 8

    if ratio < 0.25 and followers > 0:
        verdict = "REJECT (LOW VIEWS/FOLLOWER)"
    elif score >= 80:
        verdict = "PRIORITY SEED"
    elif score >= 65:
        verdict = "APPROVED"
    else:
        verdict = "REVIEW"
    return score, verdict


def build_dm_copy(row):
    name = row["name"].split()[0] if row["name"] and not row["handle"].startswith("@slot_") else "[Name]"
    sku = row["sku"] or "Contrast Stitch Trackpant"
    code = row["code"] or "GRPHX10"
    return (
        f"Hey {name} — really like the restraint and framing on your feed. "
        f"We’re building GRPHX (www.grphx.in), an architectural luxury streetwear house out of India. "
        f"We’d love to send you our {sku} (physically in stock — dispatches in 48h) with zero upfront strings; "
        f"if you love the weight and fit, we’d love to do a monochrome IG Collab Post together + set up your private code ({code}). "
        f"Can I send a piece across this week? Just reply with your size & address."
    )


def build_followup_copy(row, days_since):
    name = row["name"].split()[0] if row["name"] else "there"
    sku = row["sku"] or "your GRPHX piece"
    return (
        f"Hey {name} — hope the {sku} landed cleanly and you’re loving the fit. "
        f"No rush at all, just checking in on sizing — whenever you shoot a quick daylight fit frame or Reel, "
        f"invite @grphx.in as collaborator so we can feature you on our grid and PDP fit archive."
    )


def build_wa_link(phone, text):
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if not digits:
        return ""
    if len(digits) == 10:
        digits = "91" + digits
    return f"https://wa.me/{digits}?text={urllib.parse.quote(text)}"


def render_report(conn):
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM creators ORDER BY CASE status WHEN 'shipped' THEN 1 WHEN 'confirmed' THEN 2 WHEN 'outreach_sent' THEN 3 WHEN 'vetted' THEN 4 WHEN 'posted' THEN 5 WHEN 'whitelisted' THEN 6 ELSE 7 END, vet_score DESC").fetchall()

    real_rows = [r for r in rows if not r["handle"].startswith("@slot_")]
    slot_rows = [r for r in rows if r["handle"].startswith("@slot_")]

    shipped_cogs = sum(IN_STOCK_SKUS.get(r["sku"], {}).get("cogs", 550) + 140 for r in real_rows if r["status"] in ("shipped", "posted", "whitelisted"))
    planned_cogs = sum(IN_STOCK_SKUS.get(r["sku"], {}).get("cogs", 550) + 140 for r in (real_rows if real_rows else slot_rows))
    posted_cnt = sum(1 for r in real_rows if r["status"] in ("posted", "whitelisted"))
    whitelisted_cnt = sum(1 for r in real_rows if r["whitelisted"])

    today = dt.date.today()
    overdue = []
    for r in real_rows:
        if r["status"] == "shipped" and r["shipped_at"]:
            try:
                sd = dt.date.fromisoformat(r["shipped_at"][:10])
                days = (today - sd).days
                if days >= 7:
                    overdue.append((r, days))
            except ValueError:
                pass

    lines = [
        f"# GRPHX — Creator Seeding & UGC Pipeline Dashboard ({today.isoformat()})",
        "",
        "## 1. Pipeline Snapshot",
        f"- **Active Real Creators in CRM:** `{len(real_rows)}` *(plus `{len(slot_rows)}` starter metro archetype slots ready to fill)*",
        f"- **Collab Posts Delivered:** `{posted_cnt}` · **Meta Whitelisted for Paid Ads:** `{whitelisted_cnt}`",
        f"- **Actual Seeding Cost Spent (COGS + ₹140 ship):** `₹{shipped_cogs:,}`",
        f"- **Estimated Batch-1 Budget (8–10 Metro Kits):** `₹{planned_cogs:,}` *(zero creator cash fees — pure product COGS + shipping)*",
        f"- **Overdue Post-Shipment Follow-Ups (>=7 days):** `{len(overdue)}`",
        "",
        "## 2. Batch-1 Target Seeding Roster (In-Stock 48h Dispatch SKUs)",
        "| Handle | City | Niche | Followers | Med Views (Ratio) | Score | SKU (Size) | Status |",
        "|---|---|---|---:|---:|---:|---|---|",
    ]
    display_rows = real_rows if real_rows else slot_rows
    for r in display_rows:
        ratio = (100.0 * r["median_views"] / r["followers"]) if r["followers"] else 0.0
        lines.append(
            f"| `{r['handle']}` ({r['name']}) | {r['city']} | {r['niche']} | {r['followers']:,} | "
            f"{r['median_views']:,} ({ratio:.0f}%) | **{r['vet_score']}** | {r['sku']} ({r['size']}) | `{r['status']}` |"
        )

    lines.extend([
        "",
        "## 3. Ready-to-Send Luxury Outreach Scripts (Copy-Paste / Zero Spam)",
        "",
        "### Template A — Instagram DM (In-Stock Hero Seeding)",
        "```text",
        "Hey [Name] — really like the restraint and framing on your feed. We're building GRPHX (www.grphx.in), an architectural luxury streetwear label out of India.",
        "",
        "We'd love to send you our [Contrast Stitch Trackpant / Zip-Hem Trackpant / Distressed Cotton Cap / Double-Strap Crop Top] — physically in stock and dispatches in 48h. Zero upfront strings; if you love the weight and silhouette, we'd love to do a monochrome IG Collab Post together + feature your fit frame on our product page with your private code ([NAME10]).",
        "",
        "Can I send a piece across this week? Just drop your size & address.",
        "```",
        "",
        "### Template B — Shortlist Discovery Playbook (How to Fill All 8 Slots in 20 Minutes)",
    ])
    for title, query in DISCOVERY_QUERIES:
        lines.append(f"- **{title}:** {query}")

    if overdue:
        lines.extend(["", "## 4. Overdue Post-Shipment Follow-Ups (>=7 Days)"])
        for r, days in overdue:
            msg = build_followup_copy(r, days)
            wa = build_wa_link(r["phone"], msg)
            link_part = f" · [1-Click WhatsApp]({wa})" if wa else ""
            lines.append(f"- **`{r['handle']}`** ({r['sku']}, shipped {days}d ago){link_part}\n  > {msg}")

    if real_rows:
        lines.extend(["", "## 5. Personalized Outreach Drafts (Active CRM Creators)"])
        for r in real_rows:
            if r["status"] in ("vetted", "outreach_sent"):
                dm = build_dm_copy(r)
                wa = build_wa_link(r["phone"], dm)
                wa_part = f" · [1-Click WhatsApp Invite]({wa})" if wa else ""
                lines.append(f"- **`{r['handle']}`** (`{r['sku']}` · `{r['vet_verdict']}`){wa_part}\n  > {dm}")

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"REPORT SAVED: {REPORT_PATH}")
    print(f"SUMMARY: {len(real_rows)} real creators | {len(slot_rows)} target slots | Est Batch-1 Cost Rs{planned_cogs:,} | Overdue followups: {len(overdue)}")


def main():
    ap = argparse.ArgumentParser(description="GRPHX Creator Seeding & UGC Pipeline Agent")
    ap.add_argument("--report", action="store_true", help="Generate Markdown seeding dashboard")
    ap.add_argument("--add", action="store_true", help="Add or update a creator candidate")
    ap.add_argument("--update", default="", help="Update status of existing creator @handle")
    ap.add_argument("--followups", action="store_true", help="Print overdue Day-7+ follow-ups")
    ap.add_argument("--discover-queries", action="store_true", help="Print creator discovery queries")
    ap.add_argument("--handle", default="")
    ap.add_argument("--name", default="")
    ap.add_argument("--city", default="Mumbai")
    ap.add_argument("--niche", default="stylist")
    ap.add_argument("--followers", type=int, default=0)
    ap.add_argument("--median-views", type=int, default=0)
    ap.add_argument("--sku", default="Contrast Stitch Trackpant")
    ap.add_argument("--size", default="M")
    ap.add_argument("--phone", default="")
    ap.add_argument("--email", default="")
    ap.add_argument("--status", default="vetted")
    ap.add_argument("--tracking", default="")
    ap.add_argument("--post-url", default="")
    ap.add_argument("--notes", default="")
    args = ap.parse_args()

    conn = init_db()
    now = dt.datetime.now().isoformat(timespec="seconds")

    if args.discover_queries:
        for t, q in DISCOVERY_QUERIES:
            print(f"- {t}: {q}")
        return

    if args.add:
        handle = args.handle if args.handle.startswith("@") else f"@{args.handle}"
        score, verdict = compute_vet_score(args.city, args.niche, args.followers, args.median_views)
        code = make_code(args.name or handle[1:])
        conn.execute("""
            INSERT INTO creators (handle, name, city, niche, followers, median_views, vet_score, vet_verdict, sku, size, phone, email, code, status, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(handle) DO UPDATE SET
              name=excluded.name, city=excluded.city, niche=excluded.niche,
              followers=excluded.followers, median_views=excluded.median_views,
              vet_score=excluded.vet_score, vet_verdict=excluded.vet_verdict,
              sku=excluded.sku, size=excluded.size, phone=excluded.phone, email=excluded.email,
              notes=excluded.notes, updated_at=excluded.updated_at
        """, (handle, args.name or handle[1:], args.city, args.niche, args.followers, args.median_views, score, verdict, args.sku, args.size, args.phone, args.email, code, args.status, args.notes, now))
        conn.commit()
        print(f"SAVED CREATOR: {handle} | Score={score}/100 ({verdict}) | Code={code}")

    if args.update:
        handle = args.update if args.update.startswith("@") else f"@{args.update}"
        shipped_at = dt.date.today().isoformat() if args.status == "shipped" else None
        conn.execute("""
            UPDATE creators
            SET status = ?,
                size = COALESCE(NULLIF(?, ''), size),
                tracking = COALESCE(NULLIF(?, ''), tracking),
                post_url = COALESCE(NULLIF(?, ''), post_url),
                shipped_at = COALESCE(?, shipped_at),
                whitelisted = CASE WHEN ? = 'whitelisted' THEN 1 ELSE whitelisted END,
                updated_at = ?
            WHERE handle = ?
        """, (args.status, args.size, args.tracking, args.post_url, shipped_at, args.status, now, handle))
        conn.commit()
        print(f"UPDATED: {handle} -> {args.status}")

    render_report(conn)


if __name__ == "__main__":
    main()
