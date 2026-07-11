"""Retrieval / grounding tools.

search_cuad  — pull similar labelled CUAD examples from the vector store.
search_policy — return the lines of the supplied policy block that mention the
                query terms (so the agent re-reads the real policy, not memory).
"""
from __future__ import annotations

import re

from ..rag import store


def search_cuad(query: str, k: int = 3) -> dict:
    """Top-k similar labelled CUAD clauses for context."""
    if not (query or "").strip():
        return {"error": "query must be non-empty"}
    try:
        k = max(1, min(int(k), 5))
    except (TypeError, ValueError):
        k = 3
    try:
        hits = store.query(query, k)
    except Exception as exc:  # vector store unavailable
        return {"error": f"cuad search failed: {exc}"}
    return {
        "matches": [
            {
                "label": h.get("label"),
                "score": round(float(h.get("score", 0.0)), 3),
                "excerpt": (h.get("text") or "")[:240],
            }
            for h in hits
        ]
    }


def search_policy(query: str, policy_text: str) -> dict:
    """Return policy lines/sentences that mention any of the query terms."""
    text = (policy_text or "").strip()
    if not text:
        return {"matches": [], "note": "no policy text supplied"}
    terms = [t for t in re.split(r"[^a-zA-Z0-9%]+", (query or "").lower()) if len(t) > 2]
    if not terms:
        return {"matches": [], "note": "query had no usable terms"}
    # Split on newlines and sentence-ish boundaries.
    chunks = re.split(r"(?<=[.;:])\s+|\n+", text)
    matches = []
    for ch in chunks:
        low = ch.lower()
        if any(t in low for t in terms):
            matches.append(ch.strip()[:300])
        if len(matches) >= 6:
            break
    return {"matches": matches, "matched_terms": terms}
