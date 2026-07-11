"""Compliance-inspection tools.

Deterministic helpers for covenant duration, notice windows, required
obligations, and compliance-specific severity grading — so the agent never
guesses limits or severity in its head.
"""
from __future__ import annotations

import re

from .policy import extract_thresholds

_MONTHS = re.compile(r"(\d+(?:\.\d+)?)\s*(?:[\s-]*months?|mo\.?)\b", re.I)
_DAYS = re.compile(r"(\d+)\s*(?:calendar\s+|business\s+)?days?", re.I)
_YEARS = re.compile(r"(\d+(?:\.\d+)?)\s*(?:[\s-]*years?|yr\.?)\b", re.I)
_GEO_WIDE = re.compile(
    r"\b(worldwide|global|throughout the world|any jurisdiction|any country|"
    r"anywhere in the world)\b",
    re.I,
)
_AUDIT = re.compile(r"\b(audit|inspect(?:ion)?|examin(?:e|ation))\b", re.I)
_FORBIDDEN = re.compile(
    r"\b(prohibit(?:ed|s)?|must not|shall not|forbidden|not permitted|"
    r"walk[\s-]?away|reject|unacceptable)\b",
    re.I)


def extract_compliance_limits(policy_text: str) -> dict:
    """Return numeric limits (days, months, percents) from the compliance policy."""
    base = extract_thresholds(policy_text)
    base["note"] = "limits extracted verbatim from the compliance policy block"
    return base


def get_policy_field(policy_text: str, field_label: str) -> dict:
    """Return the policy line(s) for a named Policy Portal field label."""
    text = (policy_text or "").strip()
    label = (field_label or "").strip()
    if not text:
        return {"lines": [], "note": "no policy text supplied"}
    if not label:
        return {"lines": [], "note": "field_label must be non-empty"}

    needle = label.lower()
    matches: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("-"):
            continue
        # Lines look like: - Non-Compete / Exclusivity [General]: ...
        body = stripped[1:].strip()
        field_part = body.split("[", 1)[0].strip().lower()
        if field_part == needle or needle in field_part:
            matches.append(stripped[:400])
    if matches:
        return {"lines": matches, "field_label": field_label, "found": True}
    return {
        "lines": [],
        "field_label": field_label,
        "found": False,
        "note": "no policy line matched this field label — treat as policy silent",
    }


def parse_clause_durations(clause_text: str) -> dict:
    """Extract duration and scope signals from clause text."""
    text = clause_text or ""
    if not text.strip():
        return {"note": "empty clause text"}

    def _nums(pattern: re.Pattern[str]) -> list[float]:
        out: list[float] = []
        for m in pattern.findall(text):
            try:
                v = float(m)
            except ValueError:
                continue
            if v not in out:
                out.append(v)
        return out

    months = _nums(_MONTHS)
    days = _nums(_DAYS)
    years = _nums(_YEARS)
    months_total = sum(months) + sum(years) * 12.0

    scope = "unknown"
    if _GEO_WIDE.search(text):
        scope = "worldwide"
    elif re.search(r"\b(limited to|within|confined to|in the (?:state|country|territory))\b", text, re.I):
        scope = "limited"

    return {
        "months": months,
        "days": days,
        "years": years,
        "months_total": round(months_total, 2) if months_total else None,
        "max_days": max(days) if days else None,
        "scope": scope,
        "mentions_audit": bool(_AUDIT.search(text)),
        "note": "durations parsed verbatim from clause text",
    }


def check_keywords(clause_text: str, keywords: list[str] | str) -> dict:
    """Check whether required terms appear in the clause (missing-obligation helper)."""
    text = (clause_text or "").lower()
    if isinstance(keywords, str):
        raw = [k.strip() for k in keywords.split(",") if k.strip()]
    else:
        raw = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    if not raw:
        return {"error": "keywords must be a non-empty list or comma-separated string"}
    found = [k for k in raw if k.lower() in text]
    missing = [k for k in raw if k.lower() not in text]
    return {
        "found": found,
        "missing": missing,
        "all_present": len(missing) == 0,
        "checked": raw,
    }


def policy_has_forbidden(policy_text: str) -> dict:
    """Detect walk-away / prohibited language in the applicable policy block."""
    text = policy_text or ""
    hits = _FORBIDDEN.findall(text)
    return {
        "has_forbidden_language": bool(hits),
        "matches": list(dict.fromkeys(hits))[:8],
    }


def grade_compliance_severity(
    is_risk=True,
    regulatory_breach=False,
    prohibited_transfer=False,
    sanctions_gap=False,
    walkaway=False,
    far_beyond_limit=False,
    exceeds_ratio=None,
    partial_gap=False,
    minor=False,
) -> dict:
    """Map grounded compliance signals to a severity using a fixed rubric."""
    def _bool(v) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return v != 0
        if isinstance(v, str):
            return v.strip().lower() in {"true", "yes", "1", "y"}
        return False

    def _ratio(v) -> float | None:
        if v is None or v == "":
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    is_risk = _bool(is_risk)
    regulatory_breach = _bool(regulatory_breach)
    prohibited_transfer = _bool(prohibited_transfer)
    sanctions_gap = _bool(sanctions_gap)
    walkaway = _bool(walkaway)
    far_beyond_limit = _bool(far_beyond_limit)
    partial_gap = _bool(partial_gap)
    minor = _bool(minor)
    ratio = _ratio(exceeds_ratio)

    if not is_risk:
        return {"severity": "none", "reason": "is_risk=false"}

    if regulatory_breach or prohibited_transfer or sanctions_gap:
        sev, reason = "critical", "material regulatory / transfer / sanctions gap"
    elif walkaway or far_beyond_limit:
        sev, reason = "high", "walk-away trigger or covenant far beyond policy limits"
    elif ratio is not None and ratio > 2.0:
        sev, reason = "high", f"limit exceeded by >2x (ratio={ratio:.2f})"
    elif ratio is not None and ratio > 1.0:
        sev, reason = "medium", f"limit exceeded within 2x (ratio={ratio:.2f})"
    elif partial_gap:
        sev, reason = "medium", "partial breach / ambiguous / threshold missed"
    elif minor:
        sev, reason = "low", "minor deviation worth flagging"
    else:
        sev, reason = "medium", "risk present but unspecified magnitude"

    return {"severity": sev, "reason": reason}
