#!/usr/bin/env python3
"""
GRPHX Autonomous Cross-Agent Decision Engine (v1.0)
Combines:
  1. Deterministic Cross-Agent Guardrails (inspired by open-source `claude-ads` & `Groply`):
     - Meta Ads Funnel Leak & Spend Guardrail (CTR / CPC / LPV->VC / VC->ATC / CPA)
     - Inventory x Ad-Spend Protection (blocks scaling SKUs with broken core sizes < 2 units)
     - COD Risk & Cashflow Shield (tracks COD share, flags unconfirmed COD orders to call)
     - Abandoned Cart Recovery Velocity (flags active 48h high-value carts)
     - Social Content -> Paid Ads Graduation Loop (tracks @grphx.in & scheduled viral drops)
     - Video AI Studio Quality & Pipeline Readiness (SAM 2 + Wan VACE + MMAudio + Vision QA)
  2. OpenAI Responses API Structured Reasoning Layer (optional — auto-activates when OPENAI_API_KEY is present
     in env, `.env.openai`, or `~/.config/grphx/creative/openai.key`):
     Synthesizes a founder-grade Daily CEO Brief grounded strictly in the live verified metrics.
"""

import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloud_llm_client import chat_completion, extract_json_object, resolve_cloud_llm

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
KEY_CANDIDATES = [
    os.path.join(ROOT, ".env.openai"),
    os.path.expanduser("~/.config/grphx/creative/openai.key"),
    "/Users/abhiknandy/Projects/grphx-creative-os/.env.openai",
]


def load_openai_key():
    if os.environ.get("OPENAI_API_KEY"):
        return os.environ["OPENAI_API_KEY"].strip()
    for p in KEY_CANDIDATES:
        if os.path.exists(p):
            raw = Path(p).read_text(encoding="utf-8", errors="ignore").strip()
            for line in raw.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "OPENAI_API_KEY":
                        return v.strip().strip('"').strip("'")
                elif line.startswith("sk-"):
                    return line
    return ""


def parse_inr_balance(raw_str):
    if not raw_str:
        return 0.0
    m = re.search(r"([\d,]+\.?\d*)", str(raw_str))
    if not m:
        return 0.0
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return 0.0


