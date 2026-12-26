#!/usr/bin/env python3
"""
GRPHX™ — Autonomous Instagram DM & Reel Comment Auto-Closer Agent
- Official Meta Instagram Graph & Messaging API (zero ManyChat recurring cost)
- Real-time IG DM & Reel Comment webhook ingestion (/webhook/instagram)
- Click-to-DM Ad (`referral.ad_id`), Shared Post/Reel (`attachments`), Story Reply (`reply_to`),
  and Postback/Ice-Breaker context resolution with live Meta Ads Creative Index
- Per-sender conversation context memory (`ig_sender_context`) + `mid` & burst deduplication
- Multi-SKU Look support (e.g. Architectural Utility: Cropped Bomber Shrug + Zip Sports Bra + Balloon Cargo)
- Instant height/weight -> S/M/L/XL fit recommendation + exact www.grphx.in PDP checkout links
- Zero-Load Cloud LLM concierge fallback with strict anti-hallucination product guardrails
- SQLite lead/conversation & 01.01.2027 waitlist ledger
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[4]
OUT_DIR = WORKSPACE / "scratch" / "ig_dm_closer"
DB_PATH = OUT_DIR / "ig_dm_ledger.db"
LATEST_JSON = OUT_DIR / "ig_dm_latest.json"
RAW_WEBHOOK_LOG = OUT_DIR / "webhook_raw.jsonl"
INV_JSON = WORKSPACE / "scratch" / "inventory_reports" / "inventory_latest.json"

GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_IG_ID = "17841472159385447"
DEFAULT_FB_PAGE_ID = "637993766074627"

sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_command_center"))
try:
    from cloud_llm_client import chat_completion, resolve_cloud_llm
except Exception:
    chat_completion = None
    resolve_cloud_llm = lambda: None
try:
    import grphx_dm_brain as dm_brain
except Exception:
    dm_brain = None

IST = timezone(timedelta(hours=5, minutes=30))

# Curated fallback routes (always enriched with live Shopify inventory & pricing when available).
# Ordered from MOST SPECIFIC to LEAST SPECIFIC so composite silhouettes never collide with generic nouns.
CATALOG_ROUTES = [
    {
        "key": "double-waist-stripe-cutout-jeans-ice-blue",
        "handle": "double-waist-stripe-cutout-jeans-ice-blue",
        "title": "DOUBLE-WAIST STRIPE CUTOUT JEANS — ICE BLUE",
        "patterns": [
            r"double[\s-]*waist",
            r"stripe[\s-]*cutout",
            r"stripe[\s-]*(?:denim|jeans)",
            r"cutout[\s-]*(?:denim|jeans)",
            r"ice[\s-]*blue[\s-]*(?:denim|jeans)",
        ],
        "broad_patterns": [r"\bdenim\b", r"\bjeans\b"],
        "is_preorder": True,
        "price_val": 4999,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹4,999 · Drop 01 Limited First Batch",
        "url": "https://www.grphx.in/products/double-waist-stripe-cutout-jeans-ice-blue",
        "fit_note": "Unisex loose straight-leg non-stretch denim (S=25-26\", M=27-28\", L=28-30\", XL=30-32\").",
    },
    {
        "key": "sculptural-barrel-jeans-washed-black",
        "handle": "sculptural-barrel-jeans-washed-black",
        "title": "SCULPTURAL BARREL JEANS — WASHED BLACK",
        "patterns": [
            r"sculptural[\s-]*barrel",
            r"barrel[\s-]*(?:jeans|denim)",
            r"curved[\s-]*seam[\s-]*barrel",
            r"\bbarrel\b",
            r"washed[\s-]*black[\s-]*(?:jeans|denim)",
        ],
        "is_preorder": True,
        "price_val": 4799,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹4,799 · Drop 01 Limited First Batch",
        "url": "https://www.grphx.in/products/sculptural-barrel-jeans-washed-black",
        "fit_note": "Extreme baggy unisex barrel-leg in rigid washed charcoal denim (S–XL).",
    },
    {
        "key": "cropped-bomber-shrug-black",
        "handle": "cropped-bomber-shrug-black",
        "title": "CROPPED BOMBER SHRUG — BLACK",
        "patterns": [
            r"cropped[\s-]*bomber",
            r"bomber[\s-]*shrug",
            r"\bbomber\b",
            r"\bshrug\b",
            r"cropped[\s-]*jacket",
            r"\bbolero\b",
        ],
        "is_preorder": True,
        "price_val": 2499,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹2,499 · Drop 01 Limited First Batch",
        "url": "https://www.grphx.in/products/cropped-bomber-shrug-black",
        "fit_note": "Ultra-short architectural bomber shrug (S / M / L — take usual size or size up for wider shoulders).",
    },
    {
        "key": "front-zip-racerback-sports-bra",
        "handle": "front-zip-racerback-sports-bra",
        "title": "FRONT-ZIP RACERBACK SPORTS BRA",
        "patterns": [
            r"front[\s-]*zip[\s-]*(?:racerback[\s-]*)?(?:sports[\s-]*)?bra",
            r"zip[\s-]*sports[\s-]*bra",
            r"sports[\s-]*bra",
            r"\bracerback\b",
        ],
        "is_preorder": True,
        "price_val": 1499,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹1,499 · Drop 01 Limited First Batch",
        "url": "https://www.grphx.in/products/front-zip-racerback-sports-bra",
        "fit_note": "Structured front-zip racerback sports bra in Black & White (S–XL).",
    },
    {
        "key": "balloon-cargo-trackpant",
        "handle": "balloon-cargo-trackpant",
        "title": "BALLOON CARGO TRACKPANT",
        "patterns": [
            r"balloon[\s-]*cargo",
            r"\bballoon\b",
            r"\bcargo\b",
            r"\bparachute\b",
        ],
        "is_preorder": True,
        "price_val": 2499,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹2,499 · Drop 01 · S–XL (2XL/3XL Made to Order)",
        "url": "https://www.grphx.in/products/balloon-cargo-trackpant",
        "fit_note": "High-waisted extreme balloon-baggy cargo in Black & Grey with adjustable bungee hems.",
    },
    {
        "key": "sculptural-trackpant-black",
        "handle": "sculptural-trackpant-black",
        "title": "SCULPTURAL TRACKPANT — BLACK",
        "patterns": [
            r"sculptural[\s-]*track[\s-]*pant",
            r"sculptural[\s-]*lower",
        ],
        "is_preorder": True,
        "price_val": 3299,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹3,299 · Drop 01 Limited First Batch",
        "url": "https://www.grphx.in/products/sculptural-trackpant-black",
        "fit_note": "Architectural structured wide-leg sculptural trackpant (S–XL).",
    },
    {
        "key": "minimal-black-relaxed-fit-track-pants",
        "handle": "minimal-black-relaxed-fit-track-pants",
        "title": "ZIP-HEM TRACKPANT — BLACK",
        "patterns": [
            r"zip[\s-]*hem",
            r"unzip[\s-]*the[\s-]*difference",
            r"minimal[\s-]*black[\s-]*track",
        ],
        "is_preorder": False,
        "price_val": 1799,
        "status": "IN STOCK — Dispatches in 48 Hours",
        "price": "₹1,799 · Free India Shipping · COD Available (10% advance >₹1,599)",
        "url": "https://www.grphx.in/products/minimal-black-relaxed-fit-track-pants",
        "fit_note": "330 GSM heavyweight wide-leg with rear metal zip-hem gussets (S–XL).",
    },
    {
        "key": "black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit",
        "handle": "black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit",
        "title": "CONTRAST STITCH TRACKPANT (330 GSM)",
        "patterns": [
            r"contrast[\s-]*stitch",
            r"saddle[\s-]*stitch",
            r"330\s*gsm[\s-]*(?:track|lower|pant)",
        ],
        "broad_patterns": [r"track[\s-]*pant", r"\btrackpants?\b", r"\blower\b", r"330\s*gsm"],
        "is_preorder": False,
        "price_val": 1799,
        "status": "IN STOCK — Dispatches in 48 Hours (Full S/M/L/XL)",
        "price": "₹1,799 · Free India Shipping · COD Available (10% advance >₹1,599)",
        "url": "https://www.grphx.in/products/black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit",
        "fit_note": "330 GSM relaxed wide-leg architectural drape in Black & Off-White (S=28-30\", M=30-32\", L=32-34\", XL=34-36\").",
    },
    {
        "key": "4-pocket-utility-shirt",
        "handle": "4-pocket-utility-shirt",
        "title": "4-POCKET UTILITY SHIRT",
        "patterns": [
            r"4[\s-]*pocket",
            r"four[\s-]*pocket",
            r"utility[\s-]*shirt",
            r"cropped[\s-]*boxy[\s-]*shirt",
            r"\bshirt\b",
        ],
        "is_preorder": True,
        "price_val": 2499,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹2,499 · Drop 01 · Boxy Drop-Shoulder S–XL",
        "url": "https://www.grphx.in/products/4-pocket-utility-shirt",
        "fit_note": "Boxy oversized Japanese workwear fit in Black & White with four 3D bellows pockets.",
    },
    {
        "key": "mock-neck-half-zip-top",
        "handle": "mock-neck-half-zip-top",
        "title": "MOCK-NECK HALF-ZIP TOP",
        "patterns": [
            r"mock[\s-]*neck",
            r"half[\s-]*zip",
        ],
        "is_preorder": True,
        "price_val": 2799,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹2,799 · Drop 01 · Beige & Charcoal Grey (M–XL)",
        "url": "https://www.grphx.in/products/mock-neck-half-zip-top",
        "fit_note": "Structured mock-neck half-zip silhouette in Beige & Charcoal Grey (M / L / XL).",
    },
    {
        "key": "asymmetric-zip-tank-black",
        "handle": "asymmetric-zip-tank-black",
        "title": "ASYMMETRIC ZIP TANK — BLACK",
        "patterns": [
            r"asymmetric[\s-]*(?:zip[\s-]*)?tank",
            r"zip[\s-]*tank",
            r"\btank\b",
        ],
        "is_preorder": True,
        "price_val": 1599,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹1,599 · Drop 01 · Slim Ribbed M / L / XL",
        "url": "https://www.grphx.in/products/asymmetric-zip-tank-black",
        "fit_note": "Slim contoured vertical rib knit with diagonal full-length metallic silver zip.",
    },
    {
        "key": "white-full-sleeve-crop-top",
        "handle": "white-full-sleeve-crop-top",
        "title": "FULL-SLEEVE CROP TOP",
        "patterns": [
            r"full[\s-]*sleeve[\s-]*crop",
            r"long[\s-]*sleeve[\s-]*crop",
        ],
        "is_preorder": True,
        "price_val": 1499,
        "status": "DROPS 01.01.2027 (Early Access Waitlist)",
        "price": "₹1,499 · Drop 01 · Black, Grey & White (S–XL)",
        "url": "https://www.grphx.in/products/white-full-sleeve-crop-top",
        "fit_note": "Contoured full-sleeve architectural crop top in Black, Grey & White (S–XL).",
    },
    {
        "key": "double-strap-crop-top",
        "handle": "double-strap-crop-top",
        "title": "DOUBLE-STRAP CROP TOP",
        "patterns": [
            r"double[\s-]*strap",
            r"no[\s-]*bra[\s-]*needed",
            r"crop[\s-]*top",
        ],
        "is_preorder": False,
        "price_val": 1699,
        "status": "IN STOCK — Dispatches in 48 Hours (Last Pieces · One Size)",
        "price": "₹1,699 · Free India Shipping · COD Available (10% advance >₹1,599)",
        "url": "https://www.grphx.in/products/double-strap-crop-top",
        "fit_note": "Sculpted high-stretch ribbed knit with built-in support (One Size · Black & Grey).",
    },
    {
        "key": "distressed-cotton-cap",
        "handle": "distressed-cotton-cap",
        "title": "DISTRESSED COTTON CAP",
        "patterns": [
            r"distressed[\s-]*(?:cotton[\s-]*)?cap",
            r"cotton[\s-]*cap",
            r"\bcap\b",
        ],
        "is_preorder": False,
        "price_val": 1699,
        "status": "IN STOCK — Dispatches in 48 Hours (Last Pieces · One Size)",
        "price": "₹1,699 · Free India Shipping · COD Available (10% advance >₹1,599)",
        "url": "https://www.grphx.in/products/distressed-cotton-cap",
        "fit_note": "6-panel distressed matte cotton twill with hand-frayed crest (One Size · Black & White).",
    },
    {
        "key": "grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white",
        "handle": "grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white",
        "title": "ARTISAN TEE",
        "patterns": [
            r"artisan[\s-]*tee",
            r"\bartisan\b",
        ],
        "is_preorder": False,
        "price_val": 1099,
        "status": "IN STOCK — Dispatches in 48 Hours (Full S/M/L/XL)",
        "price": "₹1,099 · Free India Shipping + COD Available",
        "url": "https://www.grphx.in/products/grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white",
        "fit_note": "Boxy heavyweight drop-shoulder drape in Black & White. Take usual size for oversized fit.",
    },
    {
        "key": "the-signature-heavyweight-terry-tee-black",
        "handle": "the-signature-heavyweight-terry-tee-black",
        "title": "SIGNATURE TEE",
        "patterns": [
            r"signature[\s-]*(?:piping[\s-]*)?(?:terry[\s-]*)?tee",
            r"piping[\s-]*tee",
            r"terry[\s-]*tee",
        ],
        "broad_patterns": [r"\btee\b", r"\btees\b", r"t[\s-]*shirt"],
        "is_preorder": False,
        "price_val": 1099,
        "status": "IN STOCK — Dispatches in 48 Hours (Final Batch)",
        "price": "₹1,099 · Free India Shipping + COD Available",
        "url": "https://www.grphx.in/products/the-signature-heavyweight-terry-tee-black",
        "fit_note": "Heavyweight terry oversized tee in Black & Off-White. Take usual size for oversized fit.",
    },
]

# Curated Look / Ad Creative Bundles (handles posts & Click-to-DM Ads that showcase multiple pieces together)
LOOK_BUNDLES = [
    {
        "look_key": "architectural-utility",
        "look_name": "Architectural Utility",
        "ad_ids": {"120257401978110670"},
        "media_ids": {"18120355910034544"},
        "story_ids": {"637993766074627_122220536984941642"},
        "text_patterns": [
            r"architectural[\s-]*utility",
            r"dm02\s*\|\s*cropped\s+bomber\s+shrug",
            r"cropped\s+bomber\s+shrug\s*&\s*reset\s+drop",
            r"the\s+reset\s*[—–-]\s*chapter\s+001\s+drops\s+01\.01\.2027",
        ],
        "handles": [
            "cropped-bomber-shrug-black",
            "front-zip-racerback-sports-bra",
            "balloon-cargo-trackpant",
        ],
        "is_preorder": True,
        "launch_note": (
            "It launches on 01.01.2027. Waitlist members get the private link + 5% OFF code on WhatsApp "
            "at 7pm IST on 1 Jan (before the 8pm public drop)."
        ),
        "cta": "To join the waitlist, reply with your WhatsApp number, your usual size (or height & weight), and which piece you want.",
    },
    {
        "look_key": "dm01-double-waist-denim",
        "look_name": "Double-Waist Stripe Cutout Jeans — Ice Blue",
        "ad_ids": {"120257401977950670"},
        "media_ids": {"17932568289440973"},
        "story_ids": {"637993766074627_122220536960941642"},
        "text_patterns": [
            r"dm01\s*\|\s*double[\s-]*waist",
            r"double[\s-]*waist\s+stripe\s+denim\s*[—–-]\s*drops\s+01\.01\.2027",
        ],
        "handles": ["double-waist-stripe-cutout-jeans-ice-blue"],
        "is_preorder": True,
        "launch_note": (
            "It launches on 01.01.2027. Waitlist members get the private link + 5% OFF code on WhatsApp "
            "at 7pm IST on 1 Jan (1 hour before the 8pm public drop)."
        ),
        "cta": "To join the waitlist, reply with your WhatsApp number and your usual size (or height & weight for an exact fit check).",
    },
]

DEFAULT_KEYWORD_RULES = [
    {"keyword": "AD / POST SHARE", "channel": "DM AUTO-CONTEXT", "target": "Reads Ad ID / Shared Post / Look Bundle -> Exact Pieces + Prices", "active": True},
    {"keyword": "RESET", "channel": "DM + REEL COMMENT", "target": "01.01.2027 Drop + 7pm IST WhatsApp Early Access Waitlist", "active": True},
    {"keyword": "DENIM", "channel": "DM + REEL COMMENT", "target": "Double-Waist Stripe Cutout Jeans PDP + Size Guide", "active": True},
    {"keyword": "BOMBER / CARGO / BRA", "channel": "DM + REEL COMMENT", "target": "Architectural Utility Look (Cropped Bomber Shrug / Sports Bra / Balloon Cargo)", "active": True},
    {"keyword": "SIZE / HEIGHT", "channel": "DM AUTO-FIT", "target": "Instant Height/Weight -> S/M/L/XL Lock for Active Product Context", "active": True},
    {"keyword": "TRACKPANT", "channel": "DM + REEL COMMENT", "target": "330 GSM Contrast Stitch / Zip-Hem Trackpant (48h Dispatch)", "active": True},
]

# Non-discriminating words that must NEVER trigger a product match by themselves
GENERIC_STOPWORDS = {
    "the", "and", "for", "with", "grphx", "price", "link", "size", "sizes", "available",
    "cod", "reset", "drop", "bro", "hey", "hello", "please", "send", "want", "need",
    "kya", "hai", "in", "of", "on", "to", "can", "get", "more", "info", "this", "that",
    "about", "details", "detail", "how", "much", "cost", "buy", "order", "from", "you",
    "your", "are", "what", "which", "chapter", "drops", "launch", "launching", "waitlist",
    "preorder", "pre", "ready", "ship", "stock", "fit", "fits", "oversized", "heavyweight",
    "relaxed", "comfort", "cotton", "minimal", "dual", "tone", "urban", "essential",
    "premium", "default", "unisex", "black", "white", "off", "grey", "gray", "beige",
    "charcoal", "blue", "ice", "washed", "color", "colour", "top", "pant", "pants",
}

COLOR_TOKENS = {"black", "white", "off-white", "offwhite", "grey", "gray", "beige", "charcoal", "ice-blue", "blue"}

DEICTIC_GENERIC_RE = re.compile(
    r"^\s*(?:hi|hey|hello|hii+|yo|hola|namaste|bro|sir|ma'?am)?[\s,!.\-]*("
    r"can i get more info(?:rmation)?(?: on this| about this)?|"
    r"more info(?:rmation)?(?: on this| please)?|"
    r"info(?: please| on this)?|"
    r"details?(?: please| on this)?|"
    r"price(?:\s*please|\s*pls|\?)?|"
    r"pp\??|"
    r"how much(?: is this| for this)?\??|"
    r"link(?:\s*please|\s*pls|\?)?|"
    r"available\??|"
    r"is this available\??|"
    r"interested|"
    r"i'?m interested(?: in this)?|"
    r"tell me more(?: about this)?|"
    r"what(?:'s| is) the price(?: of this)?\??"
    r")[\s?!.]*$",
    re.I,
)

ACK_ONLY_RE = re.compile(
    r"^\s*(?:ok|okay|okk+|k|kk|thanks|thank\s*you|thx|ty|cool|nice|great|sure|noted|done|alright|got\s*it|np|welcome|haha+|lol|lmao|hmm+|yep|yup|yes|no|👍|🔥|❤️|🖤|😍|😂|🙏|🙌|💯|✨|👌|🤍)+\s*[!.]*$",
    re.I,
)

COLLAB_RE = re.compile(
    r"\b(collab|collaboration|collaborate|influencer|sponsorship|sponsor|campus|cultural\s+fest|festival|event\s+sponsorship|model\s*[•|/]\s*influencer|barter|pr\s+package|brand\s+ambassador|partnership|partnerships|ugc\s+creator|content\s+creator|shoot\s+with\s+you)\b",
    re.I,
)


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def load_env() -> dict:
    env = {k: str(v).strip().strip('"').strip("'") for k, v in os.environ.items()}
    for fn in (".env.meta", ".env.llm", ".env.shopify"):
        p = WORKSPACE / fn
        if p.exists():
            for ln in p.read_text(encoding="utf-8").splitlines():
                ln = ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                k, v = ln.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def init_db() -> sqlite3.Connection:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ig_interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            channel TEXT NOT NULL,
            ig_handle TEXT NOT NULL,
            ig_user_id TEXT DEFAULT '',
            media_id TEXT DEFAULT '',
            comment_id TEXT DEFAULT '',
            inbound_text TEXT NOT NULL,
            detected_intent TEXT NOT NULL,
            matched_sku TEXT DEFAULT '',
            recommended_size TEXT DEFAULT '',
            reply_text TEXT NOT NULL,
            checkout_link TEXT DEFAULT '',
            sent_live INTEGER DEFAULT 0,
            action_status TEXT DEFAULT '',
            lead_stage TEXT DEFAULT 'NEW'
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ig_processed_mids (
            mid TEXT PRIMARY KEY,
            sender_id TEXT DEFAULT '',
            created_at REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ig_sender_context (
            sender_id TEXT PRIMARY KEY,
            ig_handle TEXT DEFAULT '',
            source_type TEXT DEFAULT '',
            ad_id TEXT DEFAULT '',
            media_id TEXT DEFAULT '',
            story_id TEXT DEFAULT '',
            context_title TEXT DEFAULT '',
            context_text TEXT DEFAULT '',
            look_key TEXT DEFAULT '',
            matched_handles_json TEXT DEFAULT '[]',
            has_unresolved_attachment INTEGER DEFAULT 0,
            thread_mode TEXT DEFAULT '',
            updated_at REAL NOT NULL
        )
        """
    )
    try:
        conn.execute("ALTER TABLE ig_sender_context ADD COLUMN thread_mode TEXT DEFAULT ''")
    except Exception:
        pass
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ig_ad_cache (
            ad_id TEXT PRIMARY KEY,
            ad_name TEXT DEFAULT '',
            title TEXT DEFAULT '',
            body TEXT DEFAULT '',
            effective_media_id TEXT DEFAULT '',
            effective_story_id TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            fetched_at REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ig_waitlist_leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            ig_handle TEXT DEFAULT '',
            ig_user_id TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            size TEXT DEFAULT '',
            interest TEXT DEFAULT '',
            raw_text TEXT DEFAULT ''
        )
        """
    )
    conn.commit()
    return conn


def log_raw_webhook(body: dict) -> None:
    """Append compact raw webhook JSONL for auditing Meta payload formats (capped at ~500 lines)."""
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        entry = {"ts": now_ist(), "epoch": round(time.time(), 2), "body": body}
        with RAW_WEBHOOK_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        # Keep file compact
        if RAW_WEBHOOK_LOG.stat().st_size > 400_000:
            lines = RAW_WEBHOOK_LOG.read_text(encoding="utf-8", errors="ignore").splitlines()[-300:]
            RAW_WEBHOOK_LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass


def _graph_get(url: str, timeout: int = 12) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")[:240]
        except Exception:
            err_body = str(e)
        return {"_error": f"HTTP {e.code}: {err_body}"}
    except Exception as e:
        return {"_error": str(e)}


def extract_phone_number(text: str) -> str:
    """Extract a 10-digit Indian WhatsApp/mobile number if present (avoiding heights/weights/dates)."""
    if not text:
        return ""
    m = re.search(r"(?<!\d)(?:\+?91[\s\-]?)?([6-9](?:[\s\-]?\d){9})(?!\d)", text)
    if not m:
        return ""
    digits = re.sub(r"\D", "", m.group(1))
    return digits if len(digits) == 10 else ""


def extract_explicit_size(text: str) -> str:
    """Extract an explicitly stated garment size like 'size M', 'L size', 'XL', '2XL'."""
    if not text:
        return ""
    m = re.search(r"\bsize\s*[:\-=]?\s*(3xl|2xl|xxl|xl|xs|s|m|l|small|medium|large)\b", text, re.I)
    if not m:
        m = re.search(r"\b(3xl|2xl|xxl|xl|small|medium|large)\s*size\b", text, re.I)
    if not m:
        # Standalone short size token when customer says "9876543210, M, bomber"
        m = re.search(r"(?:^|[,\s/])(3xl|2xl|xxl|xl)(?:$|[,\s/])", text, re.I)
    if not m:
        return ""
    raw = m.group(1).upper()
    return {"SMALL": "S", "MEDIUM": "M", "LARGE": "L", "XXL": "2XL"}.get(raw, raw)


def recommend_size_from_text(text: str) -> tuple[str, str]:
    """Extract height (ft/in or cm) and weight (kg) from Hinglish/English DM -> exact GRPHX size."""
    # Remove phone numbers and dates like 01.01.2027 first so they never trigger height/weight regexes!
    scrubbed = re.sub(r"\b(?:\+?91[\s\-]?)?[6-9]\d{9}\b", " ", text or "")
    scrubbed = re.sub(r"\b01\.01(?:\.2027)?\b", " ", scrubbed)
    low = scrubbed.lower()
    height_cm = None
    weight_kg = None

    m_ft = re.search(r"\b([456])\s*(?:'|’|ft|feet)(?:\s*(1[01]|\d)\b(?!\s*(?:kg|kgs|kilo|kilos|cm)))?", low)
    if not m_ft:
        m_ft = re.search(r"\b([56])\.(\d{1,2})\b", low)
    if m_ft:
        ft = int(m_ft.group(1))
        inch = int(m_ft.group(2) or 0)
        if 4 <= ft <= 6 and 0 <= inch <= 11:
            height_cm = round((ft * 12 + inch) * 2.54)

    if height_cm is None:
        m_cm = re.search(r"\b(1[4-9]\d|20\d)\s*cm\b", low)
        if m_cm:
            height_cm = int(m_cm.group(1))

    m_kg = re.search(r"\b(\d{2,3})\s*(?:kg|kgs|kilo|kilos)\b", low)
    if m_kg:
        val = int(m_kg.group(1))
        if 38 <= val <= 135:
            weight_kg = val

    m_waist = re.search(r"\bwaist\s*(?:is\s*)?(2[5-9]|3[0-8])\b", low)
    waist_in = int(m_waist.group(1)) if m_waist else None

    if waist_in:
        if waist_in <= 29:
            sz = "S"
        elif waist_in <= 31:
            sz = "M"
        elif waist_in <= 33:
            sz = "L"
        else:
            sz = "XL"
        return sz, f"For a {waist_in}\" waist, lock Size {sz} for the intended GRPHX wide-leg drape."

    if height_cm is None and weight_kg is None:
        return "", ""

    score = 0
    if weight_kg is not None:
        if weight_kg < 57:
            score = 1
        elif weight_kg < 68:
            score = 2
        elif weight_kg < 80:
            score = 3
        else:
            score = 4
    if height_cm is not None:
        h_score = 1 if height_cm < 166 else (2 if height_cm < 175 else (3 if height_cm < 183 else 4))
        score = max(score, h_score) if weight_kg is None else round((score + h_score) / 2 + 0.1)

    sz = {1: "S", 2: "M", 3: "L", 4: "XL"}.get(max(1, min(4, int(score))), "M")
    stats = []
    if height_cm:
        stats.append(f"{height_cm} cm")
    if weight_kg:
        stats.append(f"{weight_kg} kg")
    stat_str = " / ".join(stats)
    return sz, f"At {stat_str}, Size {sz} gives you the signature architectural GRPHX drape (size down once only if you prefer a cleaner hem break)."


def load_dynamic_shopify_catalog() -> list[dict]:
    """Auto-load EVERY live product & colourway directly from Shopify inventory sync."""
    items = []
    if not INV_JSON.exists():
        return items
    try:
        data = json.loads(INV_JSON.read_text(encoding="utf-8"))
    except Exception:
        return items

    for bucket in ("ready_rows", "preorder_rows"):
        for r in data.get(bucket) or []:
            handle = (r.get("handle") or "").strip()
            title = (r.get("title") or r.get("base_title") or "").strip()
            if not handle or not title:
                continue
            price_val = int(round(float(r.get("avg_price") or 0)))
            is_pre = bool(r.get("is_preorder"))
            sizes_map = r.get("sizes") or {}
            in_stock_sizes = [sz for sz, qty in sizes_map.items() if int(qty or 0) > 0]
            all_sizes = list(sizes_map.keys())
            url = f"https://www.grphx.in/products/{handle}"

            if is_pre:
                status = "DROPS 01.01.2027 (Early Access Waitlist)"
                price_str = f"₹{price_val:,} · Drop 01 Limited First Batch" if price_val else "Drop 01 · Limited First Batch"
            else:
                if in_stock_sizes:
                    status = f"IN STOCK — Dispatches in 48 Hours (Available: {', '.join(in_stock_sizes)})"
                else:
                    status = "CURRENTLY SOLD OUT (Final Batch)"
                perk = " · Free India Shipping · COD Available (10% advance >₹1,599)" if price_val > 1599 else " · Free India Shipping · Full COD Available"
                price_str = (f"₹{price_val:,}" if price_val else "See PDP") + perk

            items.append({
                "key": handle,
                "title": title,
                "base_title": (r.get("base_title") or title).strip(),
                "color": (r.get("color") or "").strip(),
                "handle": handle,
                "is_preorder": is_pre,
                "sizes_map": sizes_map,
                "in_stock_sizes": in_stock_sizes,
                "all_sizes": all_sizes,
                "price_val": price_val,
                "status": status,
                "price": price_str,
                "url": url,
                "fit_note": "Architectural GRPHX fit — drop your height & weight to lock your exact size.",
            })
    return items


def _find_catalog_item_by_handle(handle: str, dyn: list[dict], preferred_color: str = "") -> dict | None:
    """Resolve a Shopify handle to its enriched catalog entry (grouping multi-colorway info cleanly)."""
    matches = [d for d in dyn if d.get("handle") == handle]
    if matches:
        if preferred_color:
            pc = preferred_color.lower().replace("-", " ")
            for m in matches:
                if pc in (m.get("color") or "").lower().replace("-", " "):
                    return m
        # Prefer first in-stock colorway if multiple exist, else first entry with base_title + all colors
        base = dict(matches[0])
        colors = [m.get("color") for m in matches if m.get("color") and m.get("color") != "Default"]
        if len(colors) > 1 and not preferred_color:
            base["title"] = f"{base['base_title']} ({' & '.join(colors)})"
        # Merge curated fit note if available
        for r in CATALOG_ROUTES:
            if r.get("handle") == handle and r.get("fit_note"):
                base["fit_note"] = r["fit_note"]
                break
        return base
    for r in CATALOG_ROUTES:
        if r.get("handle") == handle or r.get("key") == handle:
            return dict(r)
    return None


def sync_ad_creative_index(force: bool = False) -> list[dict]:
    """Fetch and cache active/recent Meta Ads so Click-to-DM Ads & shared ad cards map to exact products."""
    conn = init_db()
    conn.row_factory = sqlite3.Row
    now = time.time()
    cached = [dict(r) for r in conn.execute("SELECT * FROM ig_ad_cache").fetchall()]
    if not force and cached and all(now - float(r.get("fetched_at") or 0) < 900 for r in cached):
        conn.close()
        return cached

    env = load_env()
    meta_tok = env.get("META_ACCESS_TOKEN", "").strip()
    ad_acc = env.get("META_AD_ACCOUNT_ID", "").strip()
    if not meta_tok or not ad_acc:
        conn.close()
        return cached

    acc = ad_acc if ad_acc.startswith("act_") else f"act_{ad_acc}"
    fields = "id,name,effective_status,creative{id,name,title,body,effective_object_story_id,effective_instagram_media_id,image_url}"
    url = f"{GRAPH}/{acc}/ads?fields={urllib.parse.quote(fields)}&limit=30&access_token={urllib.parse.quote(meta_tok)}"
    resp = _graph_get(url, timeout=12)
    rows = resp.get("data") or []
    if rows:
        for a in rows:
            cr = a.get("creative") or {}
            conn.execute(
                """
                INSERT INTO ig_ad_cache
                (ad_id, ad_name, title, body, effective_media_id, effective_story_id, image_url, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ad_id) DO UPDATE SET
                    ad_name=excluded.ad_name,
                    title=excluded.title,
                    body=excluded.body,
                    effective_media_id=excluded.effective_media_id,
                    effective_story_id=excluded.effective_story_id,
                    image_url=excluded.image_url,
                    fetched_at=excluded.fetched_at
                """,
                (
                    str(a.get("id") or ""),
                    (a.get("name") or "").strip(),
                    (cr.get("title") or "").strip(),
                    (cr.get("body") or "").strip(),
                    str(cr.get("effective_instagram_media_id") or ""),
                    str(cr.get("effective_object_story_id") or ""),
                    (cr.get("image_url") or "").strip(),
                    now,
                ),
            )
        conn.commit()
    refreshed = [dict(r) for r in conn.execute("SELECT * FROM ig_ad_cache").fetchall()]
    conn.close()
    return refreshed


def lookup_ad_metadata(ad_id: str = "", media_id: str = "", story_id: str = "", title_hint: str = "") -> dict | None:
    """Resolve an ad creative by ad_id, effective_instagram_media_id, effective_object_story_id, or body/title snippet."""
    ads = sync_ad_creative_index(force=False)
    ad_id = str(ad_id or "").strip()
    media_id = str(media_id or "").strip()
    story_id = str(story_id or "").strip()
    hint = re.sub(r"\s+", " ", (title_hint or "").strip()).lower()

    # 1. Exact ID match from cache
    for a in ads:
        if ad_id and a.get("ad_id") == ad_id:
            return a
        if media_id and a.get("effective_media_id") == media_id:
            return a
        if story_id and a.get("effective_story_id") == story_id:
            return a

    # 2. If unknown ad_id, fetch directly from Meta Graph API and cache it
    if ad_id:
        env = load_env()
        meta_tok = env.get("META_ACCESS_TOKEN", "").strip()
        if meta_tok:
            fields = "id,name,creative{id,name,title,body,effective_object_story_id,effective_instagram_media_id,image_url}"
            res = _graph_get(f"{GRAPH}/{ad_id}?fields={urllib.parse.quote(fields)}&access_token={urllib.parse.quote(meta_tok)}", timeout=10)
            if res.get("id"):
                cr = res.get("creative") or {}
                item = {
                    "ad_id": str(res.get("id")),
                    "ad_name": (res.get("name") or "").strip(),
                    "title": (cr.get("title") or "").strip(),
                    "body": (cr.get("body") or "").strip(),
                    "effective_media_id": str(cr.get("effective_instagram_media_id") or ""),
                    "effective_story_id": str(cr.get("effective_object_story_id") or ""),
                    "image_url": (cr.get("image_url") or "").strip(),
                    "fetched_at": time.time(),
                }
                conn = init_db()
                conn.execute(
                    """
                    INSERT OR REPLACE INTO ig_ad_cache
                    (ad_id, ad_name, title, body, effective_media_id, effective_story_id, image_url, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["ad_id"], item["ad_name"], item["title"], item["body"],
                        item["effective_media_id"], item["effective_story_id"], item["image_url"], item["fetched_at"],
                    ),
                )
                conn.commit()
                conn.close()
                return item

    # 3. Match by attachment title / caption snippet (e.g. "THE RESET — CHAPTER 001 DROPS 01.01.20...")
    if len(hint) >= 14:
        clean_hint = re.sub(r"\.\.\.$", "", hint).strip()
        for a in ads:
            body_norm = re.sub(r"\s+", " ", (a.get("body") or "").strip()).lower()
            title_norm = re.sub(r"\s+", " ", (a.get("title") or "").strip()).lower()
            if clean_hint and (clean_hint in body_norm or (len(body_norm) >= 18 and body_norm[:30] in clean_hint)):
                return a
            if title_norm and len(title_norm) >= 12 and title_norm == clean_hint:
                return a
    return None


