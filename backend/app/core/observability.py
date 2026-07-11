"""Langfuse wiring.

A single optional Langfuse client plus a context variable holding the active
trace, so any LLM call made deep in the pipeline is automatically recorded as a
generation under the right trace without threading the trace object through
every function. When Langfuse keys are absent, every helper is a no-op.
"""
from __future__ import annotations

import contextvars
from typing import Any

from ..config import get_settings

_langfuse = None
_langfuse_fp_cache = ""


def _langfuse_fingerprint(cfg) -> str:
    return f"{cfg.langfuse_host}|{cfg.langfuse_public_key}|{cfg.langfuse_secret_key}"


def _get_langfuse():
    """Lazy client — re-created when .env keys/host change (after cache_clear)."""
    global _langfuse, _langfuse_fp_cache
    cfg = get_settings()
    if not cfg.langfuse_enabled:
        _langfuse = None
        _langfuse_fp_cache = ""
        return None
    fp = _langfuse_fingerprint(cfg)
    if _langfuse is not None and fp == _langfuse_fp_cache:
        return _langfuse
    try:
        from langfuse import Langfuse

        _langfuse = Langfuse(
            public_key=cfg.langfuse_public_key,
            secret_key=cfg.langfuse_secret_key,
            host=cfg.langfuse_host,
        )
        _langfuse_fp_cache = fp
    except Exception:  # pragma: no cover - langfuse is best-effort
        _langfuse = None
        _langfuse_fp_cache = ""
    return _langfuse

# The active trace for the current async task / request.
_current_trace: contextvars.ContextVar[Any | None] = contextvars.ContextVar(
    "current_trace", default=None
)


def langfuse_client():
    return _get_langfuse()


def start_trace(name: str, **kwargs) -> Any | None:
    client = _get_langfuse()
    if client is None:
        return None
    try:
        trace = client.trace(name=name, **kwargs)
        _current_trace.set(trace)
        return trace
    except Exception:
        return None


def current_trace() -> Any | None:
    return _current_trace.get()


def log_generation(
    name: str,
    model: str,
    prompt: str,
    output: str,
    metadata: dict | None = None,
) -> None:
    trace = _current_trace.get()
    if trace is None:
        return
    try:
        gen = trace.generation(
            name=name,
            model=model,
            input=prompt,
            metadata=metadata or {},
        )
        gen.end(output=output)
    except Exception:
        pass


def log_span(name: str, metadata: dict | None = None, output: Any | None = None) -> None:
    trace = _current_trace.get()
    if trace is None:
        return
    try:
        span = trace.span(name=name, metadata=metadata or {})
        span.end(output=output)
    except Exception:
        pass


def flush() -> None:
    client = _get_langfuse()
    if client is not None:
        try:
            client.flush()
        except Exception:
            pass


def _num(v) -> float:
    try:
        return float(v) if v is not None else 0.0
    except Exception:
        return 0.0


def _short(v, limit: int = 4000) -> str:
    """Stringify a value (dict/list become JSON) and truncate for the UI."""
    if v is None:
        return ""
    if not isinstance(v, str):
        try:
            import json

            v = json.dumps(v, ensure_ascii=False, default=str)
        except Exception:
            v = str(v)
    return v if len(v) <= limit else v[:limit] + "…"