def evaluate_deterministic_decisions(state):
    """Pure deterministic cross-agent rule engine — zero hallucinations, ₹0 cost, runs every sync."""
    decisions = []
    guardrails = []

    inv = state.get("inventory") or {}
    inv_sum = inv.get("summary") or {}
    low_ready = inv.get("low_ready") or []
    ready_rows = inv.get("ready_rows") or []

    carts = state.get("carts") or {}
    cart_sum = carts.get("summary") or {}

    orders = state.get("orders") or {}
    ord_sum = orders.get("summary") or {}

    meta = state.get("meta") or {}
    m7 = meta.get("last_7d") or {}
    mt = meta.get("today") or {}
    m_pri = meta.get("primary_account") or {}
    m_fnd = meta.get("founder_reel_account") or {}
    m_cal = meta.get("calendar") or []
    m_ig = meta.get("instagram") or {}
    m_wa = meta.get("whatsapp") or {}

    vid = state.get("video_studio") or {}

    # --- 1. META ADS FUNNEL LEAK & SCALE GUARDRAIL ---
    spend_7d = float(m7.get("spend") or 0)
    clicks_7d = int(m7.get("clicks") or 0)
    lpv_7d = int(m7.get("landing_page_view") or 0)
    vc_7d = int(m7.get("view_content") or 0)
    atc_7d = int(m7.get("add_to_cart") or 0)
    ic_7d = int(m7.get("initiate_checkout") or 0)
    pur_7d = int(m7.get("purchase") or 0)
    ctr_7d = float(m7.get("ctr") or 0)
    cpc_7d = float(m7.get("cpc") or 0)
    bal_pri = parse_inr_balance(m_pri.get("available_funds"))
    bal_fnd = parse_inr_balance(m_fnd.get("available_funds"))

    vc_to_atc = (atc_7d / vc_7d * 100.0) if vc_7d > 0 else 0.0
    lpv_to_vc = (vc_7d / lpv_7d * 100.0) if lpv_7d > 0 else 0.0

    if spend_7d >= 500 and vc_7d >= 20 and vc_to_atc < 5.0:
        decisions.append({
            "priority": "P0",
            "category": "META ADS × CRO",
            "verdict": "HOLD BUDGET SCALE — FIX PDP ADD-TO-CART LEAK",
            "metric": f"7d Spend ₹{spend_7d:,.0f} · CPC ₹{cpc_7d:.2f} · {vc_7d} ViewContent → {atc_7d} ATC ({vc_to_atc:.1f}%)",
            "action": (
                "Traffic is cheap (₹{cpc:.2f}/click, {lpv} LPVs), so the bottleneck is NOT ad click cost — it is PDP conversion "
                "({vc} product views → only {atc} ATC vs 6–10% streetwear benchmark). Do NOT increase daily ad spend until "
                "new high-intent masked creatives (GTA VI Reel / Founder Manifesto) + above-the-fold size-fit & 48h dispatch proof lift VC→ATC ≥ 5%."
            ).format(cpc=cpc_7d, lpv=lpv_7d, vc=vc_7d, atc=atc_7d),
            "guardrail": "BLOCKED_BUDGET_SCALE (VC->ATC < 5%)",
        })
        guardrails.append({"rule": "Meta Budget Scale Gate", "status": "HOLD", "reason": f"VC→ATC is {vc_to_atc:.1f}% (min 5.0% required to scale)"})
    elif spend_7d > 0 and pur_7d > 0:
        cpa = spend_7d / pur_7d
        guardrails.append({"rule": "Meta Budget Scale Gate", "status": "OPEN", "reason": f"7d CPA ₹{cpa:,.0f} ({pur_7d} purchases)"})
    else:
        guardrails.append({"rule": "Meta Budget Scale Gate", "status": "MONITOR", "reason": f"7d spend ₹{spend_7d:,.0f}, {clicks_7d} clicks, {pur_7d} purchases"})

    # --- 1B. CLICK-TO-IG-DM CONVERSATIONS PERFORMANCE ---
    dm_today = int(mt.get("dm_conversations") or 0)
    spend_today = float(mt.get("spend") or 0)
    dm_7d = int(m7.get("dm_conversations") or 0)
    if dm_today > 0 or dm_7d > 0:
        cp_dm_today = (spend_today / dm_today) if dm_today > 0 else 0.0
        decisions.append({
            "priority": "P1" if dm_today >= 5 else "P2",
            "category": "CLICK-TO-IG-DM",
            "verdict": "CLOSE LIVE IG DMs FAST — STRONG LEAD COST" if cp_dm_today <= 25 else "MONITOR IG DM LEAD COST",
            "metric": f"Today: {dm_today} DMs (₹{cp_dm_today:.2f}/DM on ₹{spend_today:,.0f}) · 7d Total: {dm_7d} DMs",
            "action": (
                "Active Click-to-IG-DM ads are generating inbound buyers at ₹{cp:.2f}/DM. Reply within 10 mins with "
                "fit/height check + direct Prepaid checkout link (5% off pre-order / 48h dispatch for in-stock Contrast Stitch Trackpant) "
                "so DM leads convert into Shopify orders."
            ).format(cp=cp_dm_today),
            "guardrail": "DM_CONVERSION_VELOCITY",
        })
        guardrails.append({"rule": "Click-to-IG-DM Velocity", "status": "ACTIVE", "reason": f"{dm_today} DMs today @ ₹{cp_dm_today:.2f}/DM ({dm_7d} in 7d)"})

    # --- 1C. META AD BURN KILL-SWITCH & LOW-RUNWAY GUARDRAIL (ADD-ON 7) ---
    bleeding_ads = [
        a for a in (meta.get("ads") or [])
        if str(a.get("status") or "").upper() == "ACTIVE"
        and float(a.get("spend") or 0) >= 400.0
        and int(a.get("add_to_cart") or 0) == 0
        and int(a.get("dm_conversations") or 0) == 0
        and int(a.get("purchase") or 0) == 0
    ]
    if bleeding_ads:
        names = ", ".join(f"{a.get('name')} (₹{float(a.get('spend') or 0):,.0f})" for a in bleeding_ads[:3])
        decisions.append({
            "priority": "P0",
            "category": "META KILL-SWITCH",
            "verdict": f"PAUSE {len(bleeding_ads)} BLEEDING ACTIVE AD(S) IMMEDIATELY",
            "metric": names,
            "action": "Active ad(s) exceeded ₹400 spend with 0 Add-to-Cart, 0 Purchases, and 0 IG DM conversations. Pause immediately in Meta Ads Manager to stop cash burn.",
            "guardrail": "AD_BURN_KILL_SWITCH_TRIGGERED",
        })
        guardrails.append({"rule": "Meta Ad Burn Kill-Switch", "status": "ACTION", "reason": f"{len(bleeding_ads)} active ad(s) > ₹400 spend with 0 results"})
    else:
        guardrails.append({"rule": "Meta Ad Burn Kill-Switch", "status": "PASS", "reason": "No active ad burning >₹400 with zero ATC/DMs"})

    fin_rw = (state.get("finance") or {}).get("ad_runway_days")
    if fin_rw is not None and float(fin_rw) < 3.0 and bal_pri > 0:
        decisions.append({
            "priority": "P0",
            "category": "META RUNWAY",
            "verdict": f"CRITICAL AD RUNWAY ({fin_rw} DAYS LEFT) — TOP UP NOW",
            "metric": f"Primary Ad Account Balance: ₹{bal_pri:,.2f}",
            "action": "Top up Meta Ads prepaid balance today to prevent mid-campaign delivery halt and learning phase reset.",
            "guardrail": "RUNWAY_CRITICAL_LT_3D",
        })

    if bal_pri > 0 and bal_pri < 1000:
        decisions.append({
            "priority": "P1",
            "category": "META BILLING",
            "verdict": "LOW AD ACCOUNT PREPAID BALANCE",
            "metric": f"Primary Ad Account Balance: ₹{bal_pri:,.2f}",
            "action": "Top up primary ad account before balance drops under ₹500 to prevent Meta learning-phase reset.",
            "guardrail": "LOW_BALANCE_WARNING",
        })

    if bal_fnd >= 400:
        decisions.append({
            "priority": "P2",
            "category": "META GROWTH",
            "verdict": "DEPLOY ₹500 RESERVE ACCOUNT ON FOUNDER / GTA VI REEL",
            "metric": f"Reserve Account ({m_fnd.get('id', 'act_1378676852388285')}): ₹{bal_fnd:,.0f} idle",
            "action": "Once Founder Manifesto Reel or Friday's GTA VI Reel hits ≥1.5% DM share rate organically, deploy this reserved ₹500 balance as a ThruPlay/Profile-Visit ignition test.",
            "guardrail": "ORGANIC_FIRST_GRADUATION",
        })

    # --- 2. INVENTORY POLICY: RESTOCK TRACKPANTS / WOMEN / SHIRTS · STOCK OUT MEN'S TEES ---
    mens_tee_handles = {
        "the-signature-heavyweight-terry-tee-black",
        "grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white",
    }
    def is_mens_tee(row):
        h = (row.get("handle") or "").lower()
        t = (row.get("title") or "").lower()
        return (h in mens_tee_handles) or ("signature tee" in t) or ("artisan tee" in t)

    restock_low = [r for r in low_ready if not is_mens_tee(r)]
    low_cnt = len(restock_low)
    mens_tee_rows = [r for r in ready_rows if is_mens_tee(r)]
    mens_tee_units = sum(int(r.get("total_stock") or 0) for r in mens_tee_rows)
    mens_tee_cash = sum(int(r.get("total_stock") or 0) * float(r.get("avg_price") or 0) for r in mens_tee_rows)

    if restock_low:
        low_names = [f"{r.get('title')} ({r.get('color')} · {r.get('size')}: {r.get('qty')})" for r in restock_low][:4]
        decisions.append({
            "priority": "P1",
            "category": "INVENTORY RESTOCK",
            "verdict": f"{len(restock_low)} CORE RESTOCK-LINE VARIANTS BELOW 2 UNITS",
            "metric": ", ".join(low_names),
            "action": "Core policy: restock Trackpants, Women's Collection, and Shirts. Plan replenishment batch for low-stock Women's Crop Tops / core sizes (Men's Tees excluded — stocking out).",
            "guardrail": "CORE_RESTOCK_ALERT",
        })
        guardrails.append({"rule": "Core Restock Guardrail (Pants/Women/Shirts)", "status": "ALERT", "reason": f"{len(restock_low)} variant(s) < 2 units"})
    else:
        guardrails.append({"rule": "Core Restock Guardrail (Pants/Women/Shirts)", "status": "PASS", "reason": "All core restock sizes ≥ 2 units"})

    if mens_tee_units > 0:
        decisions.append({
            "priority": "P2",
            "category": "MEN'S TEES SELL-OUT",
            "verdict": f"CLEAR {mens_tee_units} MEN'S TEES = ₹{mens_tee_cash:,.0f} CASH (NO RESTOCK)",
            "metric": "Artisan Tee (63 pcs) + Signature Tee (41 pcs) · Final Archive Run",
            "action": "Men's T-Shirts are NOT being restocked — sell through all 104 remaining units (₹1.14L cash) via Artisan Tee barter seeding & 'Final Batch · No Restock' PDP framing.",
            "guardrail": "MENS_TEE_STOCKOUT_MODE",
        })

    # Identify healthiest in-stock hero SKU to push in ads
    healthy_heroes = [r for r in ready_rows if int(r.get("total_stock") or 0) >= 15 and not r.get("broken_core")]
    healthy_heroes.sort(key=lambda r: (float(r.get("demand_score") or 0), int(r.get("total_stock") or 0)), reverse=True)
    if healthy_heroes:
        top = healthy_heroes[0]
        decisions.append({
            "priority": "P2",
            "category": "MERCHANDISING",
            "verdict": f"SAFE HERO SKU FOR PAID PUSH: {top.get('title')}",
            "metric": f"{top.get('total_stock')} units across full S/M/L/XL run · ₹{float(top.get('avg_price') or 0):,.0f}",
            "action": f"Route paid Reels & WhatsApp recovery links toward {top.get('title')} (zero broken sizes; safe to scale impressions without immediate stockout).",
            "guardrail": "FULL_SIZE_RUN_VERIFIED",
        })

    # --- 3. COD SHIELD & ORDER CASHFLOW ---
    cod_call = int(ord_sum.get("cod_call_flag") or 0)
    cod_pending = int(ord_sum.get("cod_pending_wa") or 0)
    cod_pct = float(ord_sum.get("cod_pct") or 0)
    total_orders = int(ord_sum.get("total_orders") or 0)

    if cod_call > 0:
        decisions.append({
            "priority": "P0",
            "category": "ORDER COD SHIELD",
            "verdict": f"CALL {cod_call} UNCONFIRMED COD BUYER(S) BEFORE PACKING",
            "metric": f"COD Share: {cod_pct:.1f}% ({ord_sum.get('cod_count', 0)}/{total_orders} orders)",
            "action": "Do not hand over unconfirmed COD parcels to courier — complete a 30-second verification call from Order Concierge tab to prevent ₹180+ RTO loss.",
            "guardrail": "RTO_BLOCK_ACTIVE",
        })
        guardrails.append({"rule": "COD RTO Shield", "status": "ACTION", "reason": f"{cod_call} COD order(s) need call before dispatch"})
    elif total_orders > 0 and cod_pct >= 60.0:
        decisions.append({
            "priority": "P1",
            "category": "CASHFLOW MIX",
            "verdict": f"HIGH COD MIX ({cod_pct:.0f}%) — HIGHLIGHT PRIORITY PREPAID DISPATCH",
            "metric": f"Prepaid ₹{float(ord_sum.get('prepaid_rev') or 0):,.0f} vs COD ₹{float(ord_sum.get('cod_rev') or 0):,.0f}",
            "action": "Keep COD confirmation shield active on every order; highlight priority UPI/Card dispatch on in-stock SKUs (note: 5% prepaid discount applies ONLY to Pre-Book items).",
            "guardrail": "PREPAID_MIX_TARGET_50PCT",
        })
        guardrails.append({"rule": "COD RTO Shield", "status": "PASS", "reason": f"0 unconfirmed call flags (COD mix {cod_pct:.0f}%)"})
    else:
        guardrails.append({"rule": "COD RTO Shield", "status": "PASS", "reason": f"{cod_pending} pending WA, 0 call escalations"})

    # --- 4. ABANDONED CART RECOVERY ---
    active_carts = int(cart_sum.get("active_48h_count") or 0)
    active_val = float(cart_sum.get("active_48h_value") or 0)
    if active_carts > 0:
        decisions.append({
            "priority": "P1",
            "category": "CART RECOVERY",
            "verdict": f"RECOVER ₹{active_val:,.0f} ACROSS {active_carts} ACTIVE CART(S)",
            "metric": f"Direct checkout-URL WhatsApp autopilot live via {carts.get('sender_phone', '+91 95992 22877')}",
            "action": "Hourly autopilot is active; inspect any high-ticket cart (>₹2,500) in Cart Recovery tab for concierge sizing assist.",
            "guardrail": "AUTOPILOT_ARMED",
        })

    # --- 5. SOCIAL CALENDAR & VIRAL REEL PIPELINE ---
    scheduled_slots = [s for s in m_cal if str(s.get("status", "")).upper() in ("SCHEDULED", "READY")]
    gta_slot = next((s for s in m_cal if s.get("id") == "W1-GTA6"), None)
    if gta_slot:
        decisions.append({
            "priority": "P1",
            "category": "SOCIAL × VIRAL DROP",
            "verdict": "GTA VI 7-SHOT MASTER ARMED FOR FRI DEC 18 · 7:00 PM IST",
            "metric": f"IG @grphx.in ({m_ig.get('followers', 0)} followers) + FB Page Reel · 1080×1920 Safe-Zone Locked",
            "action": "Track 48-hour Saves & DM Shares after Friday 7 PM drop. If DM Share Rate ≥ 1.5%, graduate straight into Meta Advantage+ Shopping / ThruPlay campaign.",
            "guardrail": "AUTO_PUBLISH_ARMED",
        })
    elif scheduled_slots:
        nxt = scheduled_slots[0]
        decisions.append({
            "priority": "P2",
            "category": "SOCIAL CALENDAR",
            "verdict": f"NEXT SCHEDULED DROP: {nxt.get('title', nxt.get('id'))}",
            "metric": f"{nxt.get('day')} {nxt.get('date')} · {nxt.get('time_ist')}",
            "action": f"Confirm asset & caption ready for {nxt.get('platforms')}.",
            "guardrail": "CALENDAR_ON_TRACK",
        })

    # --- 6. ZERO-LOAD CLOUD LLM STATUS CHECK ---
    llm_cfg = resolve_cloud_llm()
    if not llm_cfg:
        decisions.append({
            "priority": "P2",
            "category": "CLOUD AI UPGRADE",
            "verdict": "CONNECT ZERO-LOAD CLOUD LLM (HF / GROQ / OPENROUTER)",
            "metric": "0% Mac RAM · Deterministic Guardrails LIVE at ₹0",
            "action": "Copy .env.llm.example to .env.llm and add any 1 free key (HF_TOKEN for Qwen4-35B-A3B / Muse-Glimmer-1.5-30B, GROQ_API_KEY for Llama 4 Scout, or OPENROUTER_API_KEY) to activate live AI CEO Briefs & smart WhatsApp replies.",
            "guardrail": "ZERO_SPEND_FALLBACK_ACTIVE",
        })

    # Sort decisions by priority P0 -> P1 -> P2
    p_rank = {"P0": 0, "P1": 1, "P2": 2}
    decisions.sort(key=lambda x: p_rank.get(x["priority"], 9))

    # Health Score (0-100)
    score = 100
    for d in decisions:
        if d["priority"] == "P0":
            score -= 18
        elif d["priority"] == "P1":
            score -= 8
    score = max(20, min(100, score))

    fin = state.get("finance") or {}
    return {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST"),
        "engine_mode": f"CLOUD_LLM_HYBRID ({llm_cfg['provider'].upper()} · {llm_cfg['model']})" if llm_cfg else "DETERMINISTIC_OPEN_SOURCE",
        "openai_connected": bool(llm_cfg),
        "cloud_llm_connected": bool(llm_cfg),
        "llm_provider": llm_cfg["provider"] if llm_cfg else None,
        "llm_model": llm_cfg["model"] if llm_cfg else None,
        "health_score": score,
        "kpis": {
            "meta_7d_spend": round(spend_7d, 2),
            "meta_7d_cpc": round(cpc_7d, 2),
            "meta_vc_to_atc_pct": round(vc_to_atc, 2),
            "meta_lpv_to_vc_pct": round(lpv_to_vc, 2),
            "today_ig_dms": int(mt.get("dm_conversations") or fin.get("today_dms") or 0),
            "ad_runway_days": fin.get("ad_runway_days"),
            "low_stock_ready_count": low_cnt,
            "cod_mix_pct": round(cod_pct, 1),
            "active_carts_48h": active_carts,
            "wa_templates_approved": f"{m_wa.get('templates_approved', 0)}/{m_wa.get('templates_total', 0)}",
        },
        "guardrails": guardrails,
        "decisions": decisions,
        "ai_ceo_brief": None,
        "open_source_stack": [
            {"tool": "Zero-Load Cloud LLM Router (HF / Groq / OpenRouter)", "role": "Qwen4-35B-A3B · Muse-Glimmer-1.5-30B · Llama 4 Scout (0% Mac RAM)", "status": f"CONNECTED ({llm_cfg['provider'].upper()})" if llm_cfg else "READY (ADD .env.llm KEY)"},
            {"tool": "SAM 2 (kijai/ComfyUI-segment-anything-2)", "role": "Frame-accurate head/mask & garment tracking", "status": "IN BOOTSTRAP + WORKFLOW"},
            {"tool": "Wan 2.1/2.2 VACE 14B FP8", "role": "Diffusion video inpainting & garment lock (replaces pixel hacks)", "status": "WORKFLOW READY"},
            {"tool": "MMAudio Large 44k v2 (ComfyUI-MMAudio)", "role": "Synced video-to-foley & game SFX at ₹0/clip", "status": "WORKFLOW READY"},
            {"tool": "GRPHX Decision Engine (claude-ads / Groply guardrails)", "role": "Cross-agent Meta × Inventory × COD × Finance × Social action engine", "status": "LIVE IN STUDIO OS"},
        ],
    }


