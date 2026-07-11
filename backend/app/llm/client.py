"""Unified LLM client with automatic failover across OpenAI-compatible, Ollama, Groq, and Gemini.

- `OPENAI_API_KEY` + `OPENAI_BASE_URL` for corporate/Azure OpenAI-compatible gateways.
- Set `OLLAMA=true` or `OLLAMA_FAST=true` for local Ollama.
- `LLM_PRIMARY` selects which configured provider is tried first; others are fallbacks
  only when the primary is not configured.
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator

import httpx

# Retry transient connectivity failures (DNS blips, dropped corporate VPN,
# gateway 5xx / 429) before giving up, so a momentary network hiccup does not
# wipe out an agent's findings.
_OPENAI_MAX_ATTEMPTS = 4
_OPENAI_BACKOFF_SECONDS = 0.6
_RETRYABLE_HTTPX = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.RemoteProtocolError,
)

from ..config import get_settings
from ..core import observability as obs


def _cfg():
    return get_settings()

# ---- Lazy provider singletons -------------------------------------------------

_groq_client = None
_gemini_ready = False
_groq_key_loaded = ""


def _get_groq():
    global _groq_client, _groq_key_loaded
    key = _cfg().groq_api_key
    if not key:
        _groq_client = None
        _groq_key_loaded = ""
        return None
    if _groq_client is None or _groq_key_loaded != key:
        from groq import Groq

        _groq_client = Groq(api_key=key)
        _groq_key_loaded = key
    return _groq_client


def _ensure_gemini() -> bool:
    global _gemini_ready
    if not _cfg().gemini_api_key:
        return False
    if not _gemini_ready:
        import google.generativeai as genai

        genai.configure(api_key=_cfg().gemini_api_key)
        _gemini_ready = True
    return True


# ---- JSON helpers -------------------------------------------------------------

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def extract_json(text: str) -> dict | list | None:
    """Best-effort extraction of a JSON object/array from model output."""
    if not text:
        return None
    candidates: list[str] = []
    m = _FENCE_RE.search(text)
    if m:
        candidates.append(m.group(1))
    candidates.append(text)
    for opener, closer in (("{", "}"), ("[", "]")):
        i, j = text.find(opener), text.rfind(closer)
        if i != -1 and j != -1 and j > i:
            candidates.append(text[i : j + 1])
    for c in candidates:
        try:
            return json.loads(c)
        except Exception:
            continue
    return None


# ---- Provider calls -----------------------------------------------------------


class LLMError(RuntimeError):
    pass


class TransientLLMError(LLMError):
    """A retryable failure (network/DNS drop, gateway 5xx/429)."""


def _openai_chat_url() -> str:
    """Accept base URL (…/v1) or a full …/chat/completions URL from a curl command."""
    base = (_cfg().openai_base_url or "").strip().rstrip("/")
    if not base:
        raise LLMError("openai base URL not configured")
    if "chat/completions" in base:
        return base
    return f"{base}/chat/completions"


def _openai_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if _cfg().openai_api_key:
        headers["Authorization"] = f"Bearer {_cfg().openai_api_key}"
    return headers


def _openai_body_variants(
    system: str,
    prompt: str,
    json_mode: bool,
    temperature: float,
    *,
    stream: bool = False,
    seed: int | None = None,
) -> list[dict]:
    """Build request bodies — gpt-5.x gateways often reject max_tokens / want max_completion_tokens."""
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
    base: dict = {"model": _cfg().openai_model, "messages": messages}
    if stream:
        base["stream"] = True

    variants: list[dict] = []
    variants.append({**base, "temperature": temperature})
    variants.append({**base, "temperature": temperature, "max_tokens": 4096})
    variants.append({**base, "temperature": temperature, "max_completion_tokens": 4096})
    variants.append({**base, "max_completion_tokens": 4096})

    if json_mode:
        with_json = [{**v, "response_format": {"type": "json_object"}} for v in variants]
        variants = with_json + variants

    seen: set[str] = set()
    out: list[dict] = []
    for v in variants:
        key = json.dumps(v, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(v)
    if seed is not None:
        out = [{**v, "seed": seed} for v in out]
    return out


def _openai_post(body: dict) -> dict:
    try:
        with httpx.Client(timeout=600) as client:
            resp = client.post(_openai_chat_url(), headers=_openai_headers(), json=body)
    except _RETRYABLE_HTTPX as e:
        raise TransientLLMError(f"connection error: {e}") from e
    if resp.is_error:
        detail = resp.text[:500]
        # 429 (rate limit) and 5xx (gateway/server) are worth retrying.
        if resp.status_code == 429 or resp.status_code >= 500:
            raise TransientLLMError(f"HTTP {resp.status_code}: {detail}")
        raise LLMError(f"HTTP {resp.status_code}: {detail}")
    return resp.json()


def _openai_complete(
    system: str,
    prompt: str,
    json_mode: bool,
    temperature: float,
    *,
    seed: int | None = None,
) -> str:
    if not _cfg().openai_configured:
        raise LLMError("openai not configured")
    errors: list[str] = []
    for body in _openai_body_variants(
        system, prompt, json_mode, temperature, seed=seed
    ):
        for attempt in range(_OPENAI_MAX_ATTEMPTS):
            try:
                data = _openai_post(body)
                return (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
            except TransientLLMError as e:
                # Network/DNS blip or gateway 5xx/429 — back off and retry the
                # same request. A transient failure affects every body variant,
                # so once retries are exhausted we stop rather than churning.
                errors.append(str(e))
                if attempt + 1 < _OPENAI_MAX_ATTEMPTS:
                    time.sleep(_OPENAI_BACKOFF_SECONDS * (2 ** attempt))
                    continue
                raise LLMError(
                    "openai unreachable after retries: " + " | ".join(errors[-3:])
                )
            except LLMError as e:
                # Request-shape rejection (e.g. unsupported param) — try the next variant.
                errors.append(str(e))
                break
    raise LLMError("openai request failed: " + " | ".join(errors[-3:]))


def _openai_stream(system: str, prompt: str, temperature: float) -> Iterator[str]:
    errors: list[str] = []
    for body in _openai_body_variants(system, prompt, json_mode=False, temperature=temperature, stream=True):
        try:
            with httpx.Client(timeout=600) as client:
                with client.stream(
                    "POST", _openai_chat_url(), headers=_openai_headers(), json=body
                ) as resp:
                    if resp.is_error:
                        errors.append(f"HTTP {resp.status_code}: {resp.read().decode()[:300]}")
                        continue
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            return
                        try:
                            obj = json.loads(payload)
                        except Exception:
                            continue
                        delta = (obj.get("choices") or [{}])[0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    return
        except Exception as e:
            errors.append(str(e))
            continue
    raise LLMError("openai stream failed: " + " | ".join(errors[-3:]))


def _groq_complete(system: str, prompt: str, json_mode: bool, temperature: float) -> str:
    client = _get_groq()
    if client is None:
        raise LLMError("groq not configured")
    kwargs: dict = {
        "model": _cfg().groq_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": 4096,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


def _gemini_complete(system: str, prompt: str, json_mode: bool, temperature: float) -> str:
    if not _ensure_gemini():
        raise LLMError("gemini not configured")
    import google.generativeai as genai

    gen_config: dict = {"temperature": temperature, "max_output_tokens": 4096}
    if json_mode:
        gen_config["response_mime_type"] = "application/json"
    model = genai.GenerativeModel(
        _cfg().gemini_model,
        system_instruction=system,
        generation_config=gen_config,
    )
    resp = model.generate_content(prompt)
    return resp.text or ""


def _groq_stream(system: str, prompt: str, temperature: float) -> Iterator[str]:
    client = _get_groq()
    if client is None:
        raise LLMError("groq not configured")
    stream = client.chat.completions.create(
        model=_cfg().groq_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        max_tokens=4096,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def _ollama_complete(system: str, prompt: str, json_mode: bool, temperature: float) -> str:
    if not _cfg().ollama_configured:
        raise LLMError("ollama not configured")
    body: dict = {
        "model": _cfg().effective_ollama_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": temperature, "num_predict": 4096},
    }
    if json_mode:
        body["format"] = "json"
    url = _cfg().ollama_host.rstrip("/") + "/api/chat"
    with httpx.Client(timeout=600) as client:
        resp = client.post(url, json=body)
        resp.raise_for_status()
        data = resp.json()
    return (data.get("message") or {}).get("content", "") or ""


def _ollama_stream(system: str, prompt: str, temperature: float) -> Iterator[str]:
    if not _cfg().ollama_configured:
        raise LLMError("ollama not configured")
    body = {
        "model": _cfg().effective_ollama_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "stream": True,
        "options": {"temperature": temperature, "num_predict": 4096},
    }
    url = _cfg().ollama_host.rstrip("/") + "/api/chat"
    with httpx.Client(timeout=600) as client:
        with client.stream("POST", url, json=body) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                chunk = (obj.get("message") or {}).get("content")
                if chunk:
                    yield chunk
                if obj.get("done"):
                    break


def _gemini_stream(system: str, prompt: str, temperature: float) -> Iterator[str]:
    if not _ensure_gemini():
        raise LLMError("gemini not configured")
    import google.generativeai as genai

    model = genai.GenerativeModel(
        _cfg().gemini_model,
        system_instruction=system,
        generation_config={"temperature": temperature, "max_output_tokens": 4096},
    )
    for chunk in model.generate_content(prompt, stream=True):
        if getattr(chunk, "text", None):
            yield chunk.text


# ---- Public API ---------------------------------------------------------------


_ALL_PROVIDERS = ("openai", "ollama", "groq", "gemini")


def _configured(provider: str) -> bool:
    cfg = _cfg()
    if provider == "openai":
        return cfg.openai_configured
    if provider == "ollama":
        return cfg.ollama_configured
    if provider == "groq":
        return bool((cfg.groq_api_key or "").strip())
    if provider == "gemini":
        return bool((cfg.gemini_api_key or "").strip())
    return False


def _provider_order() -> list[str]:
    """Use only the primary provider when configured (no silent Groq/Ollama fallback)."""
    cfg = _cfg()
    primary = cfg.llm_primary if cfg.llm_primary in _ALL_PROVIDERS else "openai"
    if _configured(primary):
        return [primary]
    return [p for p in _ALL_PROVIDERS if _configured(p)]


def available() -> bool:
    return len(_provider_order()) > 0


def active_provider() -> str:
    order = _provider_order()
    return order[0] if order else "stub"


def complete(
    system: str,
    prompt: str,
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
    name: str = "llm",
    seed: int | None = None,
) -> str:
    """Run a completion with failover. Returns raw text."""
    if not available():
        out = _stub(system, prompt, json_mode)
        obs.log_generation(name + ":stub", "stub", prompt, out)
        return out

    errors: list[str] = []
    for provider in _provider_order():
        try:
            if provider == "openai":
                out = _openai_complete(
                    system, prompt, json_mode, temperature, seed=seed
                )
                model = _cfg().openai_model
            elif provider == "ollama":
                out = _ollama_complete(system, prompt, json_mode, temperature)
                model = _cfg().effective_ollama_model
            elif provider == "groq":
                out = _groq_complete(system, prompt, json_mode, temperature)
                model = _cfg().groq_model
            else:
                out = _gemini_complete(system, prompt, json_mode, temperature)
                model = _cfg().gemini_model
            obs.log_generation(f"{name}:{provider}", model, prompt, out)
            return out
        except Exception as e:
            errors.append(f"{provider}: {e}")
            continue
    raise LLMError("all providers failed: " + " | ".join(errors))


def complete_json(
    system: str,
    prompt: str,
    *,
    temperature: float = 0.1,
    name: str = "llm-json",
    seed: int | None = None,
) -> dict | list | None:
    raw = complete(
        system, prompt, json_mode=True, temperature=temperature, name=name, seed=seed
    )
    return extract_json(raw)


def stream(system: str, prompt: str, *, temperature: float = 0.3) -> Iterator[str]:
    """Stream text chunks with failover between providers."""
    if not available():
        yield _stub(system, prompt, json_mode=False)
        return
    last_err: Exception | None = None
    _streamers = {
        "openai": _openai_stream,
        "ollama": _ollama_stream,
        "groq": _groq_stream,
        "gemini": _gemini_stream,
    }
    for provider in _provider_order():
        try:
            gen = _streamers[provider]
            produced = False
            for chunk in gen(system, prompt, temperature):
                produced = True
                yield chunk
            if produced:
                return
        except Exception as e:
            last_err = e
            continue
    if last_err is not None:
        raise LLMError(f"streaming failed: {last_err}")


# ---- Stub mode ----------------------------------------------------------------


def _stub(system: str, prompt: str, json_mode: bool) -> str:
    """Deterministic fallback so the app is runnable without provider keys."""
    if not json_mode:
        return (
            "[LLM stub] No LLM provider is configured. Set OPENAI_API_KEY + OPENAI_BASE_URL, "
            "GROQ_API_KEY, GEMINI_API_KEY, or enable Ollama in backend/.env."
        )
    low = prompt.lower()
    if "pick the correct label" in low or "assign" in low and "label" in low:
        return json.dumps({"label": "Unclassified", "confidence": 0.0, "reasoning": "stub"})
    if "is_risk" in low or "severity" in low:
        return json.dumps(
            {
                "is_risk": False,
                "severity": "none",
                "rationale": "Stub mode: no LLM configured.",
                "policy_reference": None,
                "recommendation": None,
            }
        )
    if "executive summary" in low:
        return json.dumps(
            {
                "overview": "Stub mode: configure an LLM provider for a real summary.",
                "overall_risk": "unknown",
                "key_risks": [],
                "recommendations": [],
            }
        )
    return json.dumps({"result": "stub"})
