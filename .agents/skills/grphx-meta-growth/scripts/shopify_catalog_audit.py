#!/usr/bin/env python3
"""
GRPHX Growth Agent — Live Shopify Catalog, Variant Availability & Ad-Readiness Auditor.

Pulls live catalog data from https://www.grphx.in/products.json (public storefront JSON,
no admin token required) and cross-references every product against local 4:5 studio PDP
videos in assets/grphx-pdp-*.mp4 so Meta Ads NEVER scale into out-of-stock sizes or
missing creative assets.
"""
import argparse
import datetime as dt
import glob
import json
import os
import urllib.request

STORE_URL = "https://www.grphx.in"
PRODUCTS_JSON_URL = f"{STORE_URL}/products.json?limit=250"

# Map Shopify handles -> local 4:5 studio video assets in assets/
HANDLE_VIDEO_MAP = {
    "black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit": ["grphx-pdp-contrast-black.mp4"],
    "white-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit": ["grphx-pdp-contrast-offwhite.mp4"],
    "minimal-black-relaxed-fit-track-pants": ["grphx-pdp-ziphem-black.mp4"],
    "grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white": ["grphx-pdp-artisan-cream.mp4", "grphx-pdp-artisan-black.mp4"],
    "the-signature-heavyweight-terry-tee-black": ["grphx-pdp-signature-black.mp4", "grphx-pdp-signature-offwhite.mp4"],
    "double-strap-crop-top": ["grphx-pdp-tank-grey.mp4", "grphx-pdp-tank-black.mp4"],
    "balloon-cargo-trackpant": ["grphx-pdp-cargo-grey.mp4", "grphx-pdp-cargo-black.mp4"],
    "white-full-sleeve-crop-top": ["grphx-pdp-croptop-white.mp4", "grphx-pdp-croptop-black.mp4", "grphx-pdp-croptop-grey.mp4"],
    "sculptural-trackpant-black": ["grphx-pdp-sculptural-black.mp4"],
    "4-pocket-utility-shirt": ["grphx-pdp-utility-white.mp4", "grphx-pdp-utility-black.mp4"],
    "sculptural-barrel-jeans-washed-black": ["grphx-pdp-barrel-jeans.mp4"],
    "double-waist-stripe-cutout-jeans-ice-blue": ["grphx-pdp-stripe-jeans.mp4"],
    "mock-neck-half-zip-top": ["grphx-pdp-mockzip-charcoal.mp4", "grphx-pdp-mockzip-beige.mp4"],
    "cropped-bomber-shrug-black": ["grphx-pdp-bomber-shrug.mp4"],
    "front-zip-racerback-sports-bra": ["grphx-pdp-zipbra-black.mp4", "grphx-pdp-zipbra-white.mp4"],
    "asymmetric-zip-tank-black": ["grphx-pdp-diagzip-tank.mp4"],
    "distressed-cotton-cap": ["grphx-pdp-cap-black.mp4", "grphx-pdp-cap-white.mp4"],
}


def fetch_products():
    req = urllib.request.Request(PRODUCTS_JSON_URL, headers={"User-Agent": "GRPHX-Growth-Agent/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8")).get("products", [])


def audit_catalog(products, assets_dir="assets"):
    existing_mp4s = {os.path.basename(p) for p in glob.glob(os.path.join(assets_dir, "grphx-pdp-*.mp4"))}
    rows = []
    for p in products:
        handle = p.get("handle", "")
        title = p.get("title", "")
        variants = p.get("variants", [])
        tags = [t.strip().lower() for t in (p.get("tags") or [])]
        is_preorder = "pre-order" in tags or "preorder" in tags

        avail_vars = [v for v in variants if v.get("available")]
        oos_vars = [v for v in variants if not v.get("available")]
        prices = sorted({float(v.get("price", 0)) for v in variants if v.get("price")})
        mrp = prices[0] if prices else 0.0

        mapped_vids = HANDLE_VIDEO_MAP.get(handle, [])
        present_vids = [v for v in mapped_vids if v in existing_mp4s]

        # Determine Ad Scaling Readiness
        avail_ratio = (len(avail_vars) / len(variants)) if variants else 0.0
        if not avail_vars:
            readiness = "DO NOT RUN ADS (SOLD OUT)"
        elif not present_vids:
            readiness = "NEEDS VIDEO ASSET"
        elif avail_ratio < 0.60:
            readiness = "CAUTION (LOW SIZE COVER)"
        elif is_preorder:
            readiness = "READY (PRE-ORDER ANGLE)"
        elif mrp <= 1800:
            readiness = "READY (GATEWAY / RETARGET)"
        else:
            readiness = "READY TO SCALE (TOF HERO)"

        rows.append({
            "handle": handle,
            "title": title,
            "url": f"{STORE_URL}/products/{handle}",
            "mrp": mrp,
            "total_variants": len(variants),
            "avail_variants": len(avail_vars),
            "oos_titles": [v.get("title", "") for v in oos_vars],
            "videos": present_vids,
            "is_preorder": is_preorder,
            "readiness": readiness,
        })
    return rows


def render_markdown(rows):
    lines = [
        f"# GRPHX Live Storefront Ad-Readiness & Inventory Audit ({dt.date.today().isoformat()})",
        "",
        f"- **Live Products Audited:** {len(rows)}",
        f"- **TOF Scale-Ready Heroes:** {sum(1 for r in rows if 'READY' in r['readiness'])}",
        f"- **Out-of-Stock / Caution SKUs:** {sum(1 for r in rows if 'SOLD OUT' in r['readiness'] or 'CAUTION' in r['readiness'])}",
        "",
        "| Product | MRP | Variants In Stock | 4:5 Videos Ready | Ad Scaling Status |",
        "|---|---:|---|---:|---|",
    ]
    for r in sorted(rows, key=lambda x: x["mrp"], reverse=True):
        stock_str = f"{r['avail_variants']}/{r['total_variants']}"
        if r["oos_titles"]:
            stock_str += f" (OOS: {', '.join(r['oos_titles'][:3])})"
        lines.append(
            f"| [{r['title']}]({r['url']}) | ₹{r['mrp']:,.0f} | {stock_str} | {len(r['videos'])} | **{r['readiness']}** |"
        )
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Audit live GRPHX Shopify catalog for Meta Ads scaling readiness.")
    ap.add_argument("--out", default="scratch/meta_reports/shopify_ad_readiness.md")
    ap.add_argument("--json-out", default="scratch/meta_reports/shopify_catalog.json")
    args = ap.parse_args()

    products = fetch_products()
    rows = audit_catalog(products)
    md = render_markdown(rows)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    with open(args.json_out, "w", encoding="utf-8") as f:
        json.dump({"pulled_at": dt.datetime.now().isoformat(timespec="seconds"), "products": rows}, f, indent=2)

    print(md)
    print(f"SAVED: {args.out}")


if __name__ == "__main__":
    main()
