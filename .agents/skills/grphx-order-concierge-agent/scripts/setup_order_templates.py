#!/usr/bin/env python3
"""
Submit & check GRPHX Order Lifecycle + COD Shield + Mask UGC WhatsApp templates
on Production WABA 1359544169389342 (Grphx · +91 95992 22877).
"""

import argparse
import json
import os
import urllib.error
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
WABA_ID = "1359544169389342"
GRAPH = "https://graph.facebook.com/v21.0"

TEMPLATES = [
    {
        "name": "grphx_order_confirmed_v1",
        "language": "en_US",
        "category": "UTILITY",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX Order {{1}} Confirmed.\n\n"
                    "Hi {{2}}, we have received your order for {{3}}. "
                    "Estimated dispatch: {{4}}. "
                    "If you need any size or address adjustment before dispatch, reply here."
                ),
                "example": {
                    "body_text": [[
                        "#1042",
                        "Aarav",
                        "Contrast Stitch Trackpant (Black / L)",
                        "within 48 hours",
                    ]]
                },
            },
            {
                "type": "FOOTER",
                "text": "GRPHX Studio · www.grphx.in",
            },
        ],
    },
    {
        "name": "grphx_cod_confirm_v1",
        "language": "en_US",
        "category": "UTILITY",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX COD Verification — Order {{1}}.\n\n"
                    "Hi {{2}}, please confirm your Cash on Delivery order ({{3}}) "
                    "for {{4}} delivering to {{5}} so our studio can prioritize dispatch."
                ),
                "example": {
                    "body_text": [[
                        "#1043",
                        "Rohan",
                        "Rs. 1,999",
                        "Contrast Stitch Trackpant (Black / L)",
                        "Mumbai",
                    ]]
                },
            },
            {
                "type": "FOOTER",
                "text": "GRPHX Studio · Reply YES to confirm dispatch",
            },
            {
                "type": "BUTTONS",
                "buttons": [
                    {"type": "QUICK_REPLY", "text": "Confirm Dispatch"},
                    {"type": "QUICK_REPLY", "text": "Need Size Help"},
                ],
            },
        ],
    },
    {
        "name": "grphx_order_shipped_v1",
        "language": "en_US",
        "category": "UTILITY",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "GRPHX Order {{1}} Dispatched.\n\n"
                    "Hi {{2}}, your parcel has left our studio via {{3}} (AWB: {{4}}). "
                    "Track your shipment here: {{5}} — reply if you need delivery assistance."
                ),
                "example": {
                    "body_text": [[
                        "#1042",
                        "Aarav",
                        "Delhivery",
                        "149082736451",
                        "https://www.grphx.in/pages/track-order",
                    ]]
                },
            },
            {
                "type": "FOOTER",
                "text": "GRPHX Studio · Support: +91 78369 72877",
            },
        ],
    },
    {
        "name": "grphx_mask_ugc_checkin_v1",
        "language": "en_US",
        "category": "MARKETING",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "Hi {{1}}, hope your {{2}} and OBJECT 00 (The Mask) arrived cleanly.\n\n"
                    "Put the mask on, shoot a frame, and tag @grphx.in — our favorite fits get featured on our stories and archive."
                ),
                "example": {
                    "body_text": [[
                        "Aarav",
                        "Contrast Stitch Trackpant (Black / L)",
                    ]]
                },
            },
            {
                "type": "FOOTER",
                "text": "GRPHX · Reply STOP to opt out.",
            },
            {
                "type": "BUTTONS",
                "buttons": [
                    {
                        "type": "URL",
                        "text": "Visit @grphx.in",
                        "url": "https://www.instagram.com/grphx.in/",
                    }
                ],
            },
        ],
    },
]


def load_token():
    env = {}
    with open(os.path.join(ROOT, ".env.meta")) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip("'\"")
    return env["META_ACCESS_TOKEN"]


def main():
    ap = argparse.ArgumentParser(description="GRPHX Order Lifecycle WhatsApp Templates")
    ap.add_argument("--submit", action="store_true", help="Submit templates to Meta WABA")
    ap.add_argument("--status", action="store_true", help="Check current Meta approval status")
    args = ap.parse_args()

    token = load_token()
    if args.status:
        url = f"{GRAPH}/{WABA_ID}/message_templates?fields=name,status,category,language&limit=50&access_token={token}"
        data = json.loads(urllib.request.urlopen(url, timeout=20).read().decode())
        for t in data.get("data", []):
            print(f"{t['name']:34s} | {t['category']:10s} | {t['status']}")
        return

    if not args.submit:
        print(json.dumps(TEMPLATES, indent=2))
        return

    for tpl in TEMPLATES:
        req = urllib.request.Request(
            f"{GRAPH}/{WABA_ID}/message_templates",
            data=json.dumps(tpl).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
            print(f"[SUBMITTED] {tpl['name']} ({tpl['category']}) -> id={res.get('id')} status={res.get('status')}")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(f"[ERR] {tpl['name']} HTTP {e.code}: {body[:260]}")


if __name__ == "__main__":
    main()
