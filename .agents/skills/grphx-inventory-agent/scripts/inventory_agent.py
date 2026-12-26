#!/usr/bin/env python3
"""
GRPHX Autonomous Inventory Management, Low-Stock (<2) Alerts &
Best-Seller Per-Size (S/M/L/XL) Reorder Quantity Forecasting Agent.

- Pulls live product & variant inventory from Shopify Admin GraphQL
- Pulls 90-day order history + recent abandoned checkouts for real size velocity
- Flags every active variant with stock < threshold (default: 2 -> 0 SOLD OUT, 1 LAST PIECE)
- Ranks best sellers and calculates exact per-size reorder quantities (S / M / L / XL / ...)
  blending real historical size sales with the Indian Streetwear size curve, minus current stock
- Saves daily snapshots in SQLite (inventory_history.db) + Markdown PO report
"""

import argparse
import collections
import datetime
import json
import math
import os
import re
import sqlite3
import urllib.error
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
DATA_DIR = os.path.join(ROOT, "scratch", "inventory_reports")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "inventory_history.db")
REPORT_MD = os.path.join(DATA_DIR, "INVENTORY_STOCK_AND_REORDER_REPORT.md")
LATEST_JSON = os.path.join(DATA_DIR, "inventory_latest.json")
SHOPIFY_API_VERSION = "2025-01"

# Indian Streetwear Size Curve Weights (dynamically normalized per garment's available size run)
STREETWEAR_SIZE_WEIGHTS = {
    "XS": 0.08,
    "S": 0.15,
    "M": 0.30,
    "L": 0.35,
    "XL": 0.20,
    "2XL": 0.08,
    "XXL": 0.08,
    "3XL": 0.04,
    "ONE SIZE": 1.00,
    "ONE SIZE (F)": 1.00,
    "F": 1.00,
}

CANONICAL_SIZE_ORDER = ["XS", "S", "M", "L", "XL", "2XL", "XXL", "3XL", "ONE SIZE", "ONE SIZE (F)", "F"]