def fetch_media_caption(media_id: str) -> str:
    """Read caption for an Instagram post or Reel by media_id."""
    if not media_id:
        return ""
    env = load_env()
    for tok, base in ((env.get("META_ACCESS_TOKEN", "").strip(), GRAPH), (env.get("IG_ACCESS_TOKEN", "").strip(), "https://graph.instagram.com/v21.0")):
        if not tok:
            continue
        res = _graph_get(f"{base}/{media_id}?fields=caption&access_token={urllib.parse.quote(tok)}", timeout=8)
        cap = (res.get("caption") or "").strip()
        if cap:
            return cap
    return ""


def match_look_bundle(text: str = "", ad_id: str = "", media_id: str = "", story_id: str = "") -> dict | None:
    """Detect whether an ad/post/message maps to a curated multi-piece Look or specific Click-to-DM Ad."""
    ad_id = str(ad_id or "").strip()
    media_id = str(media_id or "").strip()
    story_id = str(story_id or "").strip()
    low = (text or "").lower()

    for bundle in LOOK_BUNDLES:
        if ad_id and ad_id in bundle.get("ad_ids", set()):
            return bundle
        if media_id and media_id in bundle.get("media_ids", set()):
            return bundle
        if story_id and story_id in bundle.get("story_ids", set()):
            return bundle
        for pat in bundle.get("text_patterns", []):
            if re.search(pat, low):
                return bundle
    return None


