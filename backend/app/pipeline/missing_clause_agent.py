"""Missing-clause agent (id: missing_clause).

Compares the uploaded contract against the standard template checklist for its
contract type and flags absent topics. Independent of legal/compliance/financial
policy review; run in parallel with those agents by the orchestrator.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import numpy as np
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Contract, Finding
from ..templates.llm_template_coverage import DOCUMENT_LLM_METHOD, assess_single_clause
from ..templates.models import LoadedTemplate
from ..templates.schemas import MissingClauseFinding, UploadClause
from ..templates.service import (
    build_template_match_result,
    embedding_gap_findings,
    gaps_from_coverage_rows,
    prepare_template_match,
)

AGENT = "missing_clause"

EmitFn = Callable[..., Awaitable[None]]


@dataclass
class MissingClauseContext:
    contract: Contract
    upload_clauses: list[UploadClause]
    clause_vectors: dict[int, np.ndarray]
    template_pool: list[LoadedTemplate]
    requirements: dict[str, dict]


async def persist_finding(
    db: Session,
    contract_id: int,
    mf: MissingClauseFinding,
    emit: EmitFn,
) -> None:
    row = Finding(
        contract_id=contract_id,
        clause_id=None,
        agent=mf.agent,
        is_risk=mf.is_risk,
        is_missing_clause=mf.is_missing_clause,
        is_weak_clause=mf.is_weak_clause,
        severity=mf.severity,
        rationale=mf.rationale,
        recommendation=mf.recommendation,
        rule_id=mf.rule_id,
        standard_reference=mf.standard_reference,
        coverage_evidence=mf.coverage_evidence,
        contract_sections=mf.contract_sections,
    )
    db.add(row)
    db.commit()
    finding_kind = "Weak coverage" if mf.is_weak_clause else "Missing clause"
    await emit(
        type="finding",
        agent=AGENT,
        phase="template_match",
        message=f"{finding_kind}: {mf.rule_id}",
        data={
            "finding_id": row.id,
            "is_risk": True,
            "is_missing_clause": mf.is_missing_clause,
            "is_weak_clause": mf.is_weak_clause,
            "severity": mf.severity,
            "rationale": mf.rationale,
            "recommendation": mf.recommendation,
            "standard_reference": mf.standard_reference,
            "coverage_evidence": mf.coverage_evidence,
            "contract_sections": mf.contract_sections,
            "rule_id": mf.rule_id,
        },
    )


async def run(ctx: MissingClauseContext, *, db: Session, emit: EmitFn) -> None:
    """Run missing-clause detection for one contract analysis."""
    if not settings.template_matching_enabled:
        return

    contract = ctx.contract
    effective_type = contract.contract_type
    await emit(
        type="thought",
        agent=AGENT,
        phase="template_match",
        message=(
            f"Checking missing clauses against {effective_type} template…"
            if effective_type
            else "Matching upload to standard contract templates…"
        ),
    )

    prepared = await asyncio.to_thread(
        prepare_template_match,
        ctx.upload_clauses,
        ctx.clause_vectors,
        contract_type=effective_type,
        contract_text=contract.markdown,
        contract_name=contract.filename or f"contract-{contract.id}",
        templates=ctx.template_pool,
        company_id=contract.company_id,
        requirements=ctx.requirements,
    )
    if prepared is None:
        await emit(
            type="template_match",
            agent=AGENT,
            phase="template_match",
            message="Template matching skipped (no template or embeddings).",
        )
        return

    matched_clauses = 0
    missing_count = 0
    weak_count = 0
    method_note = DOCUMENT_LLM_METHOD
    document_ok = False

    if prepared.use_document_llm:
        checklist = prepared.check_template.clauses
        total = len(checklist)
        gap_idx = 0

        async def _assess_template_topic(index: int, clause) -> tuple[int, object]:
            label = (clause.heading or "topic").strip()
            await emit(
                type="thought",
                agent=AGENT,
                phase="template_match",
                message=f"Template checklist {index + 1}/{total}: {label}…",
            )
            result = await asyncio.to_thread(
                assess_single_clause,
                contract_type=prepared.check_template.contract_type,
                contract_name=prepared.contract_name,
                contract_text=prepared.full_text,
                template_name=prepared.check_template.name,
                template_clause=clause,
                item_index=index + 1,
                item_total=total,
            )
            return index, result

        coverage_results: list[object | None] = [None] * total
        topic_tasks = [
            _assess_template_topic(i, clause) for i, clause in enumerate(checklist)
        ]
        for coro in asyncio.as_completed(topic_tasks):
            index, result = await coro
            coverage_results[index] = result

        if all(r is not None for r in coverage_results):
            batch_findings, matched_clauses, weak_count, missing_count, gap_idx = (
                gaps_from_coverage_rows(
                    prepared.check_template,
                    coverage_results,  # type: ignore[arg-type]
                    gap_idx_start=gap_idx,
                )
            )
            for mf in batch_findings:
                await persist_finding(db, contract.id, mf, emit)
            document_ok = True

    if not document_ok:
        if prepared.use_document_llm:
            db.query(Finding).filter(
                Finding.contract_id == contract.id,
                Finding.agent == AGENT,
            ).delete(synchronize_session=False)
            db.commit()
        method_note = "embedding similarity fallback"
        findings, matched_clauses, weak_count, missing_count = await asyncio.to_thread(
            embedding_gap_findings,
            prepared,
            ctx.upload_clauses,
        )
        for mf in findings:
            await persist_finding(db, contract.id, mf, emit)

    match_info, note = build_template_match_result(
        prepared,
        matched_clauses=matched_clauses,
        missing_count=missing_count,
        weak_count=weak_count,
        method_note=method_note,
    )
    if note:
        match_data = {
            "template_id": match_info.template_id,
            "name": match_info.name,
            "contract_type": match_info.contract_type,
            "similarity": match_info.similarity,
            "low_confidence": match_info.low_confidence,
            "missing_count": match_info.missing_count,
            "weak_count": match_info.weak_count,
            "candidates": [c.__dict__ for c in match_info.candidates],
        }
        await emit(
            type="template_match",
            agent=AGENT,
            phase="template_match",
            message=note,
            data=match_data,
        )
    if not contract.contract_type:
        contract.contract_type = match_info.contract_type
    contract.template_match_id = match_info.template_id
    contract.template_match_name = match_info.name
    contract.template_similarity = match_info.similarity
    contract.template_match_low_confidence = match_info.low_confidence
    db.commit()
