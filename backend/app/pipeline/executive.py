"""Executive summary agent: merge all findings into a decision-ready summary."""
from __future__ import annotations

import json

from ..llm import client as llm
from ..llm import prompts

_SEV_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "none": 0}


def summarize(
    contract_name: str,
    findings: list[dict],
    *,
    contract_type: str | None = None,
    template_name: str | None = None,
) -> dict:
    """findings: list of {agent, label, is_risk, severity, rationale, is_missing_clause}."""
    risks = [f for f in findings if f.get("is_risk")]
    missing = [f for f in risks if f.get("is_missing_clause")]
    weak = [f for f in risks if f.get("is_weak_clause")]
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in risks:
        sev = f.get("severity", "none")
        if sev in counts:
            counts[sev] += 1

    overall = _overall_risk(counts)

    compact = [
        {
            "agent": f["agent"],
            "clause_label": f.get("label"),
            "is_risk": f.get("is_risk"),
            "is_missing_clause": f.get("is_missing_clause", False),
            "severity": f.get("severity"),
            "rationale": f.get("rationale", ""),
        }
        for f in risks
    ]

    data = llm.complete_json(
        prompts.EXEC_SYSTEM,
        prompts.exec_prompt(contract_name, json.dumps(compact, indent=2)),
        name="executive",
    )

    summary = {
        "overview": "",
        "overall_risk": overall,
        "counts_by_severity": counts,
        "key_risks": [],
        "recommendations": [],
    }
    if isinstance(data, dict):
        summary["overview"] = str(data.get("overview", "")).strip()
        summary["overall_risk"] = data.get("overall_risk") or overall
        summary["key_risks"] = data.get("key_risks") or []
        summary["recommendations"] = data.get("recommendations") or []
    summary["counts_by_severity"] = counts
    summary["total_findings"] = len(findings)
    summary["total_risks"] = len(risks)
    summary["missing_clause_count"] = len(missing)
    summary["weak_clause_count"] = len(weak)
    if contract_type:
        summary["contract_type"] = contract_type
    if template_name:
        summary["matched_template"] = template_name
    return summary


def _overall_risk(counts: dict) -> str:
    if counts["critical"] > 0:
        return "critical"
    if counts["high"] > 0:
        return "high"
    if counts["medium"] > 0:
        return "medium"
    if counts["low"] > 0:
        return "low"
    return "low"
