"""Deterministic severity grader.

The single biggest source of run-to-run drift is the model choosing a severity
label in its head. This tool moves that decision into fixed code: the agent
supplies a few grounded SIGNALS (gathered via the other tools) and the rubric
maps them to exactly one severity. Same signals -> same severity, every run.
"""
from __future__ import annotations


def _as_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in {"true", "yes", "1", "y"}
    return False


def _as_ratio(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def grade_severity(
    is_risk=True,
    walkaway=False,
    exposure_unbounded=False,
    exceeds_ratio=None,
    partial_gap=False,
    minor=False,
) -> dict:
    """Map grounded risk signals to a severity using a fixed rubric.

    Signals (booleans unless noted):
      is_risk            - is this a risk at all
      walkaway           - clause matches a stated policy WALK-AWAY trigger
      exposure_unbounded - uncapped / irreversible monetary exposure
      exceeds_ratio      - value / policy-limit (e.g. 0.467/0.25 = 1.87); None if N/A
      partial_gap        - a stated limit exceeded modestly, ambiguous wording,
                           or a partially-missing money protection
      minor              - minor deviation, small cash impact
    """
    is_risk = _as_bool(is_risk)
    walkaway = _as_bool(walkaway)
    exposure_unbounded = _as_bool(exposure_unbounded)
    partial_gap = _as_bool(partial_gap)
    minor = _as_bool(minor)
    ratio = _as_ratio(exceeds_ratio)

    if not is_risk:
        return {"severity": "none", "reason": "is_risk=false"}

    # First matching rule wins, strict order (mirrors FINANCIAL_SYSTEM rubric).
    if exposure_unbounded:
        sev, reason = "critical", "unbounded/irreversible exposure"
    elif walkaway:
        sev, reason = "high", "matches a policy walk-away trigger"
    elif ratio is not None and ratio > 2.0:
        sev, reason = "high", f"limit exceeded by >2x (ratio={ratio:.2f})"
    elif ratio is not None and ratio > 1.0:
        sev, reason = "medium", f"limit exceeded within 2x (ratio={ratio:.2f})"
    elif partial_gap:
        sev, reason = "medium", "modest deviation / ambiguous / partial gap"
    elif minor:
        sev, reason = "low", "minor deviation, small cash impact"
    else:
        sev, reason = "medium", "risk present but unspecified magnitude"

    return {"severity": sev, "reason": reason}


def grade_legal_severity(
    is_risk=True,
    walkaway=False,
    irreversible=False,
    material_breach=False,
    exceeds_ratio=None,
    partial_gap=False,
    minor=False,
) -> dict:
    """Map grounded legal risk signals to a severity using a fixed rubric.

    Signals (booleans unless noted):
      is_risk           - is this a legal risk at all
      walkaway          - clause matches a stated policy WALK-AWAY trigger
      irreversible      - severe irreversible legal exposure (uncapped liability,
                          vendor owns bespoke IP, broad covenant not to sue)
      material_breach   - clear conflict with a stated policy rule
      exceeds_ratio     - clause value / policy limit when a numeric limit applies
      partial_gap       - ambiguous wording or partially-missing legal protection
      minor             - minor deviation with limited legal impact
    """
    is_risk = _as_bool(is_risk)
    walkaway = _as_bool(walkaway)
    irreversible = _as_bool(irreversible)
    material_breach = _as_bool(material_breach)
    partial_gap = _as_bool(partial_gap)
    minor = _as_bool(minor)
    ratio = _as_ratio(exceeds_ratio)

    if not is_risk:
        return {"severity": "none", "reason": "is_risk=false"}

    # First matching rule wins, strict order (mirrors LEGAL_SYSTEM rubric).
    if irreversible:
        sev, reason = "critical", "severe irreversible legal exposure"
    elif walkaway:
        sev, reason = "high", "matches a policy walk-away trigger"
    elif material_breach:
        sev, reason = "high", "clear conflict with stated policy rule"
    elif ratio is not None and ratio > 2.0:
        sev, reason = "high", f"stated limit exceeded by >2x (ratio={ratio:.2f})"
    elif ratio is not None and ratio > 1.0:
        sev, reason = "medium", f"stated limit exceeded within 2x (ratio={ratio:.2f})"
    elif partial_gap:
        sev, reason = "medium", "ambiguous wording / partial legal protection gap"
    elif minor:
        sev, reason = "low", "minor deviation, limited legal impact"
    else:
        sev, reason = "medium", "legal risk present but unspecified magnitude"

    return {"severity": sev, "reason": reason}
