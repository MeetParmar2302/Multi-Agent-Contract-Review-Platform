"""LLM reranking for contract-type suggestion after embedding shortlist."""

from __future__ import annotations

from dataclasses import dataclass

from ..config import settings
from ..core.contract_types import CONTRACT_TYPES
from ..llm import client as llm
from ..llm import prompts
from .schemas import TemplateCandidate, UploadClause

_TYPE_HINTS: dict[str, str] = {
    "NDA": "One-way or mutual confidentiality; no ongoing services or payment schedule.",
    "MSA": "Master framework for ongoing services; often references SOWs and general terms.",
    "SaaS Agreement": "Cloud software subscription, access/SLA, data processing, uptime.",
    "Employment Agreement": "Employee hire, compensation, duties, termination of employment.",
    "Service Agreement": "Statement of work or project-based professional services delivery.",
    "Lease Agreement": "Real property rental, premises, rent, landlord/tenant obligations.",
    "License Agreement": "IP/software license grant, restrictions, royalties or license fees.",
    "Vendor Agreement": "Purchase/supply of goods or vendor deliverables to the buyer.",
    "Sponsorship Agreement": "Event/brand sponsorship fees, exclusivity, marks, and promotional rights.",
}


def build_upload_excerpt(
    upload_clauses: list[UploadClause],
    *,
    max_chars: int = 3500,
    max_clauses: int = 12,
) -> str:
    parts: list[str] = []
    total = 0
    for clause in upload_clauses[:max_clauses]:
        text = (clause.text or "").strip()
        if not text:
            continue
        heading = (clause.heading or "").strip()
        block = f"{heading}\n{text}" if heading else text
        if total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining > 80:
                parts.append(block[:remaining] + "…")
            break
        parts.append(block)
        total += len(block) + 2
    return "\n\n---\n\n".join(parts)


@dataclass
class TypeRerankResult:
    contract_type: str
    confidence: float
    reason: str


def rerank_contract_type(
    *,
    upload_clauses: list[UploadClause],
    candidates: list[TemplateCandidate],
    embedding_top_type: str | None = None,
    user_selected_type: str | None = None,
) -> TypeRerankResult | None:
    """Pick the best contract type from embedding shortlist using LLM semantics."""
    if not settings.template_llm_type_suggest:
        return None
    if not llm.available():
        return None
    if not candidates:
        return None

    allowed = {c.contract_type for c in candidates}
    excerpt = build_upload_excerpt(upload_clauses)
    if not excerpt.strip():
        return None

    data = llm.complete_json(
        prompts.TYPE_SUGGEST_SYSTEM,
        prompts.type_suggest_prompt(
            excerpt=excerpt,
            candidates=candidates,
            type_hints=_TYPE_HINTS,
            canonical_types=CONTRACT_TYPES,
            user_selected_type=user_selected_type,
            embedding_top_type=embedding_top_type,
        ),
        name="template-type-suggest",
    )
    if not isinstance(data, dict):
        return None

    contract_type = (data.get("contract_type") or "").strip()
    if contract_type not in allowed:
        return None

    try:
        confidence = float(data.get("confidence", 0))
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    reason = (data.get("reason") or "").strip()
    if not reason:
        return None

    return TypeRerankResult(
        contract_type=contract_type,
        confidence=confidence,
        reason=reason,
    )
