#!/usr/bin/env python3
"""
GRPHX Production WhatsApp Template Submitter
Submits GRPHX's silent-luxury abandoned cart recovery & COD confirmation templates
to Production WABA (1359544169389342 / +91 78369 63877).
Runs in --dry-run by default; pass --submit to submit to Meta for approval.
"""

import argparse
import json
import os
import urllib.error
import urllib.request

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
GRAPH = "https://graph.facebook.com/v21.0"
PROD_WABA = "1359544169389342"

TEMPLATES = [
    {
        "name": "grphx_cart_recovery_v1",
        "language": "en_US",
        "category": "MARKETING",
        "components": [
            {
                "type": "BODY",
                "text": "Hi {{1}}, your {{2}} is still reserved in your GRPHX bag. If you have any question on sizing, fabric weight, or delivery to your city, just reply here — our studio team will help directly.",
                "example": {
                    "body_text": [["Aarav", "Contrast Stitch Trackpant (Black / L)"]]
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
                        "text": "Return to bag",
                        "url": "https://www.grphx.in/{{1}}",
                        "example": ["https://www.grphx.in/cart"],
                    }
                ],
            },
        ],
    },
    {
        "name": "grphx_cart_sizing_concierge_v1",
        "language": "en_US",
        "category": "MARKETING",
        "components": [
            {
                "type": "BODY",
                "text": "Hi {{1}}, quick check-in on the {{2}} in your bag. Unsure between two sizes? Reply with your height and weight and we'll confirm your exact fit before dispatch.",
                "example": {
                    "body_text": [["Rhea", "Double-Waist Stripe Cutout Jeans (M)"]]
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
                        "text": "Resume checkout",
                        "url": "https://www.grphx.in/{{1}}",
                        "example": ["https://www.grphx.in/cart"],
                    }
                ],
            },
        ],
    },
]


def load_token():
    with open(os.path.join(ROOT, ".env.meta")) as f:
        for l in f:
            if l.strip().startswith("META_ACCESS_TOKEN="):
                return l.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("META_ACCESS_TOKEN missing in .env.meta")


def main():
    ap = argparse.ArgumentParser(description="Submit GRPHX WhatsApp Cart Recovery Templates")
    ap.add_argument("--submit", action="store_true", help="Actually submit templates to Meta for approval")
    args = ap.parse_args()

    print(f"Target Production WABA: {PROD_WABA} (Grphx · +91 78369 63877)")
    print(json.dumps(TEMPLATES, indent=2, ensure_ascii=False))

    if not args.submit:
        print("\n[DRY-RUN] Nothing submitted. Pass --submit to register these 2 templates on Meta WABA.")
        return

    tok = load_token()
    for tpl in TEMPLATES:
        req = urllib.request.Request(
            f"{GRAPH}/{PROD_WABA}/message_templates",
            data=json.dumps(tpl).encode("utf-8"),
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                print(f"SUBMITTED {tpl['name']}:", r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"ERROR submitting {tpl['name']} (HTTP {e.code}):", e.read().decode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()
