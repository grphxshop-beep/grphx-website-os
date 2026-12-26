#!/usr/bin/env python3
"""
GRPHX™ — Shared Semantic Intent & Thread Intelligence Brain (`grphx_dm_brain.py`)
Used by BOTH Instagram DM Auto-Closer (`ig_dm_closer_agent.py`) and 2-Way WhatsApp Concierge (`wa_concierge_server.py`).

Prevents brittle keyword misfires (e.g. "small brands" -> Sizing, "portfolio link" -> Product Link,
"snehainfluencer@gmail.com" follow-up in a collab thread -> Pre-Launch Waitlist!) by combining:
  1. High-precision deterministic guards (Collab, B2B/Agency/Vendor, Exchange/Return, Order Tracking, Policy, Noise)
  2. Persistent per-thread mode memory (COLLAB_PARTNERSHIP / B2B_VENDOR_PITCH / SUPPORT / SHOPPING)
  3. Zero-load Cloud LLM semantic JSON classifier (Groq qwen/qwen3.8-27b) with strict topic-isolation rules
"""

import json
import os
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_command_center"))
try:
    from cloud_llm_client import chat_completion, extract_json_object, resolve_cloud_llm
except Exception:
    chat_completion = None
    extract_json_object = lambda t: None
    resolve_cloud_llm = lambda: None


# --- High-Precision Non-Shopping Detectors ---

COLLAB_RE = re.compile(
    r"\b("
    r"collab|collaboration|collaborations|collaborate|collaborating|"
    r"influencer|ugc\s*creator|content\s*creator|creator\s*with|"
    r"sponsorship|sponsor|campus|cultural\s*fest|college\s*fest|festival|"
    r"barter|pr\s*package|brand\s*ambassador|partnership|partnerships|"
    r"paid\s*brand\s*collab|shoot\s*with\s*you|modeling|modelling|"
    r"stylist\s*looking|portfolio\s*:|rate\s*card|media\s*kit|monthly\s*reach|"
    r"model\s*[•|/\-]\s*influencer|editorial\s*shoot\s*collab|"
    r"reel\s*shoot|shoot\s*karein|shoot\s*deck|\d+\s*k\+?\s*followers"
    r")\b",
    re.I,
)

B2B_VENDOR_RE = re.compile(
    r"\b("
    r"make\s+(?:an?\s+)?(?:interactive\s+)?websites?|"
    r"build\s+(?:an?\s+|your\s+)?(?:website|store|shopify|app)|"
    r"web\s*design(?:er)?|web\s*dev(?:eloper)?|shopify\s*(?:developer|expert|agency|partner)|"
    r"digital\s*marketing|performance\s*marketing|meta\s*ads\s*agency|social\s*media\s*management|"
    r"seo\s*services|lead\s*generation|growth\s*agency|creative\s*agency|ad\s*agency|production\s*house|"
    r"printing\s*(?:&|and)\s*packaging|custom\s*packaging|rigid\s*packaging|corrugated\s*box|"
    r"woven\s*labels?|hang\s*tags?\s*manufacturer|garment\s*manufacturer|fabric\s*supplier|"
    r"wholesale\s*supplier|bulk\s*manufacturing|export\s*house|sampling\s*unit|"
    r"video\s*edit(?:or|ing)\s*(?:services|for\s*your\s*brand)|3d\s*animation\s*services|"
    r"for\s+small\s+brands|for\s+your\s+brand\s+as\s*well|help\s+scale\s+your\s+brand|"
    r"book\s+a\s+quick\s+call|15[\s-]*min\s+call|schedule\s+a\s+demo|our\s+clients|"
    r"we\s+specialize\s+in|we\s+offer\s+services|freelance\s+(?:designer|developer|editor)|"
    r"contact\s+sales\s+team|looking\s+for\s+a\s+job|hiring|internship|resume|cv\b"
    r")\b",
    re.I,
)

EXCHANGE_RETURN_RE = re.compile(
    r"\b("
    r"exchange|return|returns|refund|refunds|reverse\s*pickup|pickup\s*fee|"
    r"restocking|store\s*credit|damaged|defective|defect|torn|wrong\s*item|wrong\s*size|"
    r"doesn'?t\s*fit|does\s*not\s*fit|too\s*big|too\s*tight|too\s*loose|size\s*issue"
    r")\b",
    re.I,
)