def _preferred_color_from_text(text: str) -> str:
    low = (text or "").lower()
    if re.search(r"off[\s-]*white", low):
        return "off-white"
    for c in ("charcoal", "beige", "grey", "gray", "white", "black"):
        if re.search(rf"\b{c}\b", low):
            return "grey" if c == "gray" else c
    return ""


def match_catalog_skus(text: str, media_caption: str = "", allow_broad: bool = True) -> list[dict]:
    """
    Precision multi-SKU matcher across ALL live Shopify products + curated patterns.
    - Uses whole-word matching (never matches 'brand' -> 'bra' or 'caption' -> 'cap').
    - Never matches on a color word alone (colors only select colorway of an already-matched SKU).
    - Never maps 'Architectural Utility' to '4-Pocket Utility Shirt'.
    - Returns a deduplicated list of matched SKUs (in specificity order).
    """
    dyn = load_dynamic_shopify_catalog()
    combined = f"{text or ''} {media_caption or ''}".strip()
    low = combined.lower()
    if not low:
        return []

    pref_color = _preferred_color_from_text(combined)
    matched_handles: list[str] = []

    def _add_handle(h: str) -> None:
        if h and h not in matched_handles:
            matched_handles.append(h)

    # 0. Check Architectural Utility look phrase first so "utility" doesn't misroute to 4-pocket utility shirt
    if re.search(r"architectural[\s-]*utility", low):
        for h in ("cropped-bomber-shrug-black", "front-zip-racerback-sports-bra", "balloon-cargo-trackpant"):
            _add_handle(h)

    # 1. Specific pattern pass (high-precision multi-word & unique garment patterns)
    for route in CATALOG_ROUTES:
        for pat in route.get("patterns") or []:
            if re.search(pat, low):
                _add_handle(route["handle"])
                break

    # 2. Whole-word dynamic Shopify token matcher (catches ANY future Shopify product automatically!)
    # Strip generic stopwords & colors so only real garment nouns/adjectives score
    query_words = {
        w for w in re.findall(r"[a-z0-9]+", low)
        if len(w) >= 3 and w not in GENERIC_STOPWORDS and w not in COLOR_TOKENS
    }
    if query_words:
        seen_dyn_handles = set()
        scored_dyn = []
        for item in dyn:
            h = item["handle"]
            if h in seen_dyn_handles:
                continue
            seen_dyn_handles.add(h)
            base_words = {
                w for w in re.findall(r"[a-z0-9]+", f"{item['base_title']} {h.replace('-', ' ')}".lower())
                if len(w) >= 3 and w not in GENERIC_STOPWORDS and w not in COLOR_TOKENS
            }
            overlap = query_words & base_words
            # Require at least 2 distinct product tokens, OR exact full base_title match
            exact_phrase = item["base_title"].lower() in low and len(item["base_title"]) >= 8
            if exact_phrase or len(overlap) >= 2:
                scored_dyn.append((len(overlap) + (5 if exact_phrase else 0), h))
        scored_dyn.sort(key=lambda x: x[0], reverse=True)
        for _, h in scored_dyn:
            _add_handle(h)

    # 3. Broad noun fallback (only if no specific sibling already matched!)
    if allow_broad:
        # Broad "denim" / "jeans" -> Double-Waist Stripe Denim ONLY if Barrel Jeans wasn't already matched
        if "sculptural-barrel-jeans-washed-black" not in matched_handles:
            if re.search(r"\b(denim|jeans)\b", low):
                _add_handle("double-waist-stripe-cutout-jeans-ice-blue")
        # Broad "trackpant" / "lower" / "330 gsm" -> Contrast Stitch Trackpant ONLY if no specific trackpant matched
        specific_tp = {"balloon-cargo-trackpant", "sculptural-trackpant-black", "minimal-black-relaxed-fit-track-pants"}
        if not (set(matched_handles) & specific_tp):
            if re.search(r"(?:track[\s-]*pants?|\blower\b|330\s*gsm)", low):
                _add_handle("black-oversized-cotton-lower-330-gsm-heavyweight-comfort-fit")
        # Broad "tee" / "t-shirt" -> Signature Tee ONLY if Artisan Tee wasn't already matched
        if "grphx-artisan-premium-heavyweight-oversized-tee-dual-tone-urban-essential-white" not in matched_handles:
            if re.search(r"\b(?:tee|tees|t[\s-]*shirt|t[\s-]*shirts)\b", low):
                _add_handle("the-signature-heavyweight-terry-tee-black")

    results = []
    for h in matched_handles:
        entry = _find_catalog_item_by_handle(h, dyn, preferred_color=pref_color)
        if entry:
            results.append(entry)
    return results