def load_env():
    env = {}
    for fname in [".env.shopify", ".env.meta"]:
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
        CREATE TABLE IF NOT EXISTS snapshots (
            snapshot_date TEXT,
            product_handle TEXT,
            variant_id TEXT,
            size_label TEXT,
            color_label TEXT,
            sku TEXT,
            qty INTEGER,
            price_inr REAL,
            is_preorder INTEGER,
            PRIMARY KEY (snapshot_date, variant_id)
        )
    """)
    conn.commit()
    return conn


def get_shopify_token(shop, env):
    if env.get("SHOPIFY_ADMIN_TOKEN"):
        return env["SHOPIFY_ADMIN_TOKEN"], None
    cid = env.get("SHOPIFY_CLIENT_ID", "")
    csec = env.get("SHOPIFY_CLIENT_SECRET", "")
    if not cid or not csec:
        return "", "Missing SHOPIFY_CLIENT_ID / SHOPIFY_CLIENT_SECRET in .env.shopify"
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
        return "", f"Shopify OAuth HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:220]}"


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
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def normalize_size(raw):
    if not raw:
        return "ONE SIZE"
    s = raw.strip().upper()
    if s in ("DEFAULT TITLE", "DEFAULT", "OS", "FREE SIZE", "FREE"):
        return "ONE SIZE"
    # Extract size token if compound like "Black / L"
    for part in [p.strip() for p in re.split(r"[/|,-]", s)]:
        if part in STREETWEAR_SIZE_WEIGHTS or re.match(r"^(XS|S|M|L|XL|2XL|XXL|3XL)$", part):
            return part
    return s


def extract_size_color(variant):
    size = ""
    color = ""
    for opt in (variant.get("selectedOptions") or []):
        n = (opt.get("name") or "").strip().lower()
        v = (opt.get("value") or "").strip()
        if "size" in n:
            size = normalize_size(v)
        elif "color" in n or "colour" in n:
            color = v.strip()
    if not size:
        size = normalize_size(variant.get("title") or "")
    return size, color or "Default"


def size_sort_key(s):
    su = s.upper()
    return (CANONICAL_SIZE_ORDER.index(su), su) if su in CANONICAL_SIZE_ORDER else (99, su)


def fetch_inventory_and_sales(env, days_sales=90):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok, err = get_shopify_token(shop, env)
    if err or not tok:
        return None, None, None, err

    # 1. Fetch all products & variants with live inventory
    prod_q = """
    query($cursor: String) {
      products(first: 50, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        edges {
          node {
            id
            title
            handle
            status
            tags
            productType
            variants(first: 50) {
              edges {
                node {
                  id
                  title
                  sku
                  price
                  inventoryQuantity
                  inventoryPolicy
                  selectedOptions { name value }
                  inventoryItem {
                    tracked
                    unitCost { amount }
                  }
                }
              }
            }
          }
        }
      }
    }
    """
    products = []
    cursor = None
    while True:
        res = shopify_graphql(shop, tok, prod_q, {"cursor": cursor})
        if res.get("errors"):
            return None, None, None, f"Shopify Products GraphQL error: {res['errors'][0].get('message')}"
        pdata = (res.get("data") or {}).get("products") or {}
        for edge in pdata.get("edges", []):
            products.append(edge["node"])
        pi = pdata.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            break
        cursor = pi.get("endCursor")

    # 2. Fetch orders over last `days_sales` days for velocity & real size curve
    since_90 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_sales)).strftime("%Y-%m-%dT%H:%M:%SZ")
    since_30_dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)

    ord_q = """
    query($q: String!, $cursor: String) {
      orders(first: 100, query: $q, after: $cursor, sortKey: CREATED_AT, reverse: true) {
        pageInfo { hasNextPage endCursor }
        edges {
          node {
            id
            name
            createdAt
            cancelledAt
            lineItems(first: 20) {
              edges {
                node {
                  title
                  variantTitle
                  quantity
                  originalUnitPriceSet { shopMoney { amount } }
                  product { handle }
                  variant { id }
                }
              }
            }
          }
        }
      }
    }
    """
    sales_90 = collections.defaultdict(lambda: {"units": 0, "rev": 0.0, "sizes": collections.Counter()})
    sales_30 = collections.defaultdict(lambda: {"units": 0, "rev": 0.0, "sizes": collections.Counter()})
    cursor = None
    while True:
        res = shopify_graphql(shop, tok, ord_q, {"q": f"created_at:>={since_90}", "cursor": cursor})
        if res.get("errors"):
            break
        odata = (res.get("data") or {}).get("orders") or {}
        for edge in odata.get("edges", []):
            o = edge["node"]
            if o.get("cancelledAt"):
                continue
            try:
                odt = datetime.datetime.fromisoformat(o["createdAt"].replace("Z", "+00:00"))
            except Exception:
                odt = datetime.datetime.now(datetime.timezone.utc)
            is_30 = odt >= since_30_dt
            for li_e in ((o.get("lineItems") or {}).get("edges") or []):
                li = li_e["node"]
                handle = ((li.get("product") or {}).get("handle")) or ""
                if not handle:
                    continue
                qty = int(li.get("quantity") or 0)
                unit_p = float(((li.get("originalUnitPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0)
                sz = normalize_size(li.get("variantTitle") or "")
                sales_90[handle]["units"] += qty
                sales_90[handle]["rev"] += qty * unit_p
                sales_90[handle]["sizes"][sz] += qty
                if is_30:
                    sales_30[handle]["units"] += qty
                    sales_30[handle]["rev"] += qty * unit_p
                    sales_30[handle]["sizes"][sz] += qty
        pi = odata.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            break
        cursor = pi.get("endCursor")

    # 3. Fetch abandoned checkouts for unmet demand signal
    ab_demand = collections.defaultdict(collections.Counter)
    ab_q = """
    {
      abandonedCheckouts(first: 50, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            lineItems(first: 10) {
              edges {
                node {
                  title
                  variantTitle
                  quantity
                  product { handle }
                }
              }
            }
          }
        }
      }
    }
    """
    try:
        ab_res = shopify_graphql(shop, tok, ab_q)
        for edge in (((ab_res.get("data") or {}).get("abandonedCheckouts") or {}).get("edges") or []):
            for li_e in ((edge["node"].get("lineItems") or {}).get("edges") or []):
                li = li_e["node"]
                handle = ((li.get("product") or {}).get("handle")) or ""
                if handle:
                    sz = normalize_size(li.get("variantTitle") or "")
                    ab_demand[handle][sz] += int(li.get("quantity") or 1)
    except Exception:
        pass

    return products, {"30d": sales_30, "90d": sales_90}, ab_demand, None


def compute_size_reorder(size_stock, sold_90_sizes, sold_30_units, sold_90_units, ab_sizes, cover_days=45, min_batch=20, threshold=2):
    """
    Calculate recommended reorder quantity per size:
    - Blends real historical GRPHX size shares (when >= 8 units sold) with Indian Streetwear curve
    - Computes target stock for `cover_days` (with sensible min batch for low-stock / best-selling SKUs)
    - Subtracts current stock on hand per size so slow/full sizes aren't over-ordered
    """
    sizes = sorted(size_stock.keys(), key=size_sort_key)
    if not sizes:
        return {}, 0, "NO_VARIANTS"

    # Base benchmark weights normalized to this product's exact available sizes
    base_w = {s: STREETWEAR_SIZE_WEIGHTS.get(s.upper(), 0.20) for s in sizes}
    base_sum = sum(base_w.values()) or 1.0
    base_share = {s: base_w[s] / base_sum for s in sizes}

    # Combine historical order size counts + 0.5x abandoned cart size counts
    hist_counts = {s: sold_90_sizes.get(s, 0) + 0.5 * ab_sizes.get(s, 0) for s in sizes}
    hist_total = sum(hist_counts.values())

    if hist_total >= 8:
        hist_share = {s: hist_counts[s] / hist_total for s in sizes}
        # Weight real data up to 75% as sample size grows
        alpha = min(0.75, hist_total / 24.0)
        final_share = {s: alpha * hist_share[s] + (1.0 - alpha) * base_share[s] for s in sizes}
        curve_source = f"Blended ({int(alpha * 100)}% GRPHX sales + {int((1 - alpha) * 100)}% Streetwear curve)"
    elif hist_total > 0:
        hist_share = {s: hist_counts[s] / hist_total for s in sizes}
        alpha = 0.25
        final_share = {s: alpha * hist_share[s] + (1.0 - alpha) * base_share[s] for s in sizes}
        curve_source = "Streetwear curve + early GRPHX demand"
    else:
        final_share = base_share
        curve_source = "Indian Streetwear curve (S15/M30/L35/XL20)"

    # Velocity-based target inventory for `cover_days` (30d sales + 15d production buffer)
    daily_vel_30 = sold_30_units / 30.0
    daily_vel_90 = sold_90_units / 90.0
    effective_daily = max(daily_vel_30, daily_vel_90 * 0.9)
    vel_target_total = math.ceil(effective_daily * cover_days)

    # Ensure sensible reorder batch size when any core variant is < threshold
    any_low = any(q < threshold for q in size_stock.values())
    if len(sizes) == 1:
        target_total = max(vel_target_total, min_batch if any_low else 0)
    else:
        target_total = max(vel_target_total, min_batch if any_low else 0)

    reorder_by_size = {}
    for s in sizes:
        target_s = max(2 if size_stock[s] < threshold else 0, round(target_total * final_share[s]))
        need_s = max(0, target_s - max(0, size_stock[s]))
        reorder_by_size[s] = int(need_s)

    total_reorder = sum(reorder_by_size.values())
    return reorder_by_size, total_reorder, curve_source


def main():
    ap = argparse.ArgumentParser(description="GRPHX Inventory & Best-Seller Size Reorder Agent")
    ap.add_argument("--threshold", type=int, default=2, help="Low-stock alert threshold (default: < 2 units)")
    ap.add_argument("--cover-days", type=int, default=45, help="Target days of stock cover including lead time (default: 45)")
    ap.add_argument("--min-batch", type=int, default=20, help="Minimum total batch size across S-XL when restocking (default: 20)")
    args = ap.parse_args()

    env = load_env()
    conn = init_db()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")

    products, sales, ab_demand, err = fetch_inventory_and_sales(env)
    if err:
        print(f"[ERR] {err}")
        return

    low_ready = []
    low_preorder = []
    catalog_rows = []

    for p in products:
        if (p.get("status") or "").upper() != "ACTIVE":
            continue
        handle = p["handle"]
        title = p["title"]
        tags_lower = [t.lower() for t in (p.get("tags") or [])]
        is_preorder = ("pre-order" in tags_lower) or ("preorder" in tags_lower) or ("coming-soon" in tags_lower)

        # Group by color (if multi-color) or single product group
        color_groups = collections.defaultdict(lambda: {"sizes": {}, "prices": [], "costs": [], "skus": {}})
        for ve in ((p.get("variants") or {}).get("edges") or []):
            v = ve["node"]
            sz, col = extract_size_color(v)
            qty = int(v.get("inventoryQuantity") or 0)
            price = float(v.get("price") or 0)
            cost_amt = (((v.get("inventoryItem") or {}).get("unitCost")) or {}).get("amount")
            cost = float(cost_amt) if cost_amt is not None else 0.0
            tracked = bool((v.get("inventoryItem") or {}).get("tracked", True))
            vid = str(v["id"]).split("/")[-1]
            sku = v.get("sku") or ""

            # Save daily snapshot in SQLite
            conn.execute(
                """INSERT OR REPLACE INTO snapshots
                   (snapshot_date, product_handle, variant_id, size_label, color_label, sku, qty, price_inr, is_preorder)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (today_str, handle, vid, sz, col, sku, qty, price, 1 if is_preorder else 0),
            )

            color_groups[col]["sizes"][sz] = color_groups[col]["sizes"].get(sz, 0) + qty
            color_groups[col]["prices"].append(price)
            if cost > 0:
                color_groups[col]["costs"].append(cost)
            color_groups[col]["skus"][sz] = sku

            if tracked and qty < args.threshold:
                alert_row = {
                    "title": title,
                    "handle": handle,
                    "color": col,
                    "size": sz,
                    "qty": qty,
                    "price": price,
                    "severity": "SOLD OUT (0)" if qty <= 0 else f"LAST PIECE ({qty})",
                    "is_preorder": is_preorder,
                }
                if is_preorder:
                    low_preorder.append(alert_row)
                else:
                    low_ready.append(alert_row)

        s30 = sales["30d"][handle]
        s90 = sales["90d"][handle]
        ab_sz = ab_demand[handle]
        ab_total = sum(ab_sz.values())
        num_colors = max(1, len(color_groups))

        for col, cg in sorted(color_groups.items()):
            col_sizes = dict(cg["sizes"])
            col_prices = cg["prices"]
            col_costs = cg["costs"]
            avg_price = (sum(col_prices) / len(col_prices)) if col_prices else 0.0
            avg_cost = (sum(col_costs) / len(col_costs)) if col_costs else 0.0
            total_stock = sum(col_sizes.values())
            low_sizes = [sz for sz, q in sorted(col_sizes.items(), key=lambda kv: size_sort_key(kv[0])) if q < args.threshold]
            broken_core = any(col_sizes.get(cs, 99) < args.threshold for cs in ("M", "L") if cs in col_sizes)

            # Split product sales evenly across colorways when colorway-level order meta isn't split
            c_sold_30 = round(s30["units"] / num_colors)
            c_sold_90 = round(s90["units"] / num_colors)
            reorder_map, reorder_total, curve_src = compute_size_reorder(
                col_sizes,
                s90["sizes"],
                c_sold_30,
                c_sold_90,
                ab_sz,
                cover_days=args.cover_days,
                min_batch=args.min_batch if len(col_sizes) > 1 else max(5, args.min_batch // 2),
                threshold=args.threshold,
            )

            demand_score = (s30["units"] * 5.0) + (s90["units"] * 2.0) + (ab_total * 1.5) + (s90["rev"] / 2000.0)
            display_name = f"{title} ({col})" if (num_colors > 1 and col != "Default") else title

            catalog_rows.append({
                "title": display_name,
                "base_title": title,
                "color": col,
                "handle": handle,
                "is_preorder": is_preorder,
                "sizes": col_sizes,
                "total_stock": total_stock,
                "low_sizes": low_sizes,
                "broken_core": broken_core,
                "sold_30": s30["units"],
                "rev_30": s30["rev"],
                "sold_90": s90["units"],
                "rev_90": s90["rev"],
                "abandoned_demand": ab_total,
                "demand_score": demand_score,
                "avg_price": avg_price,
                "avg_cost": avg_cost,
                "reorder_map": reorder_map,
                "reorder_total": reorder_total,
                "curve_src": curve_src,
            })

    conn.commit()

    # Sort best sellers (highest demand score first, then lowest stock among ready-to-ship)
    catalog_rows.sort(key=lambda r: (r["demand_score"], not r["is_preorder"], len(r["low_sizes"])), reverse=True)
    ready_rows = [r for r in catalog_rows if not r["is_preorder"]]
    preorder_rows = [r for r in catalog_rows if r["is_preorder"]]

    total_active_skus = len(catalog_rows)
    total_units_on_hand = sum(r["total_stock"] for r in catalog_rows)
    total_ready_units = sum(r["total_stock"] for r in ready_rows)

    def fmt_size_dict(d):
        if not d:
            return "—"
        return " · ".join(f"{s}:{d[s]}" for s in sorted(d.keys(), key=size_sort_key))

    lines = [
        f"# GRPHX Live Inventory, Low-Stock (<{args.threshold}) & Size-Curve Reorder Report",
        f"- **Generated:** `{now_str}` | **Store:** `grphx-3.myshopify.com`",
        f"- **Active Products:** `{total_active_skus}` (`{len(ready_rows)}` Ready-to-Ship · `{len(preorder_rows)}` 1st Jan Pre-Order)",
        f"- **Total Units On Hand:** `{total_units_on_hand}` (`{total_ready_units}` Ready-to-Ship)",
        f"- **Low-Stock Alerts (< {args.threshold} units):** **`{len(low_ready)}` Ready-to-Ship variants** | `{len(low_preorder)}` Pre-Order variants",
        "",
    ]

    # Section 1: Urgent Low-Stock Alerts (< 2) — Ready-to-Ship
    lines.append(f"## 1. IMMEDIATE REORDER ALERTS — Ready-to-Ship Variants (< {args.threshold} Units)")
    if not low_ready:
        lines.append(f"_All Ready-to-Ship variants currently have {args.threshold}+ units in stock._")
    else:
        lines.extend([
            "| Status | Product | Color | Size | Stock Left | Price |",
            "| :--- | :--- | :--- | :---: | :---: | :---: |",
        ])
        for a in sorted(low_ready, key=lambda x: (x["qty"], x["title"], size_sort_key(x["size"]))):
            icon = "🔴" if a["qty"] <= 0 else "🟡"
            lines.append(f"| {icon} **{a['severity']}** | {a['title']} | {a['color']} | **{a['size']}** | `{a['qty']}` | ₹{a['price']:,.0f} |")
    lines.append("")

    # Section 2: Best Sellers & Per-Size Reorder Quantity Recommendations
    lines.append(f"## 2. BEST-SELLER & LOW-STOCK REORDER PLAN (Exact Qty per Size · {args.cover_days}-Day Cover)")
    lines.append(f"_Sizing formula: Blends GRPHX real 90-day order size shares with Indian Streetwear curve (`S 15% · M 30% · L 35% · XL 20%`) minus current stock on hand._")
    lines.append("")

    # Show top best sellers + any ready-to-ship SKU with low stock
    reorder_candidates = [
        r for r in catalog_rows
        if r["reorder_total"] > 0 and (not r["is_preorder"] or r["sold_90"] > 0 or r["abandoned_demand"] > 0)
    ]
    if not reorder_candidates:
        lines.append("_No SKUs currently require a reorder based on current stock & sales velocity._")
    else:
        lines.extend([
            "| Priority | Product | Type | 30d / 90d Sold | Current Stock | **Order Qty per Size** | **Total Order** | Curve Basis |",
            "| :---: | :--- | :---: | :---: | :--- | :--- | :---: | :--- |",
        ])
        for idx, r in enumerate(reorder_candidates, 1):
            ptype = "Pre-Order" if r["is_preorder"] else "Ready-to-Ship"
            prio = "🔥 P0" if (not r["is_preorder"] and (r["broken_core"] or r["sold_30"] >= 2)) else ("⚡ P1" if not r["is_preorder"] else "🟣 PRE")
            nonzero_rec = {s: q for s, q in r["reorder_map"].items() if q > 0}
            rec_str = "**" + fmt_size_dict(nonzero_rec) + "**" if nonzero_rec else "—"
            lines.append(
                f"| {prio} | {r['title']} | {ptype} | `{r['sold_30']}` / `{r['sold_90']}` | {fmt_size_dict(r['sizes'])} | {rec_str} | **`{r['reorder_total']} pcs`** | {r['curve_src']} |"
            )
    lines.append("")

    # Section 3: Full Live Stock Matrix — Ready-to-Ship
    lines.append("## 3. FULL LIVE STOCK — Ready-to-Ship Essentials")
    if not ready_rows:
        lines.append("_No Ready-to-Ship products found._")
    else:
        lines.extend([
            "| Product | Stock by Size | Total | 90d Sold | 90d Rev | Health |",
            "| :--- | :--- | :---: | :---: | :---: | :--- |",
        ])
        for r in ready_rows:
            health = "🔴 REORDER NOW" if any(q <= 0 for q in r["sizes"].values()) else ("🟡 LOW (<2)" if r["low_sizes"] else "🟢 HEALTHY")
            lines.append(f"| {r['title']} | {fmt_size_dict(r['sizes'])} | `{r['total_stock']}` | `{r['sold_90']}` | ₹{r['rev_90']:,.0f} | {health} |")
    lines.append("")

    # Section 4: Full Live Stock Matrix — 1st Jan Pre-Order / Upcoming
    lines.append("## 4. LIVE INVENTORY — 1st Jan Pre-Order / Upcoming Silhouettes")
    if not preorder_rows:
        lines.append("_No Pre-Order products found._")
    else:
        lines.extend([
            "| Product | Stock by Size | Total | Pre-Orders (90d) | Cart Demand | Suggested Initial Run |",
            "| :--- | :--- | :---: | :---: | :---: | :--- |",
        ])
        for r in preorder_rows:
            nonzero_rec = {s: q for s, q in r["reorder_map"].items() if q > 0}
            lines.append(
                f"| {r['title']} | {fmt_size_dict(r['sizes'])} | `{r['total_stock']}` | `{r['sold_90']}` | `{r['abandoned_demand']}` | {fmt_size_dict(nonzero_rec) if nonzero_rec else 'Stocked'} |"
            )

    with open(REPORT_MD, "w") as f:
        f.write("\n".join(lines))

    payload = {
        "generated_at": now_str,
        "store": env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com"),
        "threshold": args.threshold,
        "cover_days": args.cover_days,
        "min_batch": args.min_batch,
        "summary": {
            "total_colorways": total_active_skus,
            "ready_colorways": len(ready_rows),
            "preorder_colorways": len(preorder_rows),
            "total_units": total_units_on_hand,
            "ready_units": total_ready_units,
            "low_ready_count": len(low_ready),
            "soldout_ready_count": sum(1 for a in low_ready if a["qty"] <= 0),
            "lastpiece_ready_count": sum(1 for a in low_ready if a["qty"] == 1),
            "low_preorder_count": len(low_preorder),
        },
        "low_ready": low_ready,
        "ready_rows": ready_rows,
        "preorder_rows": preorder_rows,
        "sales_90_sizes": {h: dict(v["sizes"]) for h, v in sales["90d"].items()},
        "abandoned_sizes": {h: dict(v) for h, v in ab_demand.items()},
    }
    with open(LATEST_JSON, "w", encoding="utf-8") as jf:
        json.dump(payload, jf, indent=2)

    print(f"Saved Inventory Report: {REPORT_MD}\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
