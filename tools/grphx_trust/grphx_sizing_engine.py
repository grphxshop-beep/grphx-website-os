#!/usr/bin/env python3
"""
GRPHX™ P1.2 Category-Aware Garment Sizing Engine (`grphx_sizing_engine.py`)
===========================================================================
Uses versioned category-specific size charts (`grphx_size_charts.json`) so T-shirts, Utility Shirts,
Bomber Shrugs, Sports Bras, Trackpants, Balloon Cargos, and Jeans each use their OWN silhouette fit logic.
Requires waist/chest/bust for high-confidence sizing and explicitly flags when a clarifying measurement is needed!
"""

import json
import re
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
CHARTS_PATH = WORKSPACE / "tools" / "grphx_trust" / "grphx_size_charts.json"


def load_size_charts() -> dict:
    return json.loads(CHARTS_PATH.read_text(encoding="utf-8"))


def normalize_category(garment_type: str = "", text: str = "") -> str:
    hay = f"{garment_type} {text}".lower()
    if any(k in hay for k in ("sports bra", "racerback", "bra")):
        return "sports_bra"
    if any(k in hay for k in ("bomber", "shrug")):
        return "bomber_shrug"
    if any(k in hay for k in ("balloon", "cargo")):
        return "balloon_cargo"
    if any(k in hay for k in ("jean", "denim", "barrel")):
        return "jeans"
    if any(k in hay for k in ("trackpant", "track pant", "lower", "jogger", "pant")):
        return "trackpant"
    if any(k in hay for k in ("utility shirt", "4-pocket", "shirt")):
        return "utility_shirt"
    return "tshirt"


def _extract_measurements(text: str) -> dict:
    t = (text or "").lower()
    out = {"waist_in": None, "chest_in": None, "bust_in": None, "height_cm": None, "weight_kg": None}

    m_waist = re.search(r"\bwaist\s*[:\-=]?\s*(\d{2})\b|\b(\d{2})\s*(?:in|inch|inches)?\s*waist\b", t)
    if m_waist:
        out["waist_in"] = int(m_waist.group(1) or m_waist.group(2))

    m_chest = re.search(r"\bchest\s*[:\-=]?\s*(\d{2})\b|\b(\d{2})\s*(?:in|inch|inches)?\s*chest\b", t)
    if m_chest:
        out["chest_in"] = int(m_chest.group(1) or m_chest.group(2))

    m_bust = re.search(r"\bbust\s*[:\-=]?\s*(\d{2})\b", t)
    if m_bust:
        out["bust_in"] = int(m_bust.group(1))

    m_cm = re.search(r"\b(1[4-9]\d|20\d)\s*cm\b", t)
    if m_cm:
        out["height_cm"] = int(m_cm.group(1))
    else:
        m_ft = re.search(r"\b([456])\s*(?:'|’|ft|feet)\s*(?:(\d{1,2})(?!\s*(?:kg|kgs|kilo|kilos|cm)))?", t)
        if m_ft:
            ft = int(m_ft.group(1))
            inch = int(m_ft.group(2)) if m_ft.group(2) else 0
            if 0 <= inch <= 11:
                out["height_cm"] = round((ft * 12 + inch) * 2.54)

    m_wt = re.search(r"\b(\d{2,3})\s*(?:kg|kgs|kilo|kilos)\b", t)
    if m_wt:
        out["weight_kg"] = int(m_wt.group(1))
    return out


