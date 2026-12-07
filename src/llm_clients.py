import hashlib
import json
import time
from pathlib import Path

from groq import Groq
from google import genai
from google.genai import types

import config

CACHE_DIR = Path("data/cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_groq = Groq(api_key=config.GROQ_API_KEY, max_retries=0) if config.GROQ_API_KEY else None
_gemini = genai.Client(api_key=config.GOOGLE_API_KEY) if config.GOOGLE_API_KEY else None


# ---------- provider calls (each returns text, input_tokens, output_tokens) ----------

def _call_groq(model, prompt, system, max_tokens, effort=None):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    extra = {"reasoning_effort": effort} if effort else {}
    resp = _groq.chat.completions.create(
        model=model, messages=messages, max_tokens=max_tokens, temperature=0.2, **extra
    )
    return (
        resp.choices[0].message.content,
        resp.usage.prompt_tokens,
        resp.usage.completion_tokens,
    )


def _call_gemini(model, prompt, system, max_tokens, effort=None):
    resp = _gemini.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=max_tokens,
            temperature=0.2,
        ),
    )
    u = resp.usage_metadata
    in_tok = (u.prompt_token_count or 0) if u else 0
    out_tok = ((u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)) if u else 0
    return resp.text or "", in_tok, out_tok


_PROVIDERS = {"groq": _call_groq, "gemini": _call_gemini}


# ---------- cache ----------

def _cache_path(tier, model, prompt, system, max_tokens):
    key = json.dumps([tier, model, prompt, system, max_tokens])
    return CACHE_DIR / (hashlib.sha256(key.encode()).hexdigest() + ".json")


def _cost(tier, in_tok, out_tok):
    price = config.PRICE_PER_M[tier]
    return round((in_tok * price["in"] + out_tok * price["out"]) / 1_000_000, 8)


# ---------- main entry point ----------

def call_llm(tier, prompt, system=None, max_tokens=512, use_cache=True):
    """Call the model for a tier. Always returns the same dict shape:
    text, tier, model, latency_ms, input_tokens, output_tokens, cost, cached"""
    cfg = config.MODELS[tier]
    provider, model = cfg["provider"], cfg["name"]
    effort = cfg.get("effort")
    cache_model = model + "|" + effort if effort else model
    path = _cache_path(tier, cache_model, prompt, system, max_tokens)

    if use_cache and path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        result["cost"] = _cost(tier, result["input_tokens"], result["output_tokens"])
        result["cached"] = True  # latency_ms is the ORIGINAL call's latency
        return result

    call = _PROVIDERS[provider]
    retries = getattr(config, "MAX_RETRIES", 5)
    last_error = None
    for attempt in range(retries):
        try:
            start = time.perf_counter()
            text, in_tok, out_tok = call(model, prompt, system, max_tokens, effort)
            latency_ms = round((time.perf_counter() - start) * 1000)
            result = {
                "text": text,
                "tier": tier,
                "model": model,
                "latency_ms": latency_ms,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cost": _cost(tier, in_tok, out_tok),
                "cached": False,
            }
            if use_cache:
                path.write_text(json.dumps(result), encoding="utf-8")
            return result

        except Exception as e:  # rate limits, overloads, network blips
            last_error = e
            msg = str(e).lower()
            temporary = any(k in msg for k in (
                "429", "rate", "quota", "503", "unavailable", "overloaded", "high demand",
                "connection", "timeout", "timed out", "reset", "temporarily"))
            time.sleep(3 * 2 ** attempt if temporary else 1)  # 3s, 6s, 12s, 24s, 48s

    raise RuntimeError(f"{tier} call failed after retries: {last_error}")