def match_catalog_sku(text: str, media_caption: str = "") -> dict | None:
    """Backward-compatible single-SKU matcher returning the top matched product."""
    skus = match_catalog_skus(text, media_caption=media_caption)
    return skus[0] if skus else None


def save_sender_context(
    sender_id: str,
    ig_handle: str = "",
    source_type: str = "",
    ad_id: str = "",
    media_id: str = "",
    story_id: str = "",
    context_title: str = "",
    context_text: str = "",
    look_key: str = "",
    matched_handles: list[str] | None = None,
    has_unresolved_attachment: bool = False,
    thread_mode: str = "",
) -> None:
    if not sender_id:
        return
    conn = init_db()
    conn.execute(
        """
        INSERT INTO ig_sender_context
        (sender_id, ig_handle, source_type, ad_id, media_id, story_id, context_title, context_text,
         look_key, matched_handles_json, has_unresolved_attachment, thread_mode, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sender_id) DO UPDATE SET
            ig_handle=CASE WHEN excluded.ig_handle != '' THEN excluded.ig_handle ELSE ig_sender_context.ig_handle END,
            source_type=CASE WHEN excluded.source_type != '' THEN excluded.source_type ELSE ig_sender_context.source_type END,
            ad_id=CASE WHEN excluded.ad_id != '' THEN excluded.ad_id ELSE ig_sender_context.ad_id END,
            media_id=CASE WHEN excluded.media_id != '' THEN excluded.media_id ELSE ig_sender_context.media_id END,
            story_id=CASE WHEN excluded.story_id != '' THEN excluded.story_id ELSE ig_sender_context.story_id END,
            context_title=CASE WHEN excluded.context_title != '' THEN excluded.context_title ELSE ig_sender_context.context_title END,
            context_text=CASE WHEN excluded.context_text != '' THEN excluded.context_text ELSE ig_sender_context.context_text END,
            look_key=CASE WHEN excluded.look_key != '' THEN excluded.look_key ELSE ig_sender_context.look_key END,
            matched_handles_json=CASE WHEN excluded.matched_handles_json != '[]' THEN excluded.matched_handles_json ELSE ig_sender_context.matched_handles_json END,
            has_unresolved_attachment=excluded.has_unresolved_attachment,
            thread_mode=CASE WHEN excluded.thread_mode != '' THEN excluded.thread_mode ELSE ig_sender_context.thread_mode END,
            updated_at=excluded.updated_at
        """,
        (
            str(sender_id),
            ig_handle,
            source_type,
            str(ad_id or ""),
            str(media_id or ""),
            str(story_id or ""),
            (context_title or "")[:300],
            (context_text or "")[:1200],
            look_key or "",
            json.dumps(matched_handles or []),
            1 if has_unresolved_attachment else 0,
            thread_mode or "",
            time.time(),
        ),
    )
    conn.commit()
    conn.close()


def load_recent_sender_history(sender_id: str, limit: int = 4) -> list[dict]:
    if not sender_id:
        return []
    conn = init_db()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT inbound_text, reply_text, detected_intent FROM ig_interactions WHERE ig_user_id=? ORDER BY id DESC LIMIT ?",
        (str(sender_id), int(limit)),
    ).fetchall()
    conn.close()
    hist = []
    for r in reversed(rows):
        if r["inbound_text"]:
            hist.append({"role": "user", "text": r["inbound_text"]})
        if r["reply_text"]:
            hist.append({"role": "assistant", "text": f"[{r['detected_intent']}] {r['reply_text']}"})
    return hist[-6:]


def load_sender_context(sender_id: str, max_age_seconds: int = 3600) -> dict | None:
    if not sender_id:
        return None
    conn = init_db()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM ig_sender_context WHERE sender_id=?", (str(sender_id),)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    raw_ts = d.get("updated_at")
    try:
        ts_val = float(raw_ts or 0)
    except (TypeError, ValueError):
        ts_val = time.time()
    if time.time() - ts_val > max_age_seconds:
        return None
    try:
        d["matched_handles"] = json.loads(d.get("matched_handles_json") or "[]")
    except Exception:
        d["matched_handles"] = []
    return d


def is_duplicate_mid(mid: str, sender_id: str = "") -> bool:
    """Return True if this Meta message ID was already processed; otherwise record it."""
    if not mid:
        return False
    conn = init_db()
    row = conn.execute("SELECT mid FROM ig_processed_mids WHERE mid=?", (mid,)).fetchone()
    if row:
        conn.close()
        return True
    conn.execute(
        "INSERT OR IGNORE INTO ig_processed_mids (mid, sender_id, created_at) VALUES (?, ?, ?)",
        (mid, str(sender_id or ""), time.time()),
    )
    # Prune entries older than 7 days
    conn.execute("DELETE FROM ig_processed_mids WHERE created_at < ?", (time.time() - 7 * 86400,))
    conn.commit()
    conn.close()
    return False


def is_recent_duplicate_text(sender_id: str, text: str, window_seconds: int = 90) -> bool:
    """Prevent rapid-burst double replies when a user taps a Click-to-DM Ad CTA twice within seconds."""
    if not sender_id or not text:
        return False
    norm = re.sub(r"\s+", " ", text.strip().lower())
    conn = init_db()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, timestamp, inbound_text FROM ig_interactions WHERE ig_user_id=? ORDER BY id DESC LIMIT 3",
        (str(sender_id),),
    ).fetchall()
    conn.close()
    now_dt = datetime.now(IST)
    for r in rows:
        prev_norm = re.sub(r"\s+", " ", (r["inbound_text"] or "").strip().lower())
        if prev_norm != norm:
            continue
        try:
            prev_dt = datetime.strptime(r["timestamp"].replace(" IST", ""), "%Y-%m-%d %H:%M").replace(tzinfo=IST)
            if abs((now_dt - prev_dt).total_seconds()) <= max(window_seconds, 120):
                return True
        except Exception:
            pass
    return False


def _format_single_sku_reply(
    name_prefix: str,
    sku: dict,
    rec_size: str = "",
    size_line: str = "",
    explicit_size: str = "",
    look_bundle: dict | None = None,
) -> dict:
    lines = [f"{name_prefix}{sku['title']}."]
    lines.append(f"• Status: {sku['status']}")
    lines.append(f"• Pricing: {sku['price']}")

    chosen_size = rec_size or explicit_size
    if chosen_size and sku.get("sizes_map") and not sku.get("is_preorder"):
        qty = int((sku.get("sizes_map") or {}).get(chosen_size, -1))
        fit_prefix = size_line if size_line else f"Size {chosen_size}"
        if qty > 0:
            lines.append(f"• Your Fit: {fit_prefix} (Size {chosen_size} is IN STOCK — {qty} left, dispatches in 48h!)")
        elif qty == 0:
            avail = ", ".join(sku.get("in_stock_sizes") or [])
            lines.append(
                f"• Your Fit: {fit_prefix} — Note: Size {chosen_size} is sold out right now"
                + (f" (Available: {avail})." if avail else ".")
            )
        else:
            lines.append(f"• Your Fit: {fit_prefix}")
    elif size_line:
        lines.append(f"• Your Fit: {size_line}")
    elif explicit_size:
        lines.append(f"• Size Noted: {explicit_size} ({sku.get('fit_note', '')})")
    else:
        lines.append(f"• Fit: {sku.get('fit_note', 'Architectural GRPHX fit — share your height & weight to lock your exact size.')}")

    if sku.get("is_preorder"):
        launch_note = (look_bundle or {}).get(
            "launch_note",
            "Waitlist members get the private link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan (before the 8pm public drop). THE RESET dispatch starts from 3rd January 2027.",
        )
        lines.append(f"• Early Access: {launch_note}")
        lines.append("Want to enroll for the 01.01.2027 pre-launch (7pm IST private link + 5% OFF on WhatsApp)? Reply with your phone/WhatsApp number & usual size.")
    else:
        lines.append("Want to enroll for our 01.01.2027 THE RESET pre-launch (7pm IST link + 5% OFF on WhatsApp)? Drop your phone/WhatsApp number too.")
    lines.append(f"Direct link: {sku['url']}")

    return {
        "intent": f"SKU_CLOSER ({sku['key'].upper()[:24]})",
        "matched_sku": sku["title"],
        "recommended_size": chosen_size,
        "checkout_link": sku["url"],
        "reply": "\n".join(lines),
        "engine": "SHOPIFY_LIVE_CLOSER",
        "skip_reply": False,
    }