def fetch_dashboard(limit_traces: int = 30, limit_obs: int = 200) -> dict:
    """Pull traces + observations from the Langfuse API and compute dashboard
    metrics, so the tool can render its own dashboard (Langfuse Cloud cannot be
    embedded in an iframe)."""
    client = _get_langfuse()
    if client is None:
        return {"error": "Langfuse not configured", "traces": [], "stats": {}}
    try:
        tres = client.fetch_traces(limit=limit_traces)
        traces = [
            {
                "id": t.id,
                "name": t.name,
                "timestamp": str(getattr(t, "timestamp", "")),
                "observations": len(getattr(t, "observations", []) or []),
                "latency": getattr(t, "latency", None),
                "total_cost": getattr(t, "total_cost", None) or getattr(t, "totalCost", None),
            }
            for t in tres.data
        ]

        # Langfuse caps page size at 100 — paginate up to limit_obs.
        observations = []
        page = 1
        while len(observations) < limit_obs:
            batch = client.fetch_observations(limit=100, page=page)
            if not batch.data:
                break
            observations.extend(batch.data)
            if len(batch.data) < 100:
                break
            page += 1

        by_type: dict[str, int] = {}
        by_name: dict[str, int] = {}
        by_model: dict[str, int] = {}
        tok_in = tok_out = tok_total = 0.0
        cost = 0.0
        latencies: list[float] = []
        errors = warnings = 0
        for o in observations:
            lvl = str(getattr(o, "level", "") or "DEFAULT").upper()
            if lvl == "ERROR":
                errors += 1
            elif lvl == "WARNING":
                warnings += 1
            otype = str(getattr(o, "type", "") or "OTHER")
            by_type[otype] = by_type.get(otype, 0) + 1
            oname = getattr(o, "name", None) or "(unnamed)"
            by_name[oname] = by_name.get(oname, 0) + 1
            model = getattr(o, "model", None)
            if model:
                by_model[model] = by_model.get(model, 0) + 1
            usage = getattr(o, "usage", None)
            if usage is not None:
                tok_in += _num(getattr(usage, "input", None))
                tok_out += _num(getattr(usage, "output", None))
                tok_total += _num(getattr(usage, "total", None))
            cost += _num(getattr(o, "calculated_total_cost", None) or getattr(o, "total_cost", None))
            lat = getattr(o, "latency", None)
            if lat:
                latencies.append(_num(lat))

        stats = {
            "total_traces": len(traces),
            "total_observations": len(observations),
            "by_type": by_type,
            "by_name": dict(sorted(by_name.items(), key=lambda kv: -kv[1])),
            "by_model": by_model,
            "tokens": {"input": int(tok_in), "output": int(tok_out), "total": int(tok_total)},
            "total_cost": round(cost, 6),
            "avg_observation_latency": round(sum(latencies) / len(latencies), 3) if latencies else 0,
            "errors": errors,
            "warnings": warnings,
        }
        return {"error": None, "traces": traces, "stats": stats}
    except Exception as e:
        return {"error": str(e), "traces": [], "stats": {}}


def fetch_trace_observations(trace_id: str) -> dict:
    """Observations for a single trace (drill-down)."""
    client = _get_langfuse()
    if client is None:
        return {"error": "Langfuse not configured", "observations": []}
    try:
        # Langfuse caps page size (~50–100); paginate so drill-down matches trace counts.
        observations_raw: list[Any] = []
        page = 1
        while True:
            batch = client.fetch_observations(trace_id=trace_id, limit=100, page=page)
            if not batch.data:
                break
            observations_raw.extend(batch.data)
            if len(batch.data) < 100:
                break
            page += 1

        obs = []
        for o in sorted(observations_raw, key=lambda x: str(getattr(x, "start_time", ""))):
            usage = getattr(o, "usage", None)
            obs.append(
                {
                    "id": o.id,
                    "name": getattr(o, "name", None),
                    "type": str(getattr(o, "type", "") or ""),
                    "model": getattr(o, "model", None),
                    "latency": getattr(o, "latency", None),
                    "level": getattr(o, "level", None),
                    "start_time": str(getattr(o, "start_time", "")),
                    "total_tokens": _num(getattr(usage, "total", None)) if usage else 0,
                    "input_tokens": _num(getattr(usage, "input", None)) if usage else 0,
                    "output_tokens": _num(getattr(usage, "output", None)) if usage else 0,
                    "input": _short(getattr(o, "input", None)),
                    "output": _short(getattr(o, "output", None)),
                    "metadata": _short(getattr(o, "metadata", None), 2000),
                }
            )
        return {"error": None, "observations": obs}
    except Exception as e:
        return {"error": str(e), "observations": []}
