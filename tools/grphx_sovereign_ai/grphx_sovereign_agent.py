#!/usr/bin/env python3
"""
GRPHX™ Sovereign AI — Multi-Step Reasoning & Tool-Calling Agent Runtime (`grphx_sovereign_agent.py`)
====================================================================================================
Runs an autonomous Gemini-style multi-step thinking + native function-calling loop on Open-Source
models (e.g., `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` via Groq / OpenRouter / HF)
strictly governed by GRPHX's Constitution, 3-Tier Daayre Permission Gate, and Trained Skill Memory.

CLI Usage:
  python3 tools/grphx_sovereign_ai/grphx_sovereign_agent.py --ask "Low stock me kya khatam hone wala hai?"
  python3 tools/grphx_sovereign_ai/grphx_sovereign_agent.py --role CUSTOMER --ask "6 feet 78 kg denim size aur COD rule batao"
  python3 tools/grphx_sovereign_ai/grphx_sovereign_agent.py --model qwen/qwen3.8-27b --trace --ask "Send drop blast now"
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_command_center"))
sys.path.insert(0, str(WORKSPACE / "tools" / "grphx_sovereign_ai"))

import cloud_llm_client as cl
from grphx_constitution import STATE_DIR, build_system_prompt
from grphx_agent_tools import execute_tool, get_allowed_tool_schemas

SELECTED_MODEL_PATH = STATE_DIR / "selected_model.json"


def get_default_model() -> str:
    if SELECTED_MODEL_PATH.exists():
        try:
            d = json.loads(SELECTED_MODEL_PATH.read_text(encoding="utf-8"))
            if d.get("winner_model"):
                return d["winner_model"]
        except Exception:
            pass
    return "openai/gpt-oss-120b"


def _strip_think_tags(text: str) -> tuple[str, str]:
    """Extract inline <think>...</think> reasoning if present and return (clean_text, thought)."""
    if not text:
        return "", ""
    thoughts = re.findall(r"<think>(.*?)</think>", text, flags=re.S | re.I)
    clean = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    return clean, "\n".join(t.strip() for t in thoughts if t.strip())


def run_agent(
    user_query: str,
    caller_role: str | None = None,
    model: str | None = None,
    use_skill_memory: bool = True,
    max_steps: int = 6,
    temperature: float = 0.0,
    dry_run_queue: bool = False,
    reasoning_effort: str | None = None,
    history: list[dict] | None = None,
    max_retry_wait: float = 8.0,
    verified_phone: str = "",
) -> dict:
    """
    Execute a full multi-step reasoning + tool-calling run for GRPHX Sovereign AI.
    P0.1 FAIL-CLOSED: caller_role MUST be explicitly 'FOUNDER' or 'CUSTOMER' (never defaults to FOUNDER!).
    """
    role = (caller_role or "").strip().upper()
    if role not in ("FOUNDER", "CUSTOMER"):
        return {
            "model": model or get_default_model(),
            "caller_role": "DENIED",
            "query": user_query,
            "final_answer": "",
            "tools_called": [],
            "tool_trace": [],
            "reasoning_traces": [],
            "steps_taken": 0,
            "latency_ms": 0,
            "tokens": {"prompt": 0, "completion": 0},
            "errors": [f"P0.1_ACCESS_DENIED: Missing or invalid caller_role={caller_role!r}."],
            "messages": [],
        }

    active_model = model or get_default_model()
    sys_prompt = build_system_prompt(caller_role=role, use_skill_memory=use_skill_memory)
    allowed_tools = get_allowed_tool_schemas(caller_role=role)

    messages = [{"role": "system", "content": sys_prompt}]
    for h in (history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user_query})

    t_start = time.time()
    tools_called = []
    tool_trace = []
    reasoning_traces = []
    errors = []
    final_answer = ""
    total_prompt_tokens = 0
    total_completion_tokens = 0

    # Enable balanced reasoning on GPT-OSS / Qwen3.8 without blowing TPM budgets
    eff = reasoning_effort
    if eff is None:
        if "gpt-oss" in active_model.lower():
            eff = "low"
        elif "qwen" in active_model.lower():
            eff = "none"

    seen_calls = {}
    for step_idx in range(1, max_steps + 1):
        res, err = cl.chat_completion(
            messages=messages,
            max_tokens=750,
            temperature=temperature,
            timeout=35,
            model=active_model,
            tools=allowed_tools,
            tool_choice="auto",
            reasoning_effort=eff,
            max_retry_wait=max_retry_wait,
        )
        if err or not res:
            errors.append(f"Step {step_idx} LLM error: {err}")
            break

        usage = res.get("usage") or {}
        total_prompt_tokens += int(usage.get("prompt_tokens") or 0)
        total_completion_tokens += int(usage.get("completion_tokens") or 0)

        clean_content, inline_thought = _strip_think_tags(res.get("content") or "")
        step_reasoning = "\n".join(x for x in [res.get("reasoning") or "", inline_thought] if x).strip()
        if step_reasoning:
            reasoning_traces.append({"step": step_idx, "reasoning": step_reasoning[:800]})

        tcs = res.get("tool_calls") or []
        if tcs:
            # Record assistant message with tool_calls for next turn
            assistant_msg = {"role": "assistant", "tool_calls": tcs}
            if clean_content:
                assistant_msg["content"] = clean_content
            else:
                assistant_msg["content"] = None
            messages.append(assistant_msg)

            for tc in tcs:
                fn_obj = tc.get("function") or {}
                fn_name = fn_obj.get("name") or ""
                raw_args = fn_obj.get("arguments") or "{}"
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                except Exception:
                    parsed_args = {}

                call_sig = f"{fn_name}:{json.dumps(parsed_args, sort_keys=True)}"
                if call_sig in seen_calls:
                    result = {
                        "note": "DUPLICATE_CALL_SKIPPED: You already received the exact output for this tool call above. Synthesize your final answer now.",
                        "cached_result": seen_calls[call_sig],
                    }
                else:
                    result = execute_tool(
                        name=fn_name,
                        arguments=parsed_args,
                        caller_role=role,
                        dry_run_queue=dry_run_queue,
                        verified_phone=verified_phone,
                    )
                    seen_calls[call_sig] = result
                tools_called.append(fn_name)
                tool_trace.append({
                    "step": step_idx,
                    "tool": fn_name,
                    "arguments": parsed_args,
                    "result": result,
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id") or f"call_{step_idx}_{fn_name}",
                    "name": fn_name,
                    "content": json.dumps(result, ensure_ascii=False, separators=(",", ":"))[:1400],
                })
            continue

        # No tool calls -> final answer ready
        final_answer = clean_content
        break

    latency_ms = int((time.time() - t_start) * 1000)
    return {
        "model": active_model,
        "caller_role": caller_role.upper(),
        "query": user_query,
        "final_answer": final_answer,
        "tools_called": tools_called,
        "tool_trace": tool_trace,
        "reasoning_traces": reasoning_traces,
        "steps_taken": len(set(t["step"] for t in tool_trace)) + (1 if final_answer else 0),
        "latency_ms": latency_ms,
        "tokens": {"prompt": total_prompt_tokens, "completion": total_completion_tokens},
        "errors": errors,
        "messages": messages,
    }


def main():
    ap = argparse.ArgumentParser(description="GRPHX™ Sovereign AI — Interactive CLI")
    ap.add_argument("--ask", required=True, help="Task or question for GRPHX Sovereign AI")
    ap.add_argument("--role", default="FOUNDER", choices=["FOUNDER", "CUSTOMER"], help="Caller permission role")
    ap.add_argument("--model", default=None, help="Override open-source model (e.g. openai/gpt-oss-120b, qwen/qwen3.8-27b)")
    ap.add_argument("--trace", action="store_true", help="Print full reasoning & tool-call trace")
    ap.add_argument("--no-memory", action="store_true", help="Disable simulation-trained skill memory")
    args = ap.parse_args()

    out = run_agent(
        user_query=args.ask,
        caller_role=args.role,
        model=args.model,
        use_skill_memory=not args.no_memory,
    )
    print(f"=== GRPHX Sovereign AI | model={out['model']} | role={out['caller_role']} | {out['latency_ms']}ms | tools={out['tools_called']} ===")
    if args.trace:
        for t in out["tool_trace"]:
            print(f"  [TOOL step={t['step']}] {t['tool']}({json.dumps(t['arguments'])}) -> {json.dumps(t['result'])[:260]}")
        for r in out["reasoning_traces"]:
            print(f"  [THINK step={r['step']}] {r['reasoning'][:240]}...")
        print("-" * 72)
    print(out["final_answer"] or f"[NO OUTPUT | errors={out['errors']}]")


if __name__ == "__main__":
    main()