ORDER_TRACK_RE = re.compile(
    r"\b("
    r"track\s+(?:my\s+)?(?:order|package|shipment|parcel)|tracking|where\s+is\s+my\s+order|order\s+status|my\s+order|when\s+will\s+my\s+order|"
    r"has\s+my\s+order|awb|courier|delhivery|shiprocket\s+tracking|not\s+delivered|delayed\s+order"
    r")\b|#(?:gx[\-]?)?\d{3,6}\b",
    re.I,
)

POLICY_ONLY_RE = re.compile(
    r"\b("
    r"cod\s*available|cash\s*on\s*delivery|partial\s*cod|10%\s*advance|"
    r"shipping\s*charges?|delivery\s*time|how\s*many\s*days|free\s*shipping|"
    r"prepaid\s*(?:discount|offer)|payment\s*methods?|do\s*you\s*ship\s*to"
    r")\b",
    re.I,
)

GREETING_ONLY_RE = re.compile(
    r"^\s*(?:hi+|hey+|hello+|hii+|heyy+|yo+|hola|namaste|good\s*(?:morning|afternoon|evening)|gm|ge|sup)[\s!.,🙏👋🖤✨]*$",
    re.I,
)

ACK_ONLY_RE = re.compile(
    r"^\s*(?:(?:ok|okay|okk+|k|kk|thanks|thank\s*you|thx|ty|cool|nice|great|awesome|sure|noted|done|alright|got\s*it|np|welcome|will\s*check|sounds\s*good|haha+|lol|lmao|hmm+|yep|yup|👍|🔥|❤️|🖤|😍|😂|🙏|🙌|💯|✨|👌|🤍)[!.,\s]*)+$",
    re.I,
)

EMAIL_OR_LINK_ONLY_RE = re.compile(
    r"^\s*(?:[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}|https?://\S+|@\w[\w.]{1,30})\s*$",
    re.I,
)

# Strict garment-sizing regex: NEVER matches bare "small", "medium", "large", or "fit" out of context!
STRICT_SIZING_RE = re.compile(
    r"(?:"
    r"\b(?:sizing|size\s*guide|size\s*chart|what\s*size|which\s*size|my\s*size|usual\s*size)\b|"
    r"\bsize\s*[:\-=]?\s*(?:xs|s|m|l|xl|2xl|3xl|xxl|small|medium|large)\b|"
    r"\b(?:small|medium|large|xl|2xl)\s*size\b|"
    r"\b(?:height|weight|waist|inseam|chest)\b|"
    r"\b\d{2,3}\s*(?:kg|kgs|kilo|cm)\b|"
    r"\b[456]\s*(?:'|’|ft|feet)\s*\d{0,2}\b|"
    r"\bhow\s+does\s+(?:it|this|the)\s+fit\b|\boversized\s+fit\b|\b330\s*gsm\b"
    r")",
    re.I,
)


VALID_INTENTS = {
    "COLLAB_INFLUENCER",
    "B2B_VENDOR_PITCH",
    "EXCHANGE_RETURN",
    "ORDER_TRACKING",
    "PAYMENT_SHIPPING_POLICY",
    "PRODUCT_INQUIRY",
    "SIZING_FIT",
    "WAITLIST_ENROLLMENT",
    "GENERAL_GREETING",
    "ACK_OR_CASUAL",
}