def recommend_category_size(
    text: str,
    garment_type: str = "",
    fit_preference: str = "standard",
) -> dict:
    charts = load_size_charts()
    cat_key = normalize_category(garment_type, text)
    cat = charts["categories"][cat_key]
    meas = _extract_measurements(text)
    primary = cat["primary_metric"]
    sizes = cat["sizes"]
    size_order = list(sizes.keys())

    # 1. Exact primary body measurement match (HIGH CONFIDENCE)
    p_val = meas.get(primary)
    if p_val is not None:
        chosen = size_order[-1]
        for sz, spec in sizes.items():
            lo, hi = spec[primary]
            if lo <= p_val <= hi:
                chosen = sz
                break
            if p_val < lo:
                chosen = sz
                break
        if fit_preference == "relaxed" and size_order.index(chosen) < len(size_order) - 1:
            chosen = size_order[size_order.index(chosen) + 1]
        elif fit_preference == "fitted" and size_order.index(chosen) > 0:
            chosen = size_order[size_order.index(chosen) - 1]
        return {
            "chart_revision": charts["chart_revision"],
            "category": cat_key,
            "category_label": cat["label"],
            "fit_type": cat["fit_type"],
            "recommended_size": chosen,
            "confidence": "HIGH",
            "needs_clarification": False,
            "clarifying_question": "",
            "parsed_measurements": meas,
            "garment_spec": sizes[chosen],
            "note": f"Exact {primary.replace('_in','')} match ({p_val}\") on {cat['label']} ({cat['fit_type']}): Size {chosen}.",
        }

    # 2. Sports bra requires bust/underbust — NEVER guess from height/weight alone!
    if cat_key == "sports_bra":
        return {
            "chart_revision": charts["chart_revision"],
            "category": cat_key,
            "category_label": cat["label"],
            "fit_type": cat["fit_type"],
            "recommended_size": None,
            "confidence": "INSUFFICIENT",
            "needs_clarification": True,
            "clarifying_question": "For the Front-Zip Racerback Sports Bra, please share your bust measurement in inches (30–39\") so we lock the exact compression fit.",
            "parsed_measurements": meas,
            "note": "Bust measurement required for sculpted compression fit.",
        }

    # 3. Secondary fallback using height + weight (MEDIUM confidence + ask clarifying waist/chest!)
    h_cm = meas.get("height_cm")
    w_kg = meas.get("weight_kg")
    if h_cm is not None or w_kg is not None:
        best_sz = size_order[len(size_order) // 2]
        best_score = -999.0
        for sz, spec in sizes.items():
            score = 0.0
            if h_cm is not None and "height_cm" in spec:
                h_mid = sum(spec["height_cm"]) / 2.0
                score -= abs(h_cm - h_mid) * 0.6
            if w_kg is not None and "weight_kg" in spec:
                w_mid = sum(spec["weight_kg"]) / 2.0
                score -= abs(w_kg - w_mid) * 1.1
            if score > best_score:
                best_score = score
                best_sz = sz
        clarify_metric = "waist size in inches (e.g. 30, 32, 34)" if primary == "waist_in" else "chest measurement in inches (e.g. 38, 40, 42)"
        return {
            "chart_revision": charts["chart_revision"],
            "category": cat_key,
            "category_label": cat["label"],
            "fit_type": cat["fit_type"],
            "recommended_size": best_sz,
            "confidence": "MEDIUM_HEIGHT_WEIGHT_ONLY",
            "needs_clarification": True,
            "clarifying_question": f"To confirm 100% before dispatch on {cat['label']}, could you also share your {clarify_metric}?",
            "parsed_measurements": meas,
            "garment_spec": sizes[best_sz],
            "note": f"Provisional Size {best_sz} for {cat['label']} ({cat['fit_type']}) based on height/weight ({h_cm or '?'} cm / {w_kg or '?'} kg); confirm {clarify_metric} for exact lock.",
        }

    return {
        "chart_revision": charts["chart_revision"],
        "category": cat_key,
        "category_label": cat["label"],
        "fit_type": cat["fit_type"],
        "recommended_size": None,
        "confidence": "INSUFFICIENT",
        "needs_clarification": True,
        "clarifying_question": f"Please share your {'waist in inches' if primary == 'waist_in' else 'chest in inches'} plus height & weight for an exact {cat['label']} size.",
        "parsed_measurements": meas,
        "note": "Measurements required.",
    }