def _format_multi_sku_look_reply(
    name_prefix: str,
    skus: list[dict],
    look_bundle: dict | None = None,
    rec_size: str = "",
    size_line: str = "",
    explicit_size: str = "",
) -> dict:
    dyn = load_dynamic_shopify_catalog()
    if look_bundle:
        resolved_skus = []
        for h in look_bundle.get("handles") or []:
            item = _find_catalog_item_by_handle(h, dyn)
            if item:
                resolved_skus.append(item)
        if resolved_skus:
            skus = resolved_skus

    look_name = (look_bundle or {}).get("look_name") or "this GRPHX look"
    all_preorder = all(bool(s.get("is_preorder")) for s in skus)
    header_suffix = " (THE RESET · Launches 01.01.2027)" if all_preorder else ""
    lines = [f"{name_prefix}here are the pieces in {look_name}{header_suffix}:"]

    for s in skus[:4]:
        p_val = s.get("price_val")
        p_str = f"₹{int(p_val):,}" if p_val else s.get("price", "")
        tag = "Pre-Order 01.01" if s.get("is_preorder") else "In Stock · 48h"
        lines.append(f"• {s['title']} — {p_str} ({tag}): {s['url']}")

    if size_line:
        lines.append(f"• Your Fit: {size_line}")
    elif explicit_size:
        lines.append(f"• Size Noted: {explicit_size}")

    if all_preorder:
        lines.append(
            (look_bundle or {}).get(
                "launch_note",
                "It launches on 01.01.2027 (THE RESET dispatch starts from 3rd January 2027). Waitlist members get the private link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan (before the 8pm public drop).",
            )
        )
        lines.append(
            "Want to enroll for the 01.01.2027 pre-launch (7pm IST private link + 5% OFF on WhatsApp)? Reply with your phone/WhatsApp number & usual size."
        )
    else:
        lines.append("Reply with which piece + your height & weight to lock your size — or drop your phone/WhatsApp number if you'd like to enroll for the 01.01.2027 pre-launch (7pm IST link + 5% OFF).")

    primary_url = skus[0]["url"] if skus else "https://www.grphx.in/collections/the-reset"
    return {
        "intent": f"LOOK_CLOSER ({(look_bundle or {}).get('look_key', 'MULTI_SKU').upper()[:24]})",
        "matched_sku": " + ".join(s["title"] for s in skus[:3]),
        "recommended_size": rec_size or explicit_size,
        "checkout_link": primary_url,
        "reply": "\n".join(lines),
        "engine": "LOOK_AD_CLOSER",
        "skip_reply": False,
    }


