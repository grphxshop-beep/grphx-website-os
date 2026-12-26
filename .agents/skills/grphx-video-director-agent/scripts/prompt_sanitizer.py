#!/usr/bin/env python3
"""
GRPHX Video Director — Diffusion Prompt Sanitizer
Prevents negative-concept leakage in Wan 2.2 / LTX-2.5 / Kling positive prompts.
Example:
  "Strictly NO welding fire, NO sparks, NO flames." inside a POSITIVE prompt causes
  Wan 2.2 attention to attend to "fire/flames" and hallucinate a candle flame!
This tool automatically:
  1. Strips negated phrases ("strictly no ...", "no ...", "zero ...", "without ...") from positive prompts
  2. Routes the extracted banned nouns cleanly into the Negative Prompt
  3. Merges mandatory GRPHX anti-shrug & quality negative tokens
"""
import argparse
import json
import re
from pathlib import Path

BASE_NEGATIVE_TOKENS = [
    "blurry",
    "distorted face",
    "extra fingers",
    "extra limbs",
    "morphing hands",
    "melting face",
    "warped sunglasses",
    "deformed animal",
    "plastic CGI skin",
    "cartoon",
    "anime",
    "oversaturated",
    "unnatural jerky motion",
    "text",
    "watermark",
    "logo",
    "flickering artifacts",
    "low quality",
    "raised shoulders",
    "shrugging shoulders",
    "shoulder lift",
    "hunched shoulders",
    "arms jumping to hips",
    "sideways leg kick",
    "abrupt jump cut",
]

# Patterns that match negated clauses in positive prompts
NEG_CLAUSE_PATTERNS = [
    # Full sentence starting with Strictly NO / Zero / No ...
    re.compile(r"(?:^|(?<=[.!?]\s))(?:strictly\s+)?(?:no|zero|without|avoid)\s+[^.!?\n]+[.!?]?", re.IGNORECASE),
    # Inline parenthetical or comma/dash negation: ", zero text, no cuts" or "— strictly NO thick smoke, NO fog"
    re.compile(r"(?:[,;—–-]\s*)(?:strictly\s+)?(?:no|zero|without|avoid)\s+[^.,;!?—–\n]+", re.IGNORECASE),
]


def extract_nouns(clause: str) -> list[str]:
    # Remove leading punctuation & negation trigger words
    cleaned = re.sub(r"^[\s,;—–.-]+", "", clause).strip(" .!?,;—–-")
    parts = re.split(r"\s*,\s*|\s+and\s+|\s+or\s+", cleaned)
    nouns = []
    for p in parts:
        p = re.sub(r"^(?:strictly\s+)?(?:no|zero|without|avoid|any)\s+", "", p.strip(), flags=re.IGNORECASE).strip(" .!?,;")
        if p and len(p) <= 48:
            nouns.append(p.lower())
    return nouns


def sanitize_prompt(positive: str, existing_negative: str = "") -> dict:
    extracted = []
    sanitized = positive

    for pat in NEG_CLAUSE_PATTERNS:
        matches = pat.findall(sanitized)
        for m in matches:
            extracted.extend(extract_nouns(m))
        sanitized = pat.sub("", sanitized)

    # Clean punctuation & spacing artifacts
    sanitized = re.sub(r"\s{2,}", " ", sanitized)
    sanitized = re.sub(r"\s+([.,;!?])", r"\1", sanitized)
    sanitized = re.sub(r"([.,;!?]){2,}", r"\1", sanitized)
    sanitized = sanitized.strip(" ,;—–-")
    if sanitized and sanitized[-1] not in ".!?":
        sanitized += "."

    # Deduplicate negative tokens preserving order
    seen = set()
    neg_list = []
    existing_parts = [x.strip() for x in existing_negative.split(",") if x.strip()]
    for tok in BASE_NEGATIVE_TOKENS + existing_parts + extracted:
        key = tok.lower()
        if key not in seen:
            seen.add(key)
            neg_list.append(tok)

    return {
        "positive_clean": sanitized,
        "negative_merged": ", ".join(neg_list),
        "moved_to_negative": extracted,
    }


def main():
    ap = argparse.ArgumentParser(description="Sanitize video prompts to eliminate negative-word leakage")
    ap.add_argument("--text", help="Single prompt string to test")
    ap.add_argument("--in-json", help="Input shots JSON (list of dicts or {'shots': [...]})")
    ap.add_argument("--out-json", help="Output sanitized JSON path")
    args = ap.parse_args()

    if args.text:
        res = sanitize_prompt(args.text)
        print(json.dumps(res, indent=2))
        return

    if not args.in_json:
        raise SystemExit("Provide --text or --in-json")

    raw = json.loads(Path(args.in_json).read_text(encoding="utf-8"))
    shots = raw["shots"] if isinstance(raw, dict) and "shots" in raw else raw

    report = []
    for s in shots:
        res = sanitize_prompt(s.get("prompt", ""), s.get("negative_prompt", ""))
        s["prompt"] = res["positive_clean"]
        s["negative_prompt"] = res["negative_merged"]
        report.append({"id": s.get("id"), "moved_to_negative": res["moved_to_negative"]})

    out_path = Path(args.out_json) if args.out_json else Path(args.in_json).with_name("shots_sanitized.json")
    out_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    print(json.dumps({"saved": str(out_path), "sanitized_shots": report}, indent=2))


if __name__ == "__main__":
    main()
