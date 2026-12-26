#!/usr/bin/env python3
"""
GRPHX Studio OS — Universal Zero-Load Cloud LLM Client
Zero Mac RAM / Zero Disk load. Supports OpenAI-compatible Chat Completions across:
  1. Hugging Face Inference Router (HF_TOKEN)        -> Qwen/Qwen4-35B-A3B or meta-models/Muse-Glimmer-1.5-30B
  2. Groq Cloud (GROQ_API_KEY)                       -> meta-llama/llama-4-scout-17b-16e-instruct (free tier)
  3. OpenRouter (OPENROUTER_API_KEY)                 -> qwen / llama-4 / muse / deepseek models
  4. OpenAI (OPENAI_API_KEY)                         -> gpt-4.1-mini
  5. Custom OpenAI-compatible endpoint (LLM_BASE_URL + LLM_API_KEY + LLM_MODEL)

Reads keys from environment variables or workspace `.env.llm` / `.env.openai`.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, os.path.join(ROOT, "tools", "grphx_trust"))
try:
    import grphx_trust_kernel as trust_kernel
except Exception:
    trust_kernel = None
ENV_FILES = [
    os.path.join(ROOT, ".env.llm"),
    os.path.join(ROOT, ".env.openai"),
    os.path.join(ROOT, ".env.meta"),
    os.path.expanduser("~/.config/grphx/creative/openai.key"),
]

PROVIDER_DEFAULTS = {
    "huggingface": {
        "env_key": "HF_TOKEN",
        "base_url": "https://router.huggingface.co/v1/chat/completions",
        "model": "Qwen/Qwen4-35B-A3B",
    },
    "groq": {
        "env_key": "GROQ_API_KEY",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "model": "qwen/qwen3.8-27b",
    },
    "openrouter": {
        "env_key": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "model": "meta-llama/llama-4-scout:free",
    },
    "openai": {
        "env_key": "OPENAI_API_KEY",
        "base_url": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-4.1-mini",
    },
}


def _load_env_dict():
    data = dict(os.environ)
    for p in ENV_FILES:
        if not os.path.exists(p):
            continue
        raw = Path(p).read_text(encoding="utf-8", errors="ignore")
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                val = v.strip().strip('"').strip("'")
                if val and not val.startswith("YOUR_"):
                    data.setdefault(k.strip(), val)
            elif line.startswith("sk-"):
                data.setdefault("OPENAI_API_KEY", line)
            elif line.startswith("hf_"):
                data.setdefault("HF_TOKEN", line)
    # Also support ~/.cache/huggingface/token if present
    hf_cache = os.path.expanduser("~/.cache/huggingface/token")
    if "HF_TOKEN" not in data and os.path.exists(hf_cache):
        tok = Path(hf_cache).read_text(encoding="utf-8", errors="ignore").strip()
        if tok.startswith("hf_"):
            data["HF_TOKEN"] = tok
    return data


def resolve_cloud_llm():
    """Return active provider config dict or None if no cloud key is configured."""
    env = _load_env_dict()

    # 1. Explicit custom endpoint
    if env.get("LLM_BASE_URL") and env.get("LLM_API_KEY"):
        return {
            "provider": env.get("LLM_PROVIDER", "custom"),
            "base_url": env["LLM_BASE_URL"].rstrip("/"),
            "api_key": env["LLM_API_KEY"],
            "model": env.get("LLM_MODEL", "Qwen/Qwen4-35B-A3B"),
        }

    # 2. Explicit preferred provider order
    pref = (env.get("LLM_PROVIDER") or "").strip().lower()
    order = [pref] if pref in PROVIDER_DEFAULTS else []
    for p in ("huggingface", "groq", "openrouter", "openai"):
        if p not in order:
            order.append(p)

    for prov in order:
        cfg = PROVIDER_DEFAULTS[prov]
        key = env.get(cfg["env_key"], "").strip()
        if key:
            return {
                "provider": prov,
                "base_url": env.get("LLM_BASE_URL") or cfg["base_url"],
                "api_key": key,
                "model": env.get("LLM_MODEL") or cfg["model"],
            }
    return None


GROQ_FALLBACK_MAP = {
    "qwen/qwen3.8-27b": "openai/gpt-oss-120b",
    "openai/gpt-oss-120b": "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b": "qwen/qwen3.8-27b",
}

# In-process circuit breaker for daily-exhausted (RPD/TPD) models so retries never stall on dead buckets
_DAILY_EXHAUSTED_UNTIL = {}


def _is_daily_exhausted(model_name: str) -> bool:
    return time.time() < _DAILY_EXHAUSTED_UNTIL.get(model_name, 0.0)


def _mark_daily_exhausted(model_name: str, err_txt: str) -> None:
    m_min = re.search(r"try again in\s+(\d+)m", err_txt, re.I)
    cooldown = (int(m_min.group(1)) * 60) if m_min else 600
    _DAILY_EXHAUSTED_UNTIL[model_name] = time.time() + min(cooldown, 1800)


def local_ollama_chat(messages, model="qwen2.5-coder:1.5b", max_tokens=250, temperature=0.1, json_format=False, timeout=25):
    """Direct local Ollama inference (100% on-device, ZERO cloud egress, ZERO cloud fallback on timeout)."""
    base = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature, "num_predict": max_tokens},
    }
    if json_format:
        payload["format"] = "json"
    req = urllib.request.Request(
        f"{base}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = ((body.get("message") or {}).get("content") or "").strip()
        return {
            "provider": "ollama_local",
            "model": model,
            "content": content,
            "latency_ms": int((time.time() - t0) * 1000),
            "cloud_egress": False,
        }, None
    except Exception as e:
        return None, f"ollama_local error: {str(e)[:180]}"


def chat_completion(
    messages,
    max_tokens=500,
    temperature=0.25,
    json_mode=False,
    timeout=30,
    model=None,
    tools=None,
    tool_choice="auto",
    reasoning_effort=None,
    allow_fallback=True,
    fallback_model=None,
    max_retry_wait=8.0,
    redact_pii=True,
):
    cfg = resolve_cloud_llm()
    if not cfg:
        return None, "No cloud LLM key configured in .env.llm"

    primary_model = model or cfg["model"]

    # P0.3 DATA EXIT & PRIVACY GUARD:
    # 1. If GRPHX_AI_PRIVACY_MODE=LOCAL_ONLY -> hard-block ALL cloud egress (zero auto-fallback!)
    # 2. Otherwise (HYBRID_REDACTED) -> redact customer phones/emails/PINs + audit every cloud call!
    privacy_mode = trust_kernel.get_ai_privacy_mode() if trust_kernel else "HYBRID_REDACTED"
    if privacy_mode == "LOCAL_ONLY":
        if trust_kernel:
            trust_kernel.log_cloud_egress(cfg["provider"], primary_model, privacy_mode, 0, False, "BLOCKED_BY_LOCAL_ONLY_MODE")
        return None, "CLOUD_EGRESS_BLOCKED_LOCAL_ONLY: GRPHX_AI_PRIVACY_MODE=LOCAL_ONLY forbids cloud LLM calls."

    safe_messages = messages
    total_redacted = 0
    if redact_pii and trust_kernel and isinstance(messages, list):
        safe_messages = []
        for m in messages:
            if isinstance(m, dict) and isinstance(m.get("content"), str):
                cleaned, cnt = trust_kernel.redact_pii_for_cloud(m["content"])
                total_redacted += cnt
                nm = dict(m)
                nm["content"] = cleaned
                safe_messages.append(nm)
            else:
                safe_messages.append(m)

    fb_model = fallback_model or (GROQ_FALLBACK_MAP.get(primary_model) if (allow_fallback and cfg["provider"] == "groq") else None)

    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
        "User-Agent": "GRPHX-Studio-OS/2.0",
    }
    if cfg["provider"] == "openrouter":
        headers["HTTP-Referer"] = "https://www.grphx.in"
        headers["X-Title"] = "GRPHX Studio OS"

    def _build_payload(target_model):
        p = {
            "model": target_model,
            "messages": safe_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            p["tools"] = tools
            if tool_choice:
                p["tool_choice"] = tool_choice
        if json_mode and not tools and cfg["provider"] in ("openai", "groq", "openrouter"):
            p["response_format"] = {"type": "json_object"}
        if cfg["provider"] == "groq":
            if "gpt-oss" in target_model.lower():
                p["reasoning_effort"] = reasoning_effort if (reasoning_effort in ("low", "medium", "high")) else "low"
            elif "qwen" in target_model.lower():
                if reasoning_effort in ("none", "default"):
                    p["reasoning_effort"] = reasoning_effort
                else:
                    p["reasoning_effort"] = "none"
        return p

    active_model = primary_model
    fallback_used = False
    attempted_models = []
    if fb_model and _is_daily_exhausted(primary_model) and not _is_daily_exhausted(fb_model):
        active_model = fb_model
        fallback_used = True

    for attempt in range(4):
        attempted_models.append(active_model)
        payload = _build_payload(active_model)
        req = urllib.request.Request(
            cfg["base_url"],
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            choice = (body.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            content = (msg.get("content") or "").strip()
            tool_calls = msg.get("tool_calls") or []
            reasoning = (msg.get("reasoning") or "").strip()
            usage = body.get("usage") or {}
            if trust_kernel:
                trust_kernel.log_cloud_egress(cfg["provider"], active_model, privacy_mode, total_redacted, True, "OK")
            return {
                "provider": cfg["provider"],
                "model": active_model,
                "primary_model": primary_model,
                "fallback_used": fallback_used,
                "attempted_models": attempted_models,
                "pii_redacted_count": total_redacted,
                "content": content,
                "tool_calls": tool_calls,
                "reasoning": reasoning,
                "finish_reason": choice.get("finish_reason") or "",
                "usage": usage,
                "raw_message": msg,
            }, None
        except urllib.error.HTTPError as e:
            err_txt = e.read().decode("utf-8", errors="replace")[:360]
            if e.code == 429:
                is_daily = bool(re.search(r"requests per day|\(RPD\)|tokens per day|\(TPD\)", err_txt, re.I))
                if is_daily:
                    _mark_daily_exhausted(active_model, err_txt)
                    # Try alternate model immediately if it is NOT daily-exhausted
                    alt = fb_model if active_model == primary_model else primary_model
                    if alt and alt != active_model and not _is_daily_exhausted(alt) and attempt < 3:
                        active_model = alt
                        fallback_used = True
                        continue
                    return None, f"{cfg['provider']} HTTP 429 (DAILY_RPD_EXHAUSTED): {err_txt}"
                if attempt < 3:
                    # Per-minute TPM burst -> zero-sleep failover to non-exhausted secondary bucket
                    alt = fb_model if active_model == primary_model else None
                    if alt and not fallback_used and not _is_daily_exhausted(alt) and alt != active_model:
                        active_model = alt
                        fallback_used = True
                        continue
                    m_wait = re.search(r"try again in\s+([0-9.]+)\s*s", err_txt, re.I)
                    wait_s = min(float(max_retry_wait), (float(m_wait.group(1)) + 1.0) if m_wait else (2.5 * (attempt + 1)))
                    if wait_s > 0:
                        time.sleep(wait_s)
                    continue
            return None, f"{cfg['provider']} HTTP {e.code}: {err_txt}"
        except Exception as e:
            return None, f"{cfg['provider']} error: {str(e)[:220]}"
    return None, f"{cfg['provider']} HTTP 429: retries exhausted"


def extract_json_object(text):
    if not text:
        return None
    # Strip <think>...</think> blocks if reasoning model outputs them
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.S).strip()
    try:
        return json.loads(cleaned)
    except Exception:
        m = re.search(r"\{.*\}", cleaned, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


if __name__ == "__main__":
    cfg = resolve_cloud_llm()
    if not cfg:
        print("CLOUD_LLM_STATUS: NOT_CONFIGURED (Add HF_TOKEN, GROQ_API_KEY, OPENROUTER_API_KEY, or OPENAI_API_KEY to .env.llm)")
    else:
        print(f"CLOUD_LLM_STATUS: READY | provider={cfg['provider']} | model={cfg['model']}")
        res, err = chat_completion(
            [{"role": "user", "content": "Reply with exactly: GRPHX_CLOUD_OK"}],
            max_tokens=30,
            temperature=0.0,
        )
        print("LIVE_PING:", res if res else f"FAILED ({err})")
