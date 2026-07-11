"""Clause-extraction agent: assign one of the 41 CUAD labels to each clause.

Procedure:
1. RAG search the clause against the CUAD store; take top-k (default 5).
2. ALWAYS send those top-k candidate labels + their example text + the clause to
   the LLM. The LLM is asked to either pick the best of the k candidate labels,
   or — if none of them fit — assign the correct label from the full taxonomy
   (or "Unclassified" if it genuinely matches none) -> method "rag+llm".
   This is strictly better than the old behaviour, which threw the retrieved
   candidates away whenever top-1 was below threshold: even a weak retrieval set
   carries useful signal, and the LLM is the one deciding whether to trust it.
3. If no candidates are retrieved at all, fall back to direct classification
   against the full taxonomy -> method "llm-direct".
4. With no LLM available, use the RAG top-1 gated by the threshold.
"""
from __future__ import annotations

from ..config import settings
from ..core.labels import LABEL_NAMES, UNCLASSIFIED
from ..llm import client as llm
from ..llm import prompts
from ..llm.client import LLMError
from ..rag import store

_VALID = {n.lower(): n for n in LABEL_NAMES}
_VALID[UNCLASSIFIED.lower()] = UNCLASSIFIED


def _normalise_label(label: str | None) -> str:
    if not label:
        return UNCLASSIFIED
    return _VALID.get(label.strip().lower(), UNCLASSIFIED)


def _rag_only(candidates: list[dict], top_score: float) -> dict:
    """Pure-retrieval classification: top-1 gated by the confidence threshold,
    else Unclassified. Used when no LLM is configured or an LLM call fails."""
    if candidates and top_score >= settings.rag_confidence_threshold:
        label = _normalise_label(candidates[0]["label"])
    else:
        label = UNCLASSIFIED
    return {
        "label": label,
        "confidence": round(top_score, 3),
        "method": "rag-only",
        "candidates": candidates,
    }


def classify(clause_text: str) -> dict:
    """Return {label, confidence, method, candidates}."""
    candidates = store.query(clause_text, settings.rag_top_k)
    top_score = candidates[0]["score"] if candidates else 0.0

    if not llm.available():
        return _rag_only(candidates, top_score)

    # Always let the LLM adjudicate the retrieved candidates (pick the best, or
    # override with a better taxonomy label / Unclassified if none fit). Only
    # when retrieval returns nothing do we classify directly. If the LLM is
    # unreachable mid-run, degrade to retrieval-only instead of failing the run.
    try:
        if candidates:
            data = llm.complete_json(
                prompts.CLASSIFY_SYSTEM,
                prompts.classify_with_candidates_prompt(clause_text, candidates),
                name="classify-rag",
                temperature=settings.policy_analysis_temperature,
                seed=settings.policy_analysis_seed,
            )
            method = "rag+llm"
        else:
            data = llm.complete_json(
                prompts.CLASSIFY_SYSTEM,
                prompts.classify_direct_prompt(clause_text),
                name="classify-direct",
                temperature=settings.policy_analysis_temperature,
                seed=settings.policy_analysis_seed,
            )
            method = "llm-direct"
    except LLMError:
        return _rag_only(candidates, top_score)

    label = UNCLASSIFIED
    confidence = round(top_score, 3)
    if isinstance(data, dict):
        label = _normalise_label(data.get("label"))
        try:
            confidence = round(float(data.get("confidence", top_score)), 3)
        except Exception:
            confidence = round(top_score, 3)

    return {
        "label": label,
        "confidence": confidence,
        "method": method,
        "candidates": candidates,
    }
