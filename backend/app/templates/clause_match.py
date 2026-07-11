"""Three-band clause coverage: present (high sim) | gray (LLM) | missing (low sim)."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from ..config import settings
from ..rag import store as rag_store
from .playbook import expected_cuad_labels
from .schemas import UploadClause

CoverageOutcome = Literal["present", "weak", "missing"]


class SimBand(str, Enum):
    present = "present"  # best_sim >= HIGH
    gray = "gray"  # LOW <= best_sim < HIGH
    missing = "missing"  # best_sim < LOW


def clause_status(best_sim: float) -> SimBand:
    """Map embedding similarity to present / gray / missing band."""
    high = settings.template_missing_threshold_high
    low = settings.template_missing_threshold_low
    if best_sim >= high:
        return SimBand.present
    if best_sim < low:
        return SimBand.missing
    return SimBand.gray


def cuad_label_confirms(
    template_heading: str | None,
    upload_clauses: list[UploadClause],
) -> bool:
    """Gray-band shortcut: any upload clause carries a matching CUAD label."""
    if not settings.template_cuad_label_confirm:
        return False
    expected = {lbl.lower() for lbl in expected_cuad_labels(template_heading)}
    if not expected:
        return False
    for clause in upload_clauses:
        label = (clause.label or "").strip().lower()
        if label and label in expected:
            return True
    return False


def rag_label_confirms(
    template_text: str,
    upload_clauses: list[UploadClause],
) -> bool:
    """Low-band RAG shortcut: top CUAD hit label appears on an upload clause."""
    if not settings.template_rag_confirm_low:
        return False
    hits = rag_store.query(template_text, settings.rag_top_k)
    if not hits:
        return False
    top = hits[0]
    if top.get("score", 0) < settings.template_rag_confirm_threshold:
        return False
    expected = (top.get("label") or "").strip().lower()
    if not expected:
        return False
    return any((c.label or "").strip().lower() == expected for c in upload_clauses)