def generate_ig_closer_reply(
    handle: str,
    text: str,
    channel: str = "DM",
    media_caption: str = "",
    context: dict | None = None,
    recent_history: list[dict] | None = None,
) -> dict:
    """
    Semantic + Thread-Aware IG DM & Comment Closer:
    - Classifies intent FIRST via shared GRPHX DM Brain (with thread_mode & recent conversation history).
    - Strictly isolates Collab/Influencer, B2B/Agency/Vendor, Exchange/Return, Order Tracking, Policy, Greeting & Noise
      so ZERO product links, ZERO sizing asks, and ZERO waitlist pitches ever leak into non-shopping threads!
    """
    clean = (text or "").strip()
    low = clean.lower()
    ctx = context or {}
    thread_mode = (ctx.get("thread_mode") or "").strip()
    sender_label = f"@{handle.lstrip('@')}" if handle and handle != "unknown" else ""
    name_prefix = f"Hey {sender_label} — " if sender_label else "Hey — "
    dyn = load_dynamic_shopify_catalog()

    # Extract signals needed for accurate intent classification
    phone = extract_phone_number(clean)
    text_look = match_look_bundle(text=clean)
    text_skus = match_catalog_skus(clean, media_caption="")
    has_product_mention = bool(text_look or text_skus)
    has_ad_or_post_ctx = bool(
        ctx.get("source_type") in ("AD_REFERRAL", "POST_SHARE", "STORY_REPLY")
        or ctx.get("ad_id")
        or ctx.get("media_id")
        or ctx.get("look_key")
        or ctx.get("matched_handles")
        or ctx.get("has_unresolved_attachment")
    )

    # 0. HUMAN-INTELLIGENCE FIRST: Read the ENTIRE actual message & compose reply directly to their actual question!
    # Zero keyword-triggered templates — gathers live Shopify/Sizing facts silently as reference only.
    if channel == "DM" and dm_brain and hasattr(dm_brain, "compose_intelligent_dm_reply"):
        # Gather live reference facts silently (ONLY used if the actual question is about garments/sizing!)
        ctx_look = match_look_bundle(
            text=f"{ctx.get('context_title', '')} {ctx.get('context_text', '')}".strip(),
            ad_id=ctx.get("ad_id", ""),
            media_id=ctx.get("media_id", ""),
            story_id=ctx.get("story_id", ""),
        ) if not text_look else None
        active_look = text_look or ctx_look
        dyn_map = {p.get("handle"): p for p in (dyn or []) if isinstance(p, dict)}
        fact_skus = []
        if active_look:
            for h_key in (active_look.get("handles") or []):
                sku_obj = dyn_map.get(h_key) or next((s for s in CATALOG_SKUS if s["handle"] == h_key), None)
                if sku_obj:
                    fact_skus.append(sku_obj)
        elif text_skus:
            fact_skus = text_skus[:3]
        elif ctx.get("matched_handles"):
            for h_key in (ctx.get("matched_handles") or [])[:3]:
                sku_obj = dyn_map.get(h_key) or next((s for s in CATALOG_SKUS if s["handle"] == h_key), None)
                if sku_obj:
                    fact_skus.append(sku_obj)

        catalog_facts = [
            {
                "title": s.get("title") or s.get("handle"),
                "handle": s.get("handle"),
                "price_inr": s.get("price") or s.get("mrp") or 0,
                "is_preorder": bool(s.get("preorder") or s.get("is_preorder")),
                "url": s.get("url") or f"https://www.grphx.in/products/{s.get('handle')}",
            }
            for s in fact_skus
        ]
        rec_sz_live, size_line_live = recommend_size_from_text(clean)
        sizing_fact = f"Recommended Size {rec_sz_live} ({size_line_live})" if rec_sz_live else ""

        composed = dm_brain.compose_intelligent_dm_reply(
            text=clean,
            sender_label=sender_label,
            channel="IG_DM",
            thread_mode=thread_mode,
            recent_history=recent_history,
            catalog_facts=catalog_facts,
            look_bundle_name=(active_look or {}).get("title") or (active_look or {}).get("key") or "",
            sizing_fact=sizing_fact,
            phone_captured=phone or "",
            has_ad_or_post_context=has_ad_or_post_ctx,
        )
        if composed:
            c_int = composed.get("intent", "")
            c_mode = composed.get("thread_mode") or thread_mode
            is_shopping_intent = c_int in ("GARMENT_SHOPPING", "SIZING_FIT", "WAITLIST_ENROLLMENT")
            primary_sku_name = (catalog_facts[0]["title"] if (is_shopping_intent and catalog_facts) else c_int)
            primary_url = (catalog_facts[0]["url"] if (is_shopping_intent and catalog_facts) else "")
            if phone and is_shopping_intent:
                exp_sz_live = extract_explicit_size(clean) or rec_sz_live or ""
                try:
                    record_ig_waitlist_lead(
                        handle=handle,
                        sender_id=str(ctx.get("sender_id") or ""),
                        phone=phone,
                        size=exp_sz_live,
                        interest=primary_sku_name or "THE RESET 01.01.2027",
                        source_note=clean[:180],
                    )
                except Exception:
                    pass
            return {
                "intent": "WAITLIST_CAPTURED" if (phone and is_shopping_intent) else c_int,
                "matched_sku": primary_sku_name,
                "recommended_size": rec_sz_live if is_shopping_intent else "",
                "checkout_link": primary_url,
                "reply": composed.get("reply", ""),
                "engine": composed.get("engine", "HUMAN_CONCIERGE"),
                "thread_mode": c_mode,
                "skip_reply": bool(composed.get("skip_reply")),
            }

    # 0B. Offline/Quota Fallback if Cloud LLM unreachable — deterministic topic isolation
    if channel == "DM" and dm_brain:
        cls = dm_brain.classify_message_intent(
            clean,
            channel="IG_DM",
            thread_mode=thread_mode,
            recent_history=recent_history,
            has_product_mention=has_product_mention,
            has_ad_or_post_context=has_ad_or_post_ctx,
            has_phone=bool(phone),
            use_llm=False,
        )
        c_intent = cls.get("intent", "")
        if c_intent in (
            "ACK_OR_CASUAL",
            "COLLAB_INFLUENCER",
            "B2B_VENDOR_PITCH",
            "EXCHANGE_RETURN",
            "ORDER_TRACKING",
            "PAYMENT_SHIPPING_POLICY",
            "GENERAL_GREETING",
        ):
            ns = dm_brain.build_non_shopping_reply(
                c_intent,
                sender_label=sender_label,
                is_followup=bool(cls.get("is_followup")),
                channel="IG_DM",
            )
            return {
                "intent": ns["intent"],
                "matched_sku": cls.get("topic_summary") or ns["intent"],
                "recommended_size": "",
                "checkout_link": "",
                "reply": ns["reply"],
                "engine": f"DM_BRAIN ({cls.get('source', 'RULE')})",
                "thread_mode": ns.get("thread_mode") or thread_mode,
                "skip_reply": bool(ns.get("skip_reply")),
            }
    else:
        # Fallback if dm_brain failed to import
        if channel == "DM" and (not clean or ACK_ONLY_RE.match(clean)):
            return {
                "intent": "ACK_NO_REPLY",
                "matched_sku": "",
                "recommended_size": "",
                "checkout_link": "",
                "reply": "",
                "engine": "NOISE_GUARD",
                "skip_reply": True,
            }
        if channel == "DM" and COLLAB_RE.search(clean):
            return {
                "intent": "COLLAB_HANDOFF",
                "matched_sku": "Studio Partnerships",
                "recommended_size": "",
                "checkout_link": "",
                "reply": (
                    f"{name_prefix}thanks for reaching out to GRPHX. We've flagged your message for our studio partnerships team — "
                    f"feel free to email your portfolio/deck to grphx.shop@gmail.com and the team will connect if it aligns with upcoming shoots."
                ),
                "engine": "COLLAB_GUARD",
                "thread_mode": "COLLAB_PARTNERSHIP",
                "skip_reply": False,
            }

    # Sizing signals (only evaluated for genuine shopping threads!)
    rec_size, size_line = recommend_size_from_text(clean)
    explicit_size = extract_explicit_size(clean)
    chosen_size = rec_size or explicit_size

    # Resolve context (from attached Ad, shared Post/Reel, Comment media caption, or recent sender context)
    ctx_look = None
    ctx_skus: list[dict] = []
    if not text_skus and not text_look:
        # Check explicit look_key or ad/media IDs from context
        if ctx.get("look_key"):
            for b in LOOK_BUNDLES:
                if b["look_key"] == ctx["look_key"]:
                    ctx_look = b
                    break
        if not ctx_look:
            ctx_look = match_look_bundle(
                text=f"{ctx.get('context_title', '')} {ctx.get('context_text', '')} {media_caption}",
                ad_id=ctx.get("ad_id", ""),
                media_id=ctx.get("media_id", ""),
                story_id=ctx.get("story_id", ""),
            )
        if ctx.get("matched_handles"):
            for h in ctx["matched_handles"]:
                item = _find_catalog_item_by_handle(h, dyn)
                if item:
                    ctx_skus.append(item)
        if not ctx_skus and (media_caption or ctx.get("context_text") or ctx.get("context_title")):
            ctx_blob = f"{ctx.get('context_title', '')} {ctx.get('context_text', '')} {media_caption}".strip()
            ctx_skus = match_catalog_skus(ctx_blob, media_caption="")

    active_look = text_look or ctx_look
    active_skus = text_skus if text_skus else ctx_skus
    if active_look and not active_skus:
        for h in active_look.get("handles") or []:
            item = _find_catalog_item_by_handle(h, dyn)
            if item:
                active_skus.append(item)

    # 2. Waitlist capture (customer shared their WhatsApp/mobile number!)
    if phone and channel == "DM":
        combo_handles = set((active_look or {}).get("handles") or [])
        text_handles = {s["handle"] for s in text_skus}
        # On a 3-piece combo look (e.g. Architectural Utility), ALWAYS send all 3 links unless user switched to a totally different product
        if active_look and len(combo_handles) > 1 and (not text_handles or text_handles.issubset(combo_handles)):
            waitlist_skus = []
            for h in active_look.get("handles") or []:
                item = _find_catalog_item_by_handle(h, dyn)
                if item:
                    waitlist_skus.append(item)
        elif text_skus:
            waitlist_skus = text_skus
        else:
            waitlist_skus = active_skus

        sz_part = f" (Size {chosen_size})" if chosen_size else ""
        if len(waitlist_skus) > 1:
            look_label = (active_look or {}).get("look_name") or "Architectural Utility"
            interest_str = f"{look_label} (" + ", ".join(s["title"] for s in waitlist_skus[:3]) + ")"
            link_lines = "\n".join(f"• {s['title']}: {s['url']}" for s in waitlist_skus[:3])
            reply = (
                f"{name_prefix}you're locked on the GRPHX 01.01.2027 Early Access Waitlist for {look_label}{sz_part}.\n"
                f"• WhatsApp noted: +91 {phone}\n"
                f"• You'll receive the private access link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan (1 hour before the 8pm public drop). THE RESET dispatch starts from 3rd January 2027.\n"
                f"{link_lines}"
            )
            primary_link = "https://www.grphx.in/collections/the-reset?avail=preorder"
        else:
            interest_str = waitlist_skus[0]["title"] if waitlist_skus else ((active_look or {}).get("look_name") or "THE RESET 01.01.2027")
            primary_link = waitlist_skus[0]["url"] if waitlist_skus else "https://www.grphx.in/collections/the-reset?avail=preorder"
            reply = (
                f"{name_prefix}you're locked on the GRPHX 01.01.2027 Early Access Waitlist for {interest_str}{sz_part}.\n"
                f"• WhatsApp noted: +91 {phone}\n"
                f"• You'll receive the private access link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan (1 hour before the 8pm public drop). THE RESET dispatch starts from 3rd January 2027.\n"
                f"Preview here: {primary_link}"
            )
        return {
            "intent": "WAITLIST_CAPTURED",
            "matched_sku": interest_str,
            "recommended_size": chosen_size,
            "checkout_link": primary_link,
            "reply": reply,
            "engine": "WAITLIST_CLOSER",
            "captured_phone": phone,
            "skip_reply": False,
        }

    # 3. Multi-SKU Look Bundle (e.g. Architectural Utility from DM02 Ad or shared multi-piece post)
    if (active_look and len(active_look.get("handles") or []) > 1) or len(active_skus) > 1:
        # If user explicitly named ONE single piece inside the look (e.g. "cropped bomber shrug"), answer for THAT piece!
        if len(text_skus) == 1:
            return _format_single_sku_reply(
                name_prefix, text_skus[0], rec_size=rec_size, size_line=size_line, explicit_size=explicit_size, look_bundle=active_look
            )
        return _format_multi_sku_look_reply(
            name_prefix, active_skus, look_bundle=active_look, rec_size=rec_size, size_line=size_line, explicit_size=explicit_size
        )

    # 4. Single Matched Live Shopify SKU (from message OR attached Ad/Post context!)
    if len(active_skus) == 1:
        return _format_single_sku_reply(
            name_prefix, active_skus[0], rec_size=rec_size, size_line=size_line, explicit_size=explicit_size, look_bundle=active_look
        )

    # 5. Unresolved shared post / generic "Hello, can I get more info on this?" -> NEVER guess Trackpants!
    if ctx.get("has_unresolved_attachment") or DEICTIC_GENERIC_RE.match(clean):
        reply = (
            f"{name_prefix}thanks for reaching out to GRPHX. Which piece are you looking at?\n"
            f"• THE RESET (Drops 01.01.2027 · 7pm IST Early Access + 5% OFF): Architectural Utility (Cropped Bomber Shrug ₹2,499, Zip Sports Bra ₹1,499, Balloon Cargo ₹2,499), Double-Waist Stripe Denim (₹4,999), Barrel Jeans (₹4,799) & more.\n"
            f"• Ready-to-Ship (48h dispatch): 330 GSM Contrast Stitch & Zip-Hem Trackpants (₹1,799), Heavyweight Tees (₹1,099), Double-Strap Crop Top & Cap (₹1,699).\n"
            f"Reply with the piece name + your size (or height & weight) and I'll send exact pricing & the direct link. Want to enroll for the 01.01.2027 pre-launch (7pm IST WhatsApp link + 5% OFF)? Drop your phone/WhatsApp number too: https://www.grphx.in"
        )
        return {
            "intent": "CLARIFY_PRODUCT_CONTEXT",
            "matched_sku": "Awaiting Product Name",
            "recommended_size": chosen_size,
            "checkout_link": "https://www.grphx.in/collections/the-reset",
            "reply": reply,
            "engine": "SAFE_DISAMBIGUATOR",
            "skip_reply": False,
        }

    # 6. RESET / 01.01 / DROP keyword trigger
    if re.search(r"\b(reset|01\.01|0101|drop|waitlist|early|coming|launch|404)\b", low):
        lines = [f"{name_prefix}01.01.2027 — THE RESET unlocks 16 architectural silhouettes."]
        if size_line:
            lines.append(f"• Your Fit: {size_line}")
        lines.append("• Waitlist members get the private link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan (before the 8pm public drop).")
        lines.append("• Want to enroll for the 01.01.2027 pre-launch? Reply with your phone/WhatsApp number & usual size (plus any piece you're eyeing).")
        lines.append("Preview Drop 01: https://www.grphx.in/collections/the-reset?avail=preorder")
        return {
            "intent": "RESET_WAITLIST_TRIGGER",
            "matched_sku": "THE RESET 01.01.2027",
            "recommended_size": chosen_size,
            "checkout_link": "https://www.grphx.in/collections/the-reset?avail=preorder",
            "reply": "\n".join(lines),
            "engine": "RULE_CLOSER",
            "skip_reply": False,
        }

    # 7. Direct Sizing / Height-Weight DM (strict garment-sizing check — NEVER matches "small brands"!)
    strict_sizing_hit = bool(dm_brain.STRICT_SIZING_RE.search(clean)) if dm_brain else bool(re.search(r"\b(sizing|size\s*guide|height|weight|waist|oversized\s*fit|330\s*gsm)\b", low))
    if chosen_size or strict_sizing_hit:
        fit_msg = size_line or (
            f"Size {explicit_size} noted." if explicit_size else "Drop your height & weight (e.g., 5'10 / 72kg) and I'll lock your exact S / M / L / XL size."
        )
        reply = (
            f"{name_prefix}GRPHX Fit Concierge here.\n"
            f"• {fit_msg}\n"
            f"Which piece are you sizing for — from THE RESET 01.01.2027 drop or our Ready-to-Ship 48h collection? "
            f"Reply with the piece name (and drop your phone/WhatsApp number if you want to enroll for the 01.01.2027 7pm IST pre-launch + 5% OFF): https://www.grphx.in/collections/the-reset"
        )
        return {
            "intent": "SIZING_CLOSER",
            "matched_sku": "Fit Concierge",
            "recommended_size": chosen_size,
            "checkout_link": "https://www.grphx.in/collections/the-reset",
            "reply": reply,
            "engine": "RULE_CLOSER",
            "skip_reply": False,
        }

    # 8. Price / Link / Buy / COD inquiry (without specific product -> neutral overview of BOTH collections)
    if re.search(r"\b(price|pp|cost|how much|link|buy|order|cod|cash|delivery|shipping|available|stock)\b", low):
        reply = (
            f"{name_prefix}here's what's live on GRPHX:\n"
            f"• Launching 01.01.2027 (THE RESET · Waitlist gets 7pm IST link + 5% OFF on WhatsApp): Cropped Bomber Shrug (₹2,499), Zip Sports Bra (₹1,499), Balloon Cargo (₹2,499), Double-Waist Stripe Denim (₹4,999), Barrel Jeans (₹4,799) & more.\n"
            f"• Ready-to-Ship (48h dispatch · Free India shipping · 3–7 business days delivery · Full COD up to ₹1,599; 10% advance above ₹1,599): 330 GSM Trackpants (₹1,799), Heavyweight Tees (₹1,099), Crop Top & Cap (₹1,699).\n"
            f"• From 01.01.2027 8pm IST: prepaid orders get 3% OFF + priority dispatch.\n"
            f"Reply with the piece you want + your size (and your phone/WhatsApp number if you'd like to enroll for the 01.01.2027 7pm IST pre-launch + 5% OFF): https://www.grphx.in/collections/the-reset"
        )
        return {
            "intent": "PRICE_LINK_CLOSER",
            "matched_sku": "THE RESET Catalog",
            "recommended_size": chosen_size,
            "checkout_link": "https://www.grphx.in/collections/the-reset",
            "reply": reply,
            "engine": "RULE_CLOSER",
            "skip_reply": False,
        }

    # 9. Cloud AI Concierge (Zero-Load Cloud LLM) with STRICT topic-isolation & anti-hallucination guardrails
    if resolve_cloud_llm() and chat_completion:
        sys_prompt = (
            "You are GRPHX Studio Concierge (@grphx.in · www.grphx.in), an architectural monochrome luxury streetwear house in India. "
            "Reply in 2-3 sharp, restrained, helpful sentences (no emoji spam, no hype).\n"
            "STRICT RULES:\n"
            "1. ANSWER ONLY WHAT THE SENDER ACTUALLY ASKED. If it's a collaboration, agency/website/vendor pitch, support, or general note — DO NOT send product links, DO NOT ask for height/weight/size, and DO NOT pitch the 01.01.2027 pre-launch waitlist!\n"
            "2. NEVER guess, assume, or pitch a specific product (especially NEVER pitch Trackpants) if the customer did not name that product!\n"
            "3. ONLY when a genuine clothing buyer asks about GRPHX garments, use verified facts (never invent prices/discounts):\n"
            "   - THE RESET (16 silhouettes, launches 01.01.2027; Waitlist members get private link + 5% OFF code on WhatsApp at 7pm IST on 1 Jan; public drop at 8pm IST; dispatch starts from 3rd January 2027): "
            "Cropped Bomber Shrug ₹2,499, Front-Zip Sports Bra ₹1,499, Balloon Cargo ₹2,499, Double-Waist Stripe Denim ₹4,999, Sculptural Barrel Jeans ₹4,799, 4-Pocket Utility Shirt ₹2,499.\n"
            "   - Ready-to-Ship (In-stock orders dispatch within 48 hours; Free shipping across India; 3–7 business days delivery; Full COD up to ₹1,599; COD above ₹1,599 = 10% advance UPI/Card + balance on delivery; Prepaid 3% OFF starts 01.01.2027 8pm IST; 7-day size exchange with ₹100 pickup/restocking fee except defects within 3 days; prepaid refunds 5–7 business days; COD store credit only): "
            "330 GSM Contrast Stitch & Zip-Hem Trackpants ₹1,799, Artisan/Signature Tees ₹1,099, Double-Strap Crop Top ₹1,699, Distressed Cotton Cap ₹1,699.\n"
            "4. ONLY for genuine shoppers asking about buying/THE RESET, add one brief line asking for their phone/WhatsApp number if they want to enroll for the 01.01.2027 pre-launch (7pm IST link + 5% OFF on WhatsApp)."
        )
        user_msg = f"Instagram {channel} from @{handle}: {clean}"
        if ctx.get("context_text"):
            user_msg += f"\n(Recent post/ad context: {ctx['context_text'][:280]})"
        res, _ = chat_completion(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
            max_tokens=160,
            temperature=0.2,
            timeout=15,
        )
        if res and res.get("content"):
            clean_reply = re.sub(r"<think>.*?</think>", "", res["content"], flags=re.S | re.I).strip()
            return {
                "intent": "CLOUD_AI_CLOSER",
                "matched_sku": "GRPHX Studio",
                "recommended_size": chosen_size,
                "checkout_link": "",
                "reply": clean_reply,
                "engine": f"CLOUD_AI ({res['provider']}/{res['model']})",
                "skip_reply": False,
            }

    return {
        "intent": "STUDIO_CONCIERGE",
        "matched_sku": "GRPHX Studio",
        "recommended_size": chosen_size,
        "checkout_link": "",
        "reply": (
            f"{name_prefix}thanks for reaching out to GRPHX! Let us know how we can help — "
            f"whether you're asking about a specific piece, sizing, an order, or anything else."
        ),
        "engine": "FALLBACK_CLOSER",
        "skip_reply": False,
    }


