#!/usr/bin/env python3
"""
GRPHX Autonomous Daily Finance, Cashflow, Ad Runway & Unit Economics (CM1/CM2/CM3) Agent.
Pulls live Shopify Orders + Inventory + Meta Ads Spend/Balance -> SQLite history + Markdown & JSON P&L.
"""

import datetime
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_command_center"))
try:
    import accounts_pro_engine as ape
except Exception:
    ape = None
OUT_DIR = os.path.join(ROOT, "scratch", "finance_reports")
os.makedirs(OUT_DIR, exist_ok=True)

DB_PATH = os.path.join(OUT_DIR, "finance_pnl.db")
OUT_JSON = os.path.join(OUT_DIR, "finance_latest.json")
OUT_MD = os.path.join(OUT_DIR, "FINANCE_PNL_REPORT.md")
INV_JSON = os.path.join(ROOT, "scratch", "inventory_reports", "inventory_latest.json")

SHOPIFY_API_VERSION = "2025-01"
META_GRAPH = "https://graph.facebook.com/v21.0"

# GRPHX Verified Unit Cost Map (INR per unit, conservative studio COGS)
SKU_COGS_RULES = [
    ("trackpant", 620.0),
    ("lower", 620.0),
    ("cargo", 680.0),
    ("denim", 780.0),
    ("bomber", 760.0),
    ("shrug", 640.0),
    ("hoodie", 740.0),
    ("jacket", 850.0),
    ("shirt", 560.0),
    ("crop top", 490.0),
    ("cap", 480.0),
    ("tee", 390.0),
]
DEFAULT_COGS = 550.0
SHIP_AND_PACK_PER_ORDER = 140.0
PREPAID_PG_FEE_RATE = 0.02
COD_RTO_RESERVE_RATE = 0.25


def now_ist():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")


def load_env():
    env = {}
    for fname in [".env.meta", ".env.shopify", ".env.social"]:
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


def estimate_unit_cogs(title):
    low = (title or "").lower()
    for kw, cost in SKU_COGS_RULES:
        if kw in low:
            return cost
    return DEFAULT_COGS


def parse_inr_amount(raw):
    if not raw:
        return 0.0
    m = re.search(r"([\d,]+\.?\d*)", str(raw))
    return float(m.group(1).replace(",", "")) if m else 0.0