def deterministic_classify(
    text: str,
    thread_mode: str = "",
    has_product_mention: bool = False,
    has_ad_or_post_context: bool = False,
    has_phone: bool = False,
) -> dict | None:
    """
    Fast, 100% deterministic classification for unmistakable intents.
    Returns None when the message is nuanced and should go to the Semantic LLM Classifier.
    """
    clean = (text or "").strip()
    if not clean:
        return {"intent": "ACK_OR_CASUAL", "confidence": 1.0, "source": "RULE_EMPTY"}

    # 1. Pure acknowledgement / emoji
    if ACK_ONLY_RE.match(clean):
        return {"intent": "ACK_OR_CASUAL", "confidence": 1.0, "source": "RULE_ACK"}

    # 2. Sticky thread continuity: if this person is ALREADY in a Collab or B2B pitch thread,
    # follow-ups like their email ("snehainfluencer17@gmail.com"), portfolio link, phone number,
    # or "let me know" MUST STAY in that non-shopping lane unless they explicitly ask to BUY a GRPHX garment!
    if thread_mode in ("COLLAB_PARTNERSHIP", "B2B_VENDOR_PITCH") and not has_product_mention and not has_ad_or_post_context:
        if EMAIL_OR_LINK_ONLY_RE.match(clean) or has_phone or len(clean.split()) <= 18:
            intent = "COLLAB_INFLUENCER" if thread_mode == "COLLAB_PARTNERSHIP" else "B2B_VENDOR_PITCH"
            return {"intent": intent, "confidence": 0.98, "source": "RULE_STICKY_THREAD", "is_followup": True}

    # 3. Explicit B2B / agency / web dev / vendor / job pitch (check BEFORE shopping words like "small", "fit", "price", "link"!)
    if B2B_VENDOR_RE.search(clean) and not has_product_mention:
        return {"intent": "B2B_VENDOR_PITCH", "confidence": 0.96, "source": "RULE_B2B"}

    # 4. Explicit Influencer / Creator / Model / Sponsorship collab pitch
    if COLLAB_RE.search(clean) and not has_product_mention:
        return {"intent": "COLLAB_INFLUENCER", "confidence": 0.96, "source": "RULE_COLLAB"}

    # 5. Pure greeting ("Hi", "Hello") WITHOUT any attached ad/post context
    if GREETING_ONLY_RE.match(clean) and not has_ad_or_post_context:
        return {"intent": "GENERAL_GREETING", "confidence": 0.98, "source": "RULE_GREETING"}

    # 6. Exchange / Return / Refund / Defect inquiry
    if EXCHANGE_RETURN_RE.search(clean):
        return {"intent": "EXCHANGE_RETURN", "confidence": 0.94, "source": "RULE_EXCHANGE"}

    # 7. Order Tracking / Existing Order Status
    if ORDER_TRACK_RE.search(clean) and not has_ad_or_post_context:
        return {"intent": "ORDER_TRACKING", "confidence": 0.93, "source": "RULE_TRACKING"}

    # 8. Pure Payment / Shipping / COD policy question (without asking about a specific SKU)
    if POLICY_ONLY_RE.search(clean) and not has_product_mention and not has_ad_or_post_context:
        return {"intent": "PAYMENT_SHIPPING_POLICY", "confidence": 0.90, "source": "RULE_POLICY"}

    return None