def get_page_token(env: dict) -> tuple[str, str]:
    user_tok = env.get("META_ACCESS_TOKEN", "").strip()
    page_id = env.get("FB_PAGE_ID", DEFAULT_FB_PAGE_ID).strip()
    if not user_tok:
        return "", page_id
    res = _graph_get(f"{GRAPH}/{page_id}?fields=id,name,access_token&access_token={urllib.parse.quote(user_tok)}")
    return res.get("access_token") or user_tok, page_id


def send_ig_dm_live(recipient_id: str, text: str, comment_id: str = "") -> dict:
    """Send live IG DM via Meta Graph API (supports both IG Login tokens on graph.instagram.com and Page tokens on graph.facebook.com)."""
    env = load_env()
    ig_tok = env.get("IG_ACCESS_TOKEN", "").strip()
    recipient = {"comment_id": comment_id} if comment_id else {"id": recipient_id}
    payload = {
        "recipient": recipient,
        "message": {"text": text[:980]},
    }

    if ig_tok:
        endpoint = "https://graph.instagram.com/v21.0/me/messages"
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {ig_tok}", "Content-Type": "application/json"},
            method="POST",
        )
    else:
        page_tok, page_id = get_page_token(env)
        ig_id = env.get("IG_USER_ID", DEFAULT_IG_ID).strip()
        if not page_tok:
            raise RuntimeError("Missing IG_ACCESS_TOKEN / META_ACCESS_TOKEN in .env.meta")
        endpoint = f"{GRAPH}/{ig_id}/messages" if comment_id else f"{GRAPH}/{page_id}/messages"
        req = urllib.request.Request(
            f"{endpoint}?access_token={urllib.parse.quote(page_tok)}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Meta IG API HTTP {e.code}: {detail}")