def get_shopify_token(shop, env):
    if env.get("SHOPIFY_ADMIN_TOKEN"):
        return env["SHOPIFY_ADMIN_TOKEN"]
    req = urllib.request.Request(
        f"https://{shop}/admin/oauth/access_token",
        data=json.dumps({
            "client_id": env.get("SHOPIFY_CLIENT_ID", ""),
            "client_secret": env.get("SHOPIFY_CLIENT_SECRET", ""),
            "grant_type": "client_credentials",
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8")).get("access_token", "")


def fetch_shopify_orders(env):
    shop = env.get("SHOPIFY_SHOP", "grphx-3.myshopify.com")
    tok = get_shopify_token(shop, env)
    q = """
    {
      orders(first: 100, sortKey: CREATED_AT, reverse: true) {
        edges {
          node {
            id
            name
            createdAt
            cancelledAt
            displayFinancialStatus
            displayFulfillmentStatus
            paymentGatewayNames
            totalPriceSet { shopMoney { amount } }
            lineItems(first: 10) {
              edges {
                node { title quantity }
              }
            }
          }
        }
      }
    }
    """
    req = urllib.request.Request(
        f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json",
        data=json.dumps({"query": q}).encode("utf-8"),
        headers={"X-Shopify-Access-Token": tok, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        gql = json.loads(r.read().decode("utf-8"))
    return [e["node"] for e in (((gql.get("data") or {}).get("orders") or {}).get("edges") or [])]


def meta_get(token, path):
    sep = "&" if "?" in path else "?"
    url = f"{META_GRAPH}/{path}{sep}access_token={urllib.parse.quote(token)}"
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def unpack_meta_spend(raw):
    d = ((raw or {}).get("data") or [{}])[0] if raw else {}
    dms = 0
    for a in (d.get("actions") or []):
        if a.get("action_type") in ("onsite_conversion.messaging_conversation_started_7d", "onsite_conversion.messaging_first_reply"):
            dms = max(dms, int(float(a.get("value") or 0)))
    return {
        "spend": round(float(d.get("spend") or 0.0), 2),
        "clicks": int(d.get("clicks") or 0),
        "dm_conversations": dms,
    }


def fetch_meta_finance(env):
    token = env.get("META_ACCESS_TOKEN", "")
    act = env.get("META_AD_ACCOUNT_ID", "act_1016592990815999")
    if not token:
        return {"balance_inr": 0.0, "today": {"spend": 0.0, "dm_conversations": 0}, "last_7d": {"spend": 0.0, "dm_conversations": 0}, "last_30d": {"spend": 0.0, "dm_conversations": 0}}
    acct = meta_get(token, f"{act}?fields=name,funding_source_details,amount_spent")
    bal_raw = ((acct.get("funding_source_details") or {}).get("display_string") or "")
    today = unpack_meta_spend(meta_get(token, f"{act}/insights?date_preset=today&fields=spend,clicks,actions"))
    l7 = unpack_meta_spend(meta_get(token, f"{act}/insights?date_preset=last_7d&fields=spend,clicks,actions"))
    l30 = unpack_meta_spend(meta_get(token, f"{act}/insights?date_preset=last_30d&fields=spend,clicks,actions"))
    return {
        "balance_inr": parse_inr_amount(bal_raw),
        "balance_label": bal_raw,
        "lifetime_spent_inr": round(float(acct.get("amount_spent") or 0) / 100.0, 2),
        "today": today,
        "last_7d": l7,
        "last_30d": l30,
    }


def summarize_orders(orders, days_window=None):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    gross_rev = 0.0
    prepaid_rev = 0.0
    cod_rev = 0.0
    unconfirmed_cod_rev = 0.0
    cogs = 0.0
    ship_pack = 0.0
    pg_fees = 0.0
    cnt = 0
    prepaid_cnt = 0
    cod_cnt = 0
    units = 0

    for o in orders:
        if o.get("cancelledAt"):
            continue
        ts = o.get("createdAt") or ""
        if days_window is not None and ts:
            try:
                odt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if (now_utc - odt).total_seconds() > days_window * 86400:
                    continue
            except Exception:
                pass
        amt = float(((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount") or 0.0)
        fin = (o.get("displayFinancialStatus") or "").upper()
        fulf = (o.get("displayFulfillmentStatus") or "UNFULFILLED").upper()
        gws = " ".join(o.get("paymentGatewayNames") or []).lower()
        is_cod = ("cash" in gws or "cod" in gws) or (fin in ("PENDING", "AUTHORIZED") and "razorpay" not in gws)

        cnt += 1
        gross_rev += amt
        ship_pack += SHIP_AND_PACK_PER_ORDER
        if is_cod:
            cod_cnt += 1
            cod_rev += amt
            if fulf != "FULFILLED":
                unconfirmed_cod_rev += amt
        else:
            prepaid_cnt += 1
            prepaid_rev += amt
            pg_fees += amt * PREPAID_PG_FEE_RATE

        for e in ((o.get("lineItems") or {}).get("edges") or []):
            n = e.get("node") or {}
            q = int(n.get("quantity") or 1)
            units += q
            cogs += estimate_unit_cogs(n.get("title")) * q

    rto_reserve = round(unconfirmed_cod_rev * COD_RTO_RESERVE_RATE, 2)
    net_expected_rev = round(gross_rev - rto_reserve, 2)
    cm1 = round(net_expected_rev - cogs, 2)
    cm2 = round(cm1 - ship_pack - pg_fees, 2)
    return {
        "orders": cnt,
        "units": units,
        "prepaid_orders": prepaid_cnt,
        "cod_orders": cod_cnt,
        "gross_rev": round(gross_rev, 2),
        "prepaid_rev": round(prepaid_rev, 2),
        "cod_rev": round(cod_rev, 2),
        "rto_reserve": rto_reserve,
        "net_expected_rev": net_expected_rev,
        "cogs": round(cogs, 2),
        "ship_pack": round(ship_pack, 2),
        "pg_fees": round(pg_fees, 2),
        "cm1": cm1,
        "cm2": cm2,
    }


def compute_inventory_valuation():
    if not os.path.exists(INV_JSON):
        return {"ready_units": 0, "cost_value_inr": 0.0, "retail_value_inr": 0.0, "gross_margin_potential_inr": 0.0}
    inv = json.load(open(INV_JSON))
    ready = inv.get("ready_rows") or []
    cost_val = 0.0
    retail_val = 0.0
    units = 0
    for r in ready:
        qty = int(r.get("total_stock") or 0)
        price = float(r.get("avg_price") or 0.0)
        u_cost = estimate_unit_cogs(r.get("title"))
        units += qty
        cost_val += qty * u_cost
        retail_val += qty * price
    return {
        "ready_units": units,
        "cost_value_inr": round(cost_val, 2),
        "retail_value_inr": round(retail_val, 2),
        "gross_margin_potential_inr": round(retail_val - cost_val, 2),
    }


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_pnl (
            snapshot_date TEXT PRIMARY KEY,
            rev_30d REAL,
            ad_spend_30d REAL,
            cm3_30d REAL,
            meta_balance REAL,
            runway_days REAL,
            inventory_retail_val REAL,
            inventory_cost_val REAL,
            dm_7d INTEGER,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_date TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount_inr REAL NOT NULL,
            created_at TEXT
        )
    """)
    conn.commit()
    return conn


def add_expense(expense_date, category, description, amount_inr):
    conn = init_db()
    dt_str = (expense_date or datetime.date.today().isoformat())[:10]
    cat = (category or "Other Expense").strip()
    desc = (description or cat).strip()[:160]
    amt = round(float(amount_inr), 2)
    conn.execute(
        "INSERT INTO expenses (expense_date, category, description, amount_inr, created_at) VALUES (?, ?, ?, ?, ?)",
        (dt_str, cat, desc, amt, now_ist()),
    )
    conn.commit()
    conn.close()


def delete_expense(expense_id):
    conn = init_db()
    conn.execute("DELETE FROM expenses WHERE id=?", (int(expense_id),))
    conn.commit()
    conn.close()


def load_expenses_summary(conn):
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT * FROM expenses ORDER BY expense_date DESC, id DESC").fetchall()]
    today = datetime.date.today()

    def bucket_sum(days):
        rto_tot = 0.0
        other_tot = 0.0
        by_cat = {}
        for r in rows:
            if days is not None:
                try:
                    d = datetime.date.fromisoformat(r["expense_date"][:10])
                    if (today - d).days > days:
                        continue
                except Exception:
                    pass
            amt = float(r.get("amount_inr") or 0.0)
            cat = r.get("category") or "Other Expense"
            by_cat[cat] = round(by_cat.get(cat, 0.0) + amt, 2)
            if "rto" in cat.lower() or "return" in cat.lower():
                rto_tot += amt
            else:
                other_tot += amt
        return {
            "rto_logged": round(rto_tot, 2),
            "other_expenses": round(other_tot, 2),
            "total_logged": round(rto_tot + other_tot, 2),
            "by_category": by_cat,
        }

    return {
        "rows": rows[:100],
        "w7": bucket_sum(7),
        "w30": bucket_sum(30),
        "all": bucket_sum(None),
    }


def fetch_actual_rto_shipping_loss():
    """Reads live Delhivery RTO parcel count from ndr_latest.json (₹180 two-way courier burn per RTO)."""
    ndr_json = os.path.join(ROOT, "scratch", "ndr_shield", "ndr_latest.json")
    if not os.path.exists(ndr_json):
        return {"rto_parcels_all": 0, "rto_courier_burn_all": 0.0}
    try:
        d = json.load(open(ndr_json, "r", encoding="utf-8"))
        ov = (d.get("daily_report") or {}).get("overall") or {}
        rto_cnt = int(ov.get("rto") or 0)
        return {"rto_parcels_all": rto_cnt, "rto_courier_burn_all": round(rto_cnt * 180.0, 2)}
    except Exception:
        return {"rto_parcels_all": 0, "rto_courier_burn_all": 0.0}


def run_finance_pnl():
    env = load_env()
    orders = fetch_shopify_orders(env)
    meta = fetch_meta_finance(env)
    inv_val = compute_inventory_valuation()
    rto_live = fetch_actual_rto_shipping_loss()

    w7 = summarize_orders(orders, days_window=7)
    w30 = summarize_orders(orders, days_window=30)
    wall = summarize_orders(orders, days_window=None)

    conn = init_db()
    exp = load_expenses_summary(conn)

    spend_7d = meta["last_7d"]["spend"]
    spend_30d = meta["last_30d"]["spend"]
    spend_all = max(spend_30d, float(meta.get("lifetime_spent_inr") or 0.0))
    daily_burn = round(spend_7d / 7.0, 2) if spend_7d > 0 else round(meta["today"]["spend"], 2)
    runway_days = round(meta["balance_inr"] / daily_burn, 1) if daily_burn > 0 else 999.0

    # Combine RTO reserve + actual Delhivery RTO shipping burn + manually logged RTO expenses
    rto_7d = round(w7["rto_reserve"] + exp["w7"]["rto_logged"], 2)
    rto_30d = round(w30["rto_reserve"] + exp["w30"]["rto_logged"] + rto_live["rto_courier_burn_all"], 2)
    rto_all = round(wall["rto_reserve"] + exp["all"]["rto_logged"] + rto_live["rto_courier_burn_all"], 2)

    other_7d = exp["w7"]["other_expenses"]
    other_30d = exp["w30"]["other_expenses"]
    other_all = exp["all"]["other_expenses"]

    cm3_7d = round(w7["cm2"] - spend_7d, 2)
    cm3_30d = round(w30["cm2"] - spend_30d, 2)
    cm3_all = round(wall["cm2"] - spend_all, 2)

    # True Net Profit = Gross Sales - Ad Spend - Total RTO Cost - COGS - Ship/Pack/PG - Other Expenses
    net_profit_7d = round(w7["gross_rev"] - spend_7d - rto_7d - w7["cogs"] - w7["ship_pack"] - w7["pg_fees"] - other_7d, 2)
    net_profit_30d = round(w30["gross_rev"] - spend_30d - rto_30d - w30["cogs"] - w30["ship_pack"] - w30["pg_fees"] - other_30d, 2)
    net_profit_all = round(wall["gross_rev"] - spend_all - rto_all - wall["cogs"] - wall["ship_pack"] - wall["pg_fees"] - other_all, 2)

    mer_30d = round(w30["gross_rev"] / spend_30d, 2) if spend_30d > 0 else 0.0
    dm_7d = meta["last_7d"]["dm_conversations"]
    dm_today = meta["today"]["dm_conversations"]
    cp_dm_today = round(meta["today"]["spend"] / dm_today, 2) if dm_today > 0 else 0.0

    report = {
        "generated_at": now_ist(),
        "meta_balance_inr": meta["balance_inr"],
        "daily_ad_burn_inr": daily_burn,
        "ad_runway_days": runway_days,
        "today_spend_inr": meta["today"]["spend"],
        "today_dms": dm_today,
        "today_cost_per_dm_inr": cp_dm_today,
        "window_7d": {
            **w7, "ad_spend": spend_7d, "total_rto_cost": rto_7d, "other_expenses": other_7d,
            "cm3": cm3_7d, "net_profit": net_profit_7d, "dm_conversations": dm_7d,
        },
        "window_30d": {
            **w30, "ad_spend": spend_30d, "total_rto_cost": rto_30d, "other_expenses": other_30d,
            "cm3": cm3_30d, "net_profit": net_profit_30d, "mer": mer_30d,
        },
        "all_time": {
            **wall, "ad_spend": spend_all, "total_rto_cost": rto_all, "other_expenses": other_all,
            "cm3": cm3_all, "net_profit": net_profit_all,
        },
        "expenses": exp["rows"],
        "expenses_by_category_30d": exp["w30"]["by_category"],
        "rto_live": rto_live,
        "inventory_valuation": inv_val,
    }
    if ape:
        report["payout_reconciliation"] = ape.summarize_payouts(wall["gross_rev"], wall["prepaid_rev"], wall["cod_rev"])
        report["beancount"] = ape.build_beancount_ledger(report)

    today_iso = datetime.date.today().isoformat()
    conn.execute("""
        INSERT OR REPLACE INTO daily_pnl
        (snapshot_date, rev_30d, ad_spend_30d, cm3_30d, meta_balance, runway_days, inventory_retail_val, inventory_cost_val, dm_7d, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        today_iso, w30["gross_rev"], spend_30d, net_profit_30d, meta["balance_inr"], runway_days,
        inv_val["retail_value_inr"], inv_val["cost_value_inr"], dm_7d, now_ist()
    ))
    conn.commit()
    conn.close()

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    lines = [
        f"# GRPHX Accounts, Cashflow & Net Profit Statement (`{report['generated_at']}`)",
        "",
        "## 1. Ad Cashflow & Runway",
        f"- **Meta Prepaid Balance:** `₹{meta['balance_inr']:,.2f}` | **7d Avg Daily Burn:** `₹{daily_burn:,.2f}/day` | **Runway:** **`{runway_days} days`**",
        f"- **Today's Live Meta Performance:** Spend `₹{meta['today']['spend']:,.2f}` · **{dm_today} IG DM Leads** (`₹{cp_dm_today:,.2f}/DM`)",
        "",
        "## 2. Accounts Profit & Loss Waterfall (Sales − Ads − RTO − COGS/Ship − Other Expenses)",
        "| Metric | Last 7 Days | Last 30 Days | All-Time |",
        "|---|---:|---:|---:|",
        f"| Orders (Prepaid / COD) | {w7['orders']} ({w7['prepaid_orders']}/{w7['cod_orders']}) | {w30['orders']} ({w30['prepaid_orders']}/{w30['cod_orders']}) | {wall['orders']} ({wall['prepaid_orders']}/{wall['cod_orders']}) |",
        f"| **Total Gross Sales** | **₹{w7['gross_rev']:,.0f}** | **₹{w30['gross_rev']:,.0f}** | **₹{wall['gross_rev']:,.0f}** |",
        f"| Less: Advertising Cost (Meta Ads) | -₹{spend_7d:,.0f} | -₹{spend_30d:,.0f} | -₹{spend_all:,.0f} |",
        f"| Less: RTO Cost & Reserve | -₹{rto_7d:,.0f} | -₹{rto_30d:,.0f} | -₹{rto_all:,.0f} |",
        f"| Less: Garment COGS | -₹{w7['cogs']:,.0f} | -₹{w30['cogs']:,.0f} | -₹{wall['cogs']:,.0f} |",
        f"| Less: Shipping + Packaging + PG Fees | -₹{w7['ship_pack'] + w7['pg_fees']:,.0f} | -₹{w30['ship_pack'] + w30['pg_fees']:,.0f} | -₹{wall['ship_pack'] + wall['pg_fees']:,.0f} |",
        f"| Less: Other Expenses (Logged) | -₹{other_7d:,.0f} | -₹{other_30d:,.0f} | -₹{other_all:,.0f} |",
        f"| **TRUE NET PROFIT / (LOSS)** | **₹{net_profit_7d:,.0f}** | **₹{net_profit_30d:,.0f}** | **₹{net_profit_all:,.0f}** |",
        f"| Blended MER (Sales / Ad Spend) | — | `{mer_30d:.2f}x` | — |",
        "",
        "## 3. Ready-to-Ship Inventory Capital Balance",
        f"- **Physical Stock On Hand:** `{inv_val['ready_units']} units`",
        f"- **Capital Locked (Est. COGS):** `₹{inv_val['cost_value_inr']:,.0f}`",
        f"- **Retail Liquidation Value (MRP):** **`₹{inv_val['retail_value_inr']:,.0f}`** *(Gross Margin Potential: `₹{inv_val['gross_margin_potential_inr']:,.0f}`)*",
    ]
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(
        f"ACCOUNTS_PNL_OK | 30d Sales=₹{w30['gross_rev']:,.0f} - Ads=₹{spend_30d:,.0f} - RTO=₹{rto_30d:,.0f} "
        f"- OtherExp=₹{other_30d:,.0f} => NET=₹{net_profit_30d:,.0f}"
    )
    return report


if __name__ == "__main__":
    run_finance_pnl()