def classify_message_intent(
    text: str,
    channel: str = "DM",
    thread_mode: str = "",
    recent_history: list[dict] | None = None,
    has_product_mention: bool = False,
    has_ad_or_post_context: bool = False,
    has_phone: bool = False,
    use_llm: bool = True,
) -> dict:
    """
    Hybrid Semantic Intent Router:
      1. Fast deterministic check for obvious collab/B2B/exchange/tracking/greeting/sticky-thread cases.
      2. For nuanced free-form messages, runs Groq qwen/qwen3.8-27b JSON classifier with conversation history
         so words like 'small brand', 'good fit', 'drop your email', 'my pricing' NEVER trigger product/sizing bots!
    """
    det = deterministic_classify(
        text,
        thread_mode=thread_mode,
        has_product_mention=has_product_mention,
        has_ad_or_post_context=has_ad_or_post_context,
        has_phone=has_phone,
    )
    if det:
        return det

    # If the user explicitly clicked an Ad / shared a GRPHX post OR explicitly named a GRPHX garment
    if has_ad_or_post_context and not B2B_VENDOR_RE.search(text or "") and not COLLAB_RE.search(text or ""):
        if has_phone:
            return {"intent": "WAITLIST_ENROLLMENT", "confidence": 0.95, "source": "RULE_AD_WAITLIST"}
        return {"intent": "PRODUCT_INQUIRY", "confidence": 0.95, "source": "RULE_AD_CONTEXT"}

    if use_llm and resolve_cloud_llm() and chat_completion:
        hist_lines = []
        for h in (recent_history or [])[-4:]:
            role = h.get("role", "user")
            msg = (h.get("text") or "").strip()[:180]
            if msg:
                hist_lines.append(f"- {role}: {msg}")
        hist_block = "\n".join(hist_lines) if hist_lines else "(no prior messages)"

        sys_prompt = (
            "You are the Intent Classifier for GRPHX (@grphx.in / www.grphx.in), an Indian luxury streetwear clothing brand.\n"
            "Classify the latest inbound message into EXACTLY ONE intent JSON object:\n"
            '{"intent": "...", "is_followup": true/false, "topic_summary": "short 4-8 word summary"}\n\n'
            "Allowed intents:\n"
            "- COLLAB_INFLUENCER: influencer, model, creator, UGC, stylist, photographer, event/fest sponsorship, barter/paid collab, OR sharing email/portfolio/handles as a follow-up to a collab pitch.\n"
            "- B2B_VENDOR_PITCH: someone selling/offering services or supplies to GRPHX (websites, web design, marketing/ads agency, video editing, packaging, printing, fabrics, manufacturing, jobs/internships).\n"
            "- EXCHANGE_RETURN: asking about size exchange, return, refund, reverse pickup, ₹100 fee, store credit, or damaged/defective garment.\n"
            "- ORDER_TRACKING: asking where an existing order is, tracking link, delivery delay, AWB, dispatch status.\n"
            "- PAYMENT_SHIPPING_POLICY: asking ONLY about COD rules, 10% advance, prepaid discount, shipping cost, or delivery days.\n"
            "- WAITLIST_ENROLLMENT: a genuine clothing buyer sharing their phone/WhatsApp/size to join the 01.01.2027 drop waitlist.\n"
            "- SIZING_FIT: a genuine clothing buyer asking about garment sizing, height/weight fit, waist, or GSM.\n"
            "- PRODUCT_INQUIRY: a genuine clothing buyer asking about GRPHX garments, prices, stock, drop, or links.\n"
            "- GENERAL_GREETING: simple hello/hi with no specific request yet.\n"
            "- ACK_OR_CASUAL: ok, thanks, cool, emoji, casual non-shopping remark needing no sales push.\n\n"
            "CRITICAL DISAMBIGUATION RULES:\n"
            "- 'small brands', 'website for your brand', 'agency pricing', 'portfolio link', 'drop your email' are B2B_VENDOR_PITCH or COLLAB_INFLUENCER — NEVER SIZING_FIT or PRODUCT_INQUIRY!\n"
            "- If the previous turn was COLLAB_INFLUENCER or B2B_VENDOR_PITCH and the sender replies with an email, phone number, link, or short follow-up, KEEP it as COLLAB_INFLUENCER or B2B_VENDOR_PITCH!\n"
            "- Return ONLY valid JSON."
        )
        user_prompt = (
            f"Channel: {channel}\n"
            f"Current thread_mode: {thread_mode or 'NEW'}\n"
            f"Recent history:\n{hist_block}\n\n"
            f"Latest inbound message:\n{text}"
        )
        res, _ = chat_completion(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            max_tokens=110,
            temperature=0.0,
            json_mode=True,
            timeout=10,
        )
        if res and res.get("content"):
            obj = extract_json_object(res["content"])
            if isinstance(obj, dict) and obj.get("intent") in VALID_INTENTS:
                return {
                    "intent": obj["intent"],
                    "is_followup": bool(obj.get("is_followup")),
                    "topic_summary": str(obj.get("topic_summary") or "")[:120],
                    "confidence": 0.92,
                    "source": f"LLM_CLASSIFIER ({res['provider']}/{res['model']})",
                }

    # Safe fallback if LLM unavailable
    if has_product_mention:
        return {"intent": "PRODUCT_INQUIRY", "confidence": 0.85, "source": "FALLBACK_SKU"}
    if has_phone and thread_mode not in ("COLLAB_PARTNERSHIP", "B2B_VENDOR_PITCH"):
        return {"intent": "WAITLIST_ENROLLMENT", "confidence": 0.85, "source": "FALLBACK_PHONE"}
    if STRICT_SIZING_RE.search(text or ""):
        return {"intent": "SIZING_FIT", "confidence": 0.82, "source": "FALLBACK_SIZING"}
    return {"intent": "PRODUCT_INQUIRY", "confidence": 0.5, "source": "FALLBACK_DEFAULT"}


