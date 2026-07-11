"""Policy-inspection tools.

extract_thresholds — pull the concrete numeric limits the policy text states
(percentages, day/month windows, multipliers) so the agent compares against
REAL numbers from the policy rather than guessing the limit.
"""
from __future__ import annotations

import re

_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_DAYS = re.compile(r"(\d+)\s*(?:calendar\s+|business\s+)?days?", re.I)
_MONTHS = re.compile(r"(\d+)[\s-]*month", re.I)
_MULT = re.compile(r"(\d+(?:\.\d+)?)\s*[xX]\b")


def extract_thresholds(policy_text: str) -> dict:
    """Return the numeric limits found in the supplied policy block."""
    text = policy_text or ""
    if not text.strip():
        return {"percents": [], "days": [], "months": [], "multipliers": [],
                "note": "no policy text supplied"}

    def _nums(matches: list[str]) -> list[float]:
        out: list[float] = []
        for m in matches:
            try:
                v = float(m)
            except ValueError:
                continue
            if v not in out:
                out.append(v)
        return out

    return {
        "percents": _nums(_PCT.findall(text)),
        "days": _nums(_DAYS.findall(text)),
        "months": _nums(_MONTHS.findall(text)),
        "multipliers": _nums(_MULT.findall(text)),
        "note": "limits extracted verbatim from the financial policy block",
    }
