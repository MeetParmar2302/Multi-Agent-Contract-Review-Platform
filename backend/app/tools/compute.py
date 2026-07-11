"""Deterministic computation tools.

These exist so the LLM never does arithmetic or date math in its head — the
biggest source of run-to-run drift. Every function returns a JSON-able dict.
"""
from __future__ import annotations

from datetime import datetime

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%B %d, %Y",   # February 1, 2010
    "%b %d, %Y",   # Feb 1, 2010
    "%d %B %Y",    # 1 February 2010
    "%d %b %Y",
)


def percent(part: float, whole: float) -> dict:
    """Return part/whole as a ratio and a human percentage string."""
    try:
        part = float(part)
        whole = float(whole)
    except (TypeError, ValueError):
        return {"error": "part and whole must be numbers"}
    if whole == 0:
        return {"error": "whole must be non-zero"}
    ratio = part / whole
    return {"ratio": round(ratio, 4), "percent": f"{ratio * 100:.1f}%"}


def compare(value: float, threshold: float, op: str = "gt") -> dict:
    """Compare value vs threshold. op in {gt, ge, lt, le, eq}."""
    try:
        value = float(value)
        threshold = float(threshold)
    except (TypeError, ValueError):
        return {"error": "value and threshold must be numbers"}
    ops = {
        "gt": value > threshold,
        "ge": value >= threshold,
        "lt": value < threshold,
        "le": value <= threshold,
        "eq": value == threshold,
    }
    if op not in ops:
        return {"error": f"op must be one of {list(ops)}"}
    return {"result": bool(ops[op]), "value": value, "threshold": threshold, "op": op}


def _parse_date(s: str) -> datetime | None:
    s = (s or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def date_diff(start: str, end: str) -> dict:
    """Days between two dates (end - start). Accepts common contract date formats."""
    d0 = _parse_date(start)
    d1 = _parse_date(end)
    if d0 is None or d1 is None:
        return {
            "error": "could not parse one or both dates",
            "hint": "use YYYY-MM-DD or a form like 'February 1, 2010'",
        }
    days = (d1 - d0).days
    return {"days": days, "months_approx": round(days / 30.44, 1)}