def build_non_shopping_reply(intent: str, sender_label: str = "", is_followup: bool = False, channel: str = "DM") -> dict:
    """
    Generate crisp, strictly on-topic replies for non-shopping intents.
    GUARANTEE: ZERO product links, ZERO sizing asks, ZERO pre-launch waitlist pitches!
    """
    prefix = f"Hey {sender_label} — " if sender_label else "Hey — "

    if intent == "ACK_OR_CASUAL":
        return {
            "intent": "ACK_NO_REPLY",
            "reply": "",
            "thread_mode": "",
            "skip_reply": True,
        }

    if intent == "COLLAB_INFLUENCER":
        if is_followup:
            reply = (
                f"{prefix}got it, thanks! We've logged your details for our studio partnerships team — "
                f"they'll reach out directly if it aligns with our upcoming shoots."
            )
        else:
            reply = (
                f"{prefix}thanks for reaching out to GRPHX. We've noted your collaboration inquiry for our studio partnerships team — "
                f"you can also email your portfolio/deck to grphx.shop@gmail.com and the team will connect if it's a fit for upcoming shoots."
            )
        return {
            "intent": "COLLAB_HANDOFF",
            "reply": reply,
            "thread_mode": "COLLAB_PARTNERSHIP",
            "skip_reply": False,
        }

    if intent == "B2B_VENDOR_PITCH":
        if is_followup:
            reply = f"{prefix}thanks, we've noted your details for future reference."
        else:
            reply = (
                f"{prefix}thanks for reaching out! We're not looking for external agency, web, or vendor services at the moment, "
                f"but we've noted your message and will reach out if we need support down the line."
            )
        return {
            "intent": "B2B_POLITE_DECLINE",
            "reply": reply,
            "thread_mode": "B2B_VENDOR_PITCH",
            "skip_reply": False,
        }

    if intent == "EXCHANGE_RETURN":
        reply = (
            f"{prefix}here's how GRPHX exchanges & returns work:\n"
            f"• 7-day size exchange from delivery (item must be unused, unwashed, with tags intact; one exchange per order).\n"
            f"• WhatsApp your order number to +91 78369 72877 (or share it right here) and we'll arrange reverse pickup.\n"
            f"• A ₹100 pickup/restocking fee applies, except for defective or damaged items reported within 3 days of delivery.\n"
            f"• Prepaid refunds go to the original payment method within 5–7 business days after approval; COD orders receive store credit only."
        )
        return {
            "intent": "EXCHANGE_RETURN_SUPPORT",
            "reply": reply,
            "thread_mode": "SUPPORT_EXCHANGE",
            "skip_reply": False,
        }

    if intent == "ORDER_TRACKING":
        reply = (
            f"{prefix}please share your 4-digit GRPHX order number (e.g. #1045) "
            f"and we'll pull your live dispatch & courier tracking status right away."
        )
        return {
            "intent": "ORDER_TRACKING_SUPPORT",
            "reply": reply,
            "thread_mode": "SUPPORT_ORDER",
            "skip_reply": False,
        }

    if intent == "PAYMENT_SHIPPING_POLICY":
        reply = (
            f"{prefix}here are our shipping & payment terms:\n"
            f"• Free shipping across India. In-stock orders dispatch within 48 hours; THE RESET dispatch starts from 3rd January 2027. Delivery takes 3–7 business days after dispatch.\n"
            f"• Full COD is available up to ₹1,599. COD orders above ₹1,599 require a 10% advance (UPI / Card) to confirm dispatch, with the balance payable on delivery.\n"
            f"• From 01.01.2027, 8pm IST: prepaid orders get 3% OFF + priority dispatch (waitlist members get 5% OFF on WhatsApp from 7pm IST)."
        )
        return {
            "intent": "POLICY_INFO",
            "reply": reply,
            "thread_mode": "SHOPPING",
            "skip_reply": False,
        }

    if intent == "GENERAL_GREETING":
        reply = (
            f"{prefix}welcome to GRPHX! How can we help you today — "
            f"are you looking for a specific piece, sizing help, an existing order, or something else?"
        )
        return {
            "intent": "GREETING_CLEAN",
            "reply": reply,
            "thread_mode": "",
            "skip_reply": False,
        }

    return {"intent": "", "reply": "", "thread_mode": "", "skip_reply": False}