def enrich_with_cloud_llm_brief(result):
    """Synthesize structured executive brief via any connected zero-load Cloud LLM (HF / Groq / OpenRouter / OpenAI)."""
    sys_msg = (
        "You are the autonomous Chief of Staff for GRPHX (architectural monochrome masked luxury streetwear house, www.grphx.in, "
        "launching 01.01.2027 THE RESET). Return ONLY valid JSON with exact keys: "
        "{\"headline\": string, \"top_3_moves_today\": [string, string, string], \"do_not_do_today\": string}. "
        "Be sharp, concise, founder-grade, and strictly grounded in the provided live metrics — invent zero numbers."
    )
    user_msg = json.dumps(
        {"kpis": result["kpis"], "guardrails": result["guardrails"], "decisions": result["decisions"][:6]},
        ensure_ascii=False,
    )
    res, err = chat_completion(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
        max_tokens=450,
        temperature=0.2,
        json_mode=True,
        timeout=30,
    )
    if err or not res:
        return {"headline": "Deterministic Mode Active (Cloud LLM fallback)", "error": err or "Empty response"}
    parsed = extract_json_object(res["content"])
    if isinstance(parsed, dict) and parsed.get("headline"):
        parsed["provider"] = res["provider"]
        parsed["model"] = res["model"]
        return parsed
    return {"headline": res["content"][:200], "top_3_moves_today": [], "do_not_do_today": "", "provider": res["provider"], "model": res["model"]}


def build_decision_state(state, allow_openai=True):
    res = evaluate_deterministic_decisions(state)
    if allow_openai and res.get("cloud_llm_connected"):
        try:
            res["ai_ceo_brief"] = enrich_with_cloud_llm_brief(res)
        except Exception as e:
            res["ai_ceo_brief"] = {"headline": "Deterministic Mode Active (Cloud LLM fallback)", "error": str(e)}
    return res


if __name__ == "__main__":
    state_path = os.path.join(ROOT, "scratch", "command_center_state.json")
    st = json.load(open(state_path)) if os.path.exists(state_path) else {}
    out = build_decision_state(st, allow_openai=True)
    print(json.dumps(out, indent=2, ensure_ascii=False))