def log_interaction(
    handle: str,
    text: str,
    channel: str = "DM",
    ig_user_id: str = "",
    media_id: str = "",
    comment_id: str = "",
    live_reply: bool = False,
    context: dict | None = None,
) -> dict:
    media_cap = fetch_media_caption(media_id) if (media_id and not (context or {}).get("context_text")) else ""
    recent_hist = load_recent_sender_history(ig_user_id, limit=4) if ig_user_id else []
    plan = generate_ig_closer_reply(handle, text, channel=channel, media_caption=media_cap, context=context, recent_history=recent_hist)

    # Persist non-shopping thread_mode (e.g. COLLAB_PARTNERSHIP / B2B_VENDOR_PITCH) so follow-ups NEVER leak into shopping!
    if ig_user_id and channel == "DM" and plan.get("thread_mode"):
        save_sender_context(
            sender_id=ig_user_id,
            ig_handle=handle.lstrip("@"),
            source_type=plan["thread_mode"],
            thread_mode=plan["thread_mode"],
            has_unresolved_attachment=False,
        )

    # Persist waitlist lead if phone number captured (both IG ledger + instant VIP Drop Blast DB!)
    if plan.get("captured_phone"):
        clean_handle = handle.lstrip("@") or "ig_lead"
        try:
            wconn = init_db()
            wconn.execute(
                "INSERT INTO ig_waitlist_leads (timestamp, ig_handle, ig_user_id, phone, size, interest, raw_text) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now_ist(), clean_handle, ig_user_id, plan["captured_phone"], plan.get("recommended_size", ""), plan.get("matched_sku", ""), text),
            )
            wconn.commit()
            wconn.close()
        except Exception:
            pass
        try:
            sys.path.insert(0, str(WORKSPACE / ".agents" / "skills" / "grphx-vip-drop-blast-agent" / "scripts"))
            import vip_drop_blast_agent as vdb
            vconn = vdb.init_db()
            opted = vdb.get_opted_out_phones()
            nph = vdb.normalize_phone(plan["captured_phone"])
            if nph and not nph.startswith("9198000000"):
                sz = plan.get("recommended_size", "")
                note = f"IG @{clean_handle} · {plan.get('matched_sku', 'THE RESET')}" + (f" · Size {sz}" if sz else "")
                vdb.upsert_contact(vconn, f"@{clean_handle}", "", nph, "IG_WAITLIST", tags="ig-waitlist,launch-notify-jan1", note=note[:120], opted_out=(1 if nph in opted else 0))
                vconn.commit()
            vconn.close()
        except Exception:
            pass
        # Fire instant WhatsApp Waitlist Welcome Confirmation (auto-queues if template still pending approval)
        if live_reply:
            try:
                sys.path.insert(0, str(WORKSPACE / ".agents" / "skills" / "grphx-drop-launch-agent" / "scripts"))
                import drop_launch_agent as dla
                dla.send_instant_waitlist_welcome(
                    plan["captured_phone"],
                    ig_handle=clean_handle,
                    interest=plan.get("matched_sku", "THE RESET (01.01.2027)"),
                    size=plan.get("recommended_size", ""),
                )
            except Exception:
                pass

    # Save explicit product discussion into sender context for follow-up turns (e.g. next message is "5'9 68kg")
    if ig_user_id and channel == "DM":
        text_skus = match_catalog_skus(text, media_caption="")
        text_look = match_look_bundle(text=text)
        if text_skus or text_look:
            save_sender_context(
                sender_id=ig_user_id,
                ig_handle=handle.lstrip("@"),
                source_type="DM_TEXT",
                context_title=text_look["look_name"] if text_look else text_skus[0]["title"],
                context_text=text,
                look_key=text_look["look_key"] if text_look else "",
                matched_handles=[s["handle"] for s in text_skus],
                has_unresolved_attachment=False,
            )

    sent = 0
    if plan.get("skip_reply"):
        action_status = "SKIPPED_NOISE"
        stage = "NEW"
    else:
        action_status = "DRAFT_READY"
        stage = "WAITLIST" if plan["intent"] == "WAITLIST_CAPTURED" else ("SIZED" if plan["recommended_size"] else "LINK_SENT")
        if live_reply and (ig_user_id or comment_id) and plan.get("reply"):
            try:
                send_ig_dm_live(ig_user_id, plan["reply"], comment_id=comment_id)
                sent = 1
                action_status = "SENT_LIVE_IG_API"
            except Exception as exc:
                action_status = f"DRAFT_FALLBACK ({str(exc)[:110]})"

    conn = init_db()
    cur = conn.execute(
        """
        INSERT INTO ig_interactions
        (timestamp, channel, ig_handle, ig_user_id, media_id, comment_id, inbound_text,
         detected_intent, matched_sku, recommended_size, reply_text, checkout_link, sent_live, action_status, lead_stage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            now_ist(),
            channel,
            handle.lstrip("@") or "ig_lead",
            ig_user_id,
            media_id,
            comment_id,
            text,
            plan["intent"],
            plan["matched_sku"],
            plan["recommended_size"],
            plan["reply"],
            plan["checkout_link"],
            sent,
            action_status,
            stage,
        ),
    )
    row_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": row_id,
        "timestamp": now_ist(),
        "channel": channel,
        "ig_handle": handle.lstrip("@") or "ig_lead",
        "inbound_text": text,
        "sent_live": bool(sent),
        "action_status": action_status,
        "lead_stage": stage,
        **plan,
    }


def lookup_ig_username(sender_id: str) -> str:
    env = load_env()
    ig_tok = env.get("IG_ACCESS_TOKEN", "").strip()
    if not ig_tok or not sender_id:
        return f"ig_{sender_id[-6:]}"
    res = _graph_get(f"https://graph.instagram.com/v21.0/{sender_id}?fields=username,name&access_token={urllib.parse.quote(ig_tok)}", timeout=6)
    return (res.get("username") or res.get("name") or f"ig_{sender_id[-6:]}").strip()


def _extract_event_context(ev: dict) -> dict | None:
    """
    Extract Click-to-DM Ad referral, Shared IG Post/Reel attachment, or Story Reply context from a Meta messaging event.
    Resolves exact Ad metadata (via Meta Ads Creative Index) & IG Post captions into matched Look/SKUs.
    """
    msg = ev.get("message") or {}
    postback = ev.get("postback") or {}
    referral = ev.get("referral") or msg.get("referral") or postback.get("referral") or {}
    attachments = msg.get("attachments") or []
    reply_to = msg.get("reply_to") or {}

    if not referral and not attachments and not reply_to:
        return None

    ad_id = str(referral.get("ad_id") or "").strip()
    ads_ctx = referral.get("ads_context_data") or {}
    ad_title = (ads_ctx.get("ad_title") or "").strip()
    post_id = str(ads_ctx.get("post_id") or "").strip()
    ref_str = (referral.get("ref") or "").strip()

    media_id = ""
    story_id = post_id
    att_titles = []
    att_urls = []
    att_types = []

    for att in attachments:
        atype = str(att.get("type") or "").strip()
        att_types.append(atype)
        pl = att.get("payload") or {}
        if pl.get("ig_post_media_id"):
            media_id = str(pl["ig_post_media_id"])
        elif pl.get("reel_video_id"):
            media_id = str(pl["reel_video_id"])
        if pl.get("title"):
            att_titles.append(str(pl["title"]).strip())
        if pl.get("url"):
            att_urls.append(str(pl["url"]).strip())
        # Some IG shop/product share payloads include product title/id
        prod = pl.get("product") or {}
        if isinstance(prod, dict):
            for el in prod.get("elements") or []:
                if el.get("title"):
                    att_titles.append(str(el["title"]).strip())

    if reply_to.get("story"):
        st = reply_to["story"]
        if st.get("id") and not media_id:
            media_id = str(st["id"])
        if st.get("url"):
            att_urls.append(str(st["url"]))

    title_hint = " | ".join(t for t in ([ad_title] + att_titles) if t)
    ad_meta = lookup_ad_metadata(ad_id=ad_id, media_id=media_id, story_id=story_id, title_hint=title_hint)

    if ad_meta:
        ad_id = ad_id or ad_meta.get("ad_id", "")
        media_id = media_id or ad_meta.get("effective_media_id", "")
        story_id = story_id or ad_meta.get("effective_story_id", "")

    media_caption = ""
    if media_id and not (ad_meta and ad_meta.get("body")):
        media_caption = fetch_media_caption(media_id)

    combined_parts = [
        (ad_meta or {}).get("ad_name", ""),
        (ad_meta or {}).get("title", ""),
        (ad_meta or {}).get("body", ""),
        ad_title,
        ref_str,
        " ".join(att_titles),
        media_caption,
    ]
    context_text = "\n".join(p for p in combined_parts if p).strip()

    look = match_look_bundle(text=context_text, ad_id=ad_id, media_id=media_id, story_id=story_id)
    skus = match_catalog_skus(context_text, media_caption="") if context_text else []
    handles = list(look["handles"]) if look else [s["handle"] for s in skus]

    has_unresolved = bool((attachments or referral) and not look and not handles)
    source_type = "AD_REFERRAL" if (referral or ad_meta) else ("POST_SHARE" if attachments else "STORY_REPLY")
    return {
        "source_type": source_type,
        "ad_id": ad_id,
        "media_id": media_id,
        "story_id": story_id,
        "context_title": (ad_meta or {}).get("ad_name") or title_hint or source_type,
        "context_text": context_text,
        "look_key": look["look_key"] if look else "",
        "matched_handles": handles,
        "has_unresolved_attachment": has_unresolved,
        "attachment_types": att_types,
    }


def ingest_ig_webhook(body: dict, live_reply: bool = False) -> dict:
    """Process Meta Instagram real-time webhook events (DMs with Ads/Posts/Stories + Reel/Post Comments)."""
    log_raw_webhook(body)
    results = []
    env = load_env()
    own_ig_ids = {env.get("IG_USER_ID", DEFAULT_IG_ID).strip(), "17841472159385447", "29655491664106850"}

    for entry in body.get("entry") or []:
        messaging_events = entry.get("messaging") or []

        # PASS 1: Extract & persist Ad Referral / Shared Post / Attachment context FIRST
        # (Meta frequently delivers the attachment/ad card in event N and the text in event N+1!)
        for ev in messaging_events:
            msg = ev.get("message") or {}
            if msg.get("is_echo"):
                continue
            sender_id = str((ev.get("sender") or {}).get("id") or "")
            if not sender_id or sender_id in own_ig_ids:
                continue
            ctx = _extract_event_context(ev)
            if ctx:
                save_sender_context(
                    sender_id=sender_id,
                    source_type=ctx["source_type"],
                    ad_id=ctx["ad_id"],
                    media_id=ctx["media_id"],
                    story_id=ctx["story_id"],
                    context_title=ctx["context_title"],
                    context_text=ctx["context_text"],
                    look_key=ctx["look_key"],
                    matched_handles=ctx["matched_handles"],
                    has_unresolved_attachment=ctx["has_unresolved_attachment"],
                )

        # PASS 2: Process inbound DM text & Postback / Ice-Breaker messages using resolved sender context
        for ev in messaging_events:
            msg = ev.get("message") or {}
            postback = ev.get("postback") or {}
            if msg.get("is_echo"):
                continue
            sender_id = str((ev.get("sender") or {}).get("id") or "")
            if not sender_id or sender_id in own_ig_ids:
                continue

            mid = str(msg.get("mid") or postback.get("mid") or "")
            txt = (msg.get("text") or postback.get("title") or "").strip()
            if not txt:
                # Attachment-only or referral-only event: context already saved in Pass 1!
                # Wait for the follow-up text message (arrives ~1s later on Click-to-DM Ads).
                continue

            if mid and is_duplicate_mid(mid, sender_id=sender_id):
                continue
            if is_recent_duplicate_text(sender_id, txt, window_seconds=90):
                continue

            # Load saved context (from Pass 1 or from a separate webhook call seconds earlier)
            sender_ctx = load_sender_context(sender_id, max_age_seconds=3600)
            uname = lookup_ig_username(sender_id)
            results.append(
                log_interaction(
                    uname,
                    txt,
                    channel="DM",
                    ig_user_id=sender_id,
                    media_id=(sender_ctx or {}).get("media_id", ""),
                    live_reply=live_reply,
                    context=sender_ctx,
                )
            )

        # PASS 3: Reel / Post Comment trigger events
        for ch in entry.get("changes") or []:
            if ch.get("field") != "comments":
                continue
            val = ch.get("value") or {}
            txt = (val.get("text") or "").strip()
            cid = str(val.get("id") or "")
            frm = val.get("from") or {}
            frm_id = str(frm.get("id") or "")
            uname = frm.get("username") or f"ig_{frm_id[-6:]}"
            mid = str((val.get("media") or {}).get("id") or "")
            if not txt or frm_id in own_ig_ids:
                continue
            if cid and is_duplicate_mid(f"comment:{cid}", sender_id=frm_id):
                continue
            if re.search(r"\b(reset|link|price|pp|size|denim|bomber|shrug|bra|trackpant|cargo|order|buy|drop|01\.01|404|send|dm)\b", txt.lower()):
                results.append(
                    log_interaction(
                        uname,
                        txt,
                        channel="COMMENT",
                        ig_user_id=frm_id,
                        media_id=mid,
                        comment_id=cid,
                        live_reply=live_reply,
                    )
                )

    sync_snapshot(fast=True)
    return {"processed": len(results), "results": results}


def update_lead_stage(row_id: int, stage: str) -> dict:
    allowed = {"NEW", "SIZED", "LINK_SENT", "WAITLIST", "CLOSED_PAID", "ARCHIVED"}
    st = (stage or "NEW").upper()
    if st not in allowed:
        raise ValueError(f"Invalid stage: {stage}")
    conn = init_db()
    conn.execute("UPDATE ig_interactions SET lead_stage=? WHERE id=?", (st, int(row_id)))
    conn.commit()
    conn.close()
    return sync_snapshot()


def audit_meta_ig_status(env: dict) -> dict:
    tok = env.get("META_ACCESS_TOKEN", "").strip()
    ig_id = env.get("IG_USER_ID", DEFAULT_IG_ID).strip()
    page_id = env.get("FB_PAGE_ID", DEFAULT_FB_PAGE_ID).strip()
    if not tok:
        return {
            "token_present": False,
            "granted_permissions": [],
            "has_ig_basic": False,
            "has_ig_messages": False,
            "has_ig_comments": False,
            "has_page_messaging": False,
            "mode": "NO_TOKEN",
            "recent_media": [],
            "live_conversations": [],
        }

    perms_resp = _graph_get(f"{GRAPH}/me/permissions?access_token={urllib.parse.quote(tok)}")
    granted = [p["permission"] for p in (perms_resp.get("data") or []) if p.get("status") == "granted"]
    ig_login_tok = env.get("IG_ACCESS_TOKEN", "").strip()
    has_basic = "instagram_basic" in granted or bool(ig_login_tok)
    has_dm = "instagram_manage_messages" in granted or bool(ig_login_tok)
    has_comm = "instagram_manage_comments" in granted or bool(ig_login_tok)
    has_pm = "pages_messaging" in granted

    media_resp = _graph_get(
        f"{GRAPH}/{ig_id}/media?fields=id,caption,media_type,permalink,timestamp,comments_count,like_count&limit=8&access_token={urllib.parse.quote(tok)}"
    )
    recent_media = []
    for m in (media_resp.get("data") or []):
        recent_media.append({
            "id": m.get("id", ""),
            "caption": (m.get("caption") or "")[:110],
            "media_type": m.get("media_type", ""),
            "permalink": m.get("permalink", ""),
            "timestamp": (m.get("timestamp") or "")[:16].replace("T", " "),
            "comments_count": int(m.get("comments_count") or 0),
            "like_count": int(m.get("like_count") or 0),
        })

    live_convs = []
    if ig_login_tok:
        c_resp = _graph_get(
            f"https://graph.instagram.com/v21.0/me/conversations?fields=id,updated_time,participants,messages.limit(2){{id,message,from,created_time}}&limit=10&access_token={urllib.parse.quote(ig_login_tok)}"
        )
        for c in (c_resp.get("data") or []):
            msgs = (c.get("messages") or {}).get("data") or []
            last = msgs[0] if msgs else {}
            live_convs.append({
                "thread_id": c.get("id", ""),
                "updated_time": c.get("updated_time", ""),
                "from": (last.get("from") or {}).get("username") or (last.get("from") or {}).get("name") or "IG User",
                "from_id": (last.get("from") or {}).get("id", ""),
                "last_message": (last.get("message") or "")[:180],
            })

    mode = "LIVE_24X7_AUTO" if (has_dm and has_comm) else ("LIVE_DM_ONLY" if has_dm else "HYBRID_COPILOT_READY")
    return {
        "token_present": True,
        "ig_user_id": ig_id,
        "fb_page_id": page_id,
        "granted_permissions": granted,
        "has_ig_basic": has_basic,
        "has_ig_messages": has_dm,
        "has_ig_comments": has_comm,
        "has_page_messaging": has_pm,
        "mode": mode,
        "missing_for_full_auto": [] if ig_login_tok else [p for p in ("instagram_manage_messages", "instagram_manage_comments") if p not in granted],
        "recent_media": recent_media,
        "live_conversations": live_convs,
    }


def get_tunnel_webhook_url() -> str:
    for rel in ("logs/launchd_wa_tunnel.err.log", "logs/launchd_wa_tunnel.log", "wa_tunnel.log"):
        log_p = WORKSPACE / "scratch" / "autopilot" / rel
        if log_p.exists():
            txt = log_p.read_text(encoding="utf-8", errors="ignore")
            matches = re.findall(r"https://[a-z0-9-]+\.trycloudflare\.com", txt)
            if matches:
                return f"{matches[-1]}/webhook/instagram"
    return "http://127.0.0.1:8791/webhook/instagram"


def sync_snapshot(fast: bool = False) -> dict:
    env = load_env()
    meta_status = None
    if fast and LATEST_JSON.exists():
        try:
            prev = json.loads(LATEST_JSON.read_text(encoding="utf-8"))
            meta_status = prev.get("meta_status")
        except Exception:
            meta_status = None
    if not meta_status:
        try:
            sync_ad_creative_index(force=False)
        except Exception:
            pass
        meta_status = audit_meta_ig_status(env)

    conn = init_db()
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT * FROM ig_interactions ORDER BY id DESC LIMIT 60").fetchall()]
    stage_counts = {}
    for r in rows:
        st = r.get("lead_stage") or "NEW"
        stage_counts[st] = stage_counts.get(st, 0) + 1
    conn.close()

    snap = {
        "generated_at": now_ist(),
        "handle": "@grphx.in",
        "webhook_url": get_tunnel_webhook_url(),
        "verify_token": env.get("WHATSAPP_VERIFY_TOKEN", "grphx_wa_concierge_2027"),
        "meta_status": meta_status,
        "keyword_rules": DEFAULT_KEYWORD_RULES,
        "catalog_count": len(load_dynamic_shopify_catalog()) or len(CATALOG_ROUTES),
        "summary": {
            "total_logged": len(rows),
            "sent_live": sum(1 for r in rows if r.get("sent_live")),
            "sized_leads": sum(1 for r in rows if r.get("recommended_size")),
            "closed_paid": stage_counts.get("CLOSED_PAID", 0),
            "stage_counts": stage_counts,
            "recent_posts_comments": sum(m.get("comments_count", 0) for m in meta_status.get("recent_media", [])),
        },
        "interactions": rows,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    LATEST_JSON.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")
    return snap


def run_simulation() -> dict:
    samples = [
        ("arjun.kicks", "DM", "bro height 5'10 72kg — double waist denim link + price?"),
        ("meera_fits", "COMMENT", "RESET!! need cropped bomber shrug size M"),
        ("rohan.del", "DM", "trackpant ready stock h kya? waist 32 COD available?"),
    ]
    out = [log_interaction(h, txt, channel=ch, live_reply=False) for h, ch, txt in samples]
    snap = sync_snapshot()
    return {"simulated": len(out), "results": out, "snapshot": snap}


def main():
    ap = argparse.ArgumentParser(description="GRPHX Instagram DM & Comment Auto-Closer Agent")
    ap.add_argument("--sync", action="store_true", help="Sync live IG Graph status, media, ads & SQLite ledger")
    ap.add_argument("--simulate", action="store_true", help="Run realistic GRPHX IG DM/Comment closer tests")
    ap.add_argument("--draft-handle", help="Test handle for instant reply generation")
    ap.add_argument("--draft-text", help="Test inbound DM/comment text")
    args = ap.parse_args()

    if args.draft_text:
        res = log_interaction(args.draft_handle or "customer", args.draft_text, channel="DM", live_reply=False)
        sync_snapshot()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return
    if args.simulate:
        res = run_simulation()
        print(json.dumps({"simulated": res["simulated"], "mode": res["snapshot"]["meta_status"]["mode"], "total_logged": res["snapshot"]["summary"]["total_logged"]}, indent=2))
        return
    snap = sync_snapshot()
    print(json.dumps({
        "generated_at": snap["generated_at"],
        "mode": snap["meta_status"]["mode"],
        "webhook_url": snap["webhook_url"],
        "missing_perms": snap["meta_status"].get("missing_for_full_auto", []),
        "recent_media_count": len(snap["meta_status"].get("recent_media", [])),
        "total_logged": snap["summary"]["total_logged"],
    }, indent=2))


if __name__ == "__main__":
    main()
