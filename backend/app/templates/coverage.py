"""Resolve template clause coverage using three similarity bands."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .clause_match import (
    SimBand,
    clause_status,
    cuad_label_confirms,
    rag_label_confirms,
)
from .llm_confirm import adjudicate_coverage
from .schemas import UploadClause

MatchMethod = Literal[
    "embedding",
    "cuad_label",
    "rag_label",
    "llm_present",
    "llm_weak",
    "llm_absent",
    "missing",
]


@dataclass
class CoverageDecision:
    outcome: Literal["present", "weak", "missing"]
    method: MatchMethod
    reason: str | None = None


def resolve_clause_coverage(
    *,
    best_sim: float,
    template_heading: str | None,
    template_text: str,
    upload_clauses: list[UploadClause],
    best_upload_idx: int,
) -> CoverageDecision:
    """High sim → present; low sim → missing (± RAG); gray → CUAD shortcut or LLM."""
    band = clause_status(best_sim)

    if band == SimBand.present:
        return CoverageDecision(outcome="present", method="embedding")

    best_clause = (
        upload_clauses[best_upload_idx]
        if 0 <= best_upload_idx < len(upload_clauses)
        else None
    )

    if band == SimBand.gray:
        if cuad_label_confirms(template_heading, upload_clauses):
            return CoverageDecision(outcome="present", method="cuad_label")
        if best_clause is None:
            return CoverageDecision(outcome="missing", method="missing")
        llm_result = adjudicate_coverage(
            template_heading,
            template_text,
            best_clause.heading,
            best_clause.text,
            best_clause.label,
        )
        if llm_result == "present" or llm_result == "weak":
            return CoverageDecision(outcome="present", method="llm_present")
        return CoverageDecision(
            outcome="missing",
            method="llm_absent",
            reason="Gray similarity band; LLM judged topic absent.",
        )

    # Low band
    if rag_label_confirms(template_text, upload_clauses):
        return CoverageDecision(outcome="present", method="rag_label")
    if cuad_label_confirms(template_heading, upload_clauses):
        return CoverageDecision(outcome="present", method="cuad_label")

    return CoverageDecision(outcome="missing", method="missing")
