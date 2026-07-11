"""Tool dispatch runtime: validate args, execute, cache, and format observations.

Keeps the loop honest: unknown tools and bad args return an error observation
(never an exception), repeated identical calls are served from cache (saves
tokens and aids determinism), and every result is JSON-able.
"""
from __future__ import annotations

import json

from .registry import Tool


def cache_key(name: str, args: dict) -> str:
    """Stable key for a (tool, args) call — used for caching and dedupe."""
    try:
        return name + "::" + json.dumps(args, sort_keys=True, default=str)
    except Exception:
        return name + "::" + str(args)


# Backwards-compatible alias.
_cache_key = cache_key


def execute(
    tools: dict[str, Tool],
    name: str,
    args: dict,
    ctx: dict,
    cache: dict[str, dict],
) -> dict:
    """Run one tool call and return its observation dict."""
    name = (name or "").strip()
    if name not in tools:
        return {"error": f"unknown tool '{name}'", "available": list(tools)}
    if not isinstance(args, dict):
        return {"error": "args must be an object"}

    tool = tools[name]
    missing = [a for a in tool.required if args.get(a) in (None, "")]
    if missing:
        return {"error": f"missing required args: {missing}", "expected": tool.args}

    key = _cache_key(name, args)
    if key in cache:
        return {**cache[key], "cached": True}

    try:
        obs = tool.fn(args, ctx)
    except Exception as exc:  # never let a tool crash the loop
        obs = {"error": f"tool '{name}' raised: {exc}"}

    if not isinstance(obs, dict):
        obs = {"result": obs}
    cache[key] = obs
    return obs
