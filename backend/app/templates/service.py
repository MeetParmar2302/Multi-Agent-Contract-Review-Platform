"""Template ingestion, matching, and missing-clause detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

import numpy as np

from ..config import settings
from ..pipeline.clause_splitter import split as split_clauses
from .chroma_store import TemplateChromaStore, _centroid, get_template_store
from .coverage import resolve_clause_coverage
from .llm_template_coverage import (
    DOCUMENT_LLM_METHOD,
    assess_template_coverage,
    build_contract_text,
    document_llm_coverage_enabled,
)
from .llm_type_suggest import rerank_contract_type
from .models import LoadedTemplate, TemplateClauseRecord, TemplateSummary
from .schemas import (
    MissingClauseFinding,
    TemplateCandidate,
    TemplateMatchInfo,
    TypeResolution,
    TypeSuggestion,
    UploadClause,
)

_AGENT_ID = "missing_clause"


def _clause_label(clause: TemplateClauseRecord) -> str:
    raw = (clause.heading or "").strip()
    if not raw:
        words = clause.text.split()
        raw = " ".join(words[:8]) + ("…" if len(words) > 8 else "")
    raw = re.sub(r"^(clause|article|section)\s+", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"^\(?\d+(?:\.\d+)*\)?[.)]?\s*", "", raw).strip()
    if raw.isupper():
        raw = raw.title()
    return raw[:80] or "Clause"


def ingest_text_template(
    name: str,
    contract_type: str,
    filename: str,
    text: str,
    *,
    company_id: int | None = None,
    is_builtin: bool = False,
    template_id: str | None = None,
    store: TemplateChromaStore | None = None,
) -> TemplateSummary:
    clauses_raw, _ = split_clauses(text)
    records = [
        TemplateClauseRecord(heading=c.get("heading"), text=c["text"])
        for c in clauses_raw
        if (c.get("text") or "").strip()
    ]
    st = store or get_template_store()
    loaded = st.save_template(
        name=name.strip() or filename,
        contract_type=contract_type.strip() or "Unknown",
        filename=filename,
        clauses=records,
        company_id=company_id,
        is_builtin=is_builtin,
        template_id=template_id,
    )
    return loaded.summary()


def ingest_template(
    name: str,
    contract_type: str,
    filename: str,
    data: bytes,
    *,
    company_id: int | None = None,
    is_builtin: bool = False,
    template_id: str | None = None,
) -> TemplateSummary:
    text = data.decode("utf-8", errors="replace")
    return ingest_text_template(
        name, contract_type, filename, text,
        company_id=company_id, is_builtin=is_builtin, template_id=template_id,
    )


def _upload_matrix(clause_vectors: dict[int, np.ndarray]) -> np.ndarray | None:
    vecs = [np.asarray(v, dtype=np.float32) for v in clause_vectors.values() if v is not None]
    if not vecs:
        return None
    return np.vstack(vecs)


def _score_templates(
    upload_matrix: np.ndarray,
    pool: list[LoadedTemplate],
) -> list[tuple[float, LoadedTemplate]]:
    doc_centroid = _centroid(upload_matrix)
    if doc_centroid is None:
        return []
    return sorted(
        ((float(doc_centroid @ t.centroid), t) for t in pool if t.centroid is not None),
        key=lambda pair: pair[0],
        reverse=True,
    )


def resolve_template_for_type(
    contract_type: str,
    requirements: dict[str, dict],
    store: TemplateChromaStore,
) -> LoadedTemplate | None:
    """Load the single checklist template for a contract type (policy general/custom)."""
    req = requirements.get(contract_type) or {}
    if req.get("use_general", True):
        row = store.meta.builtin_for_type(contract_type)
        if row is not None:
            loaded = store.load_template(row["id"])
            if loaded and loaded.embedded:
                return loaded
        return None
    custom_id = req.get("custom_template_id")
    if custom_id:
        custom = store.load_template(custom_id)
        if custom and custom.embedded:
            return custom
    return None


def suggest_contract_type(
    upload_clauses: list[UploadClause],
    clause_vectors: dict[int, np.ndarray],
    *,
    templates: list[LoadedTemplate] | None = None,
    company_id: int | None = None,
    store: TemplateChromaStore | None = None,
    user_selected_type: str | None = None,
) -> TypeSuggestion | None:
    """Rank templates by embedding similarity; optionally rerank with LLM."""
    st = store or get_template_store()
    pool = templates if templates is not None else st.load_all_embedded(company_id=company_id)
    pool = [t for t in pool if t.embedded]
    if not pool:
        return None

    upload_matrix = _upload_matrix(clause_vectors)
    if upload_matrix is None:
        return None

    scored = _score_templates(upload_matrix, pool)
    if not scored:
        return None

    best_sim, best = scored[0]
    gap = best_sim - scored[1][0] if len(scored) >= 2 else 1.0
    close_call = gap < settings.template_close_call_gap
    candidates = [
        TemplateCandidate(
            template_id=t.id,
            name=t.name,
            contract_type=t.contract_type,
            similarity=round(sim, 3),
        )
        for sim, t in scored[:5]
    ]

    contract_type = best.contract_type
    template_id = best.id
    template_name = best.name
    similarity = round(best_sim, 3)
    llm_reason: str | None = None
    llm_confidence: float | None = None
    suggest_method = "embedding"

    rerank = rerank_contract_type(
        upload_clauses=upload_clauses,
        candidates=candidates,
        embedding_top_type=best.contract_type,
        user_selected_type=user_selected_type,
    )
    if rerank is not None:
        picked = next((t for _, t in scored if t.contract_type == rerank.contract_type), None)
        if picked is None:
            picked = next((t for t in pool if t.contract_type == rerank.contract_type), None)
        if picked is not None:
            contract_type = picked.contract_type
            template_id = picked.id
            template_name = picked.name
            llm_reason = rerank.reason
            llm_confidence = rerank.confidence
            suggest_method = "llm_rerank"
            for sim, t in scored:
                if t.id == picked.id:
                    similarity = round(sim, 3)
                    break
            if rerank.contract_type != best.contract_type:
                close_call = True

    needs_confirmation = (
        similarity < settings.template_auto_fill_min
        or close_call
        or (
            suggest_method == "llm_rerank"
            and llm_confidence is not None
            and llm_confidence < settings.template_llm_type_min_confidence
        )
    )

    return TypeSuggestion(
        contract_type=contract_type,
        template_id=template_id,
        template_name=template_name,
        similarity=similarity,
        candidates=candidates,
        needs_confirmation=needs_confirmation,
        close_call=close_call,
        llm_reason=llm_reason,
        llm_confidence=llm_confidence,
        suggest_method=suggest_method,
    )


def resolve_contract_type_for_analysis(
    *,
    user_selected_type: str | None,
    upload_clauses: list[UploadClause],
    clause_vectors: dict[int, np.ndarray],
    company_id: int | None,
    requirements: dict[str, dict],
    templates: list[LoadedTemplate] | None = None,
    store: TemplateChromaStore | None = None,
) -> TypeResolution:
    """Suggest contract type from embeddings; always pause for user confirmation.

    An optional upload hint (user_selected_type) is advisory only — the user
    confirms or changes the type on the Analysis page before classify runs.
    """
    from ..core.contract_types import CONTRACT_TYPES

    st = store or get_template_store()
    suggestion = suggest_contract_type(
        upload_clauses,
        clause_vectors,
        templates=templates,
        company_id=company_id,
        store=st,
        user_selected_type=user_selected_type,
    )

    return TypeResolution(
        contract_type=None,
        needs_pause=True,
        suggestion=suggestion,
    )


def _resolve_missing_template(
    matched: LoadedTemplate,
    company_id: int | None,
    requirements: dict[str, dict],
    store: TemplateChromaStore,
) -> LoadedTemplate:
    req = requirements.get(matched.contract_type) or {}
    if req.get("use_general", True):
        builtin = store.meta.builtin_for_type(matched.contract_type)
        if builtin is not None:
            loaded = store.load_template(builtin["id"])
            if loaded and loaded.embedded:
                return loaded
        return matched
    custom_id = req.get("custom_template_id")
    if custom_id:
        custom = store.load_template(custom_id)
        if custom and custom.embedded:
            return custom
    return matched


@dataclass
class PreparedTemplateMatch:
    check_template: LoadedTemplate
    best_sim: float
    candidates: list[TemplateCandidate]
    full_text: str
    upload_matrix: np.ndarray
    contract_name: str
    use_document_llm: bool


def prepare_template_match(
    upload_clauses: list[UploadClause],
    clause_vectors: dict[int, np.ndarray],
    *,
    contract_type: str | None = None,
    contract_text: str | None = None,
    contract_name: str = "uploaded contract",
    templates: list[LoadedTemplate] | None = None,
    company_id: int | None = None,
    requirements: dict[str, dict] | None = None,
    store: TemplateChromaStore | None = None,
) -> PreparedTemplateMatch | None:
    """Resolve template for streaming or batch template coverage."""
    if not settings.template_matching_enabled:
        return None

    st = store or get_template_store()
    req = requirements or {}
    upload_matrix = _upload_matrix(clause_vectors)
    doc_centroid = _centroid(upload_matrix)
    if upload_matrix is None or doc_centroid is None:
        return None

    candidates: list[TemplateCandidate] = []
    if contract_type:
        check_template = resolve_template_for_type(contract_type, req, st)
        if check_template is None:
            return None
        best_sim = float(doc_centroid @ check_template.centroid) if check_template.centroid is not None else 0.0
    else:
        pool = templates if templates is not None else st.load_all_embedded(company_id=company_id)
        pool = [t for t in pool if t.embedded]
        if not pool:
            return None
        scored = _score_templates(upload_matrix, pool)
        if not scored:
            return None
        best_sim, best = scored[0]
        candidates = [
            TemplateCandidate(
                template_id=t.id,
                name=t.name,
                contract_type=t.contract_type,
                similarity=round(sim, 3),
            )
            for sim, t in scored[:5]
        ]
        check_template = _resolve_missing_template(best, company_id, req, st)

    return PreparedTemplateMatch(
        check_template=check_template,
        best_sim=best_sim,
        candidates=candidates,
        full_text=build_contract_text(contract_text, upload_clauses),
        upload_matrix=upload_matrix,
        contract_name=contract_name,
        use_document_llm=document_llm_coverage_enabled(),
    )


def _finding_from_coverage_row(
    check_template: LoadedTemplate,
    row,
    gap_idx: int,
) -> MissingClauseFinding:
    from .llm_template_coverage import TemplateClauseCoverage

    assert isinstance(row, TemplateClauseCoverage)
    label = row.template_heading or _clause_label(
        TemplateClauseRecord(heading=row.template_heading, text=row.template_text)
    )
    sev = row.severity if row.severity != "none" else "high"
    sections = ", ".join(row.contract_sections) if row.contract_sections else "none cited"
    rationale = (
        f"The standard template '{check_template.name}' ({check_template.contract_type}) "
        f"contains a '{label}' clause, but the uploaded document does not "
        f"substantively cover it (sections searched: {sections}). "
    )
    if row.gap_note:
        rationale += row.gap_note
    elif row.evidence:
        rationale += row.evidence
    recommendation = row.recommendation or (
        f"Consider adding a clause covering '{label}', consistent with your "
        f"standard {check_template.contract_type} template."
    )
    return MissingClauseFinding(
        agent=_AGENT_ID,
        is_risk=True,
        severity=sev,
        rationale=rationale.strip(),
        recommendation=recommendation,
        rule_id=f"tpl-{check_template.id[:6]}-m{gap_idx}",
        standard_reference=" ".join(row.template_text.split())[:300],
        is_missing_clause=True,
        is_weak_clause=False,
        coverage_evidence=row.evidence,
        contract_sections=row.contract_sections if row.contract_sections is not None else [],
    )


def gaps_from_coverage_rows(
    check_template: LoadedTemplate,
    coverage_rows: list,
    *,
    gap_idx_start: int = 0,
) -> tuple[list[MissingClauseFinding], int, int, int, int]:
    """Convert one LLM batch to gap findings."""
    from .llm_template_coverage import TemplateClauseCoverage

    findings: list[MissingClauseFinding] = []
    matched = 0
    weak_count = 0
    missing_count = 0
    gap_idx = gap_idx_start
    for row in coverage_rows:
        if not isinstance(row, TemplateClauseCoverage):
            continue
        if row.status == "present":
            matched += 1
            continue
        if row.status != "absent":
            matched += 1
            continue
        gap_idx += 1
        finding = _finding_from_coverage_row(check_template, row, gap_idx)
        findings.append(finding)
        missing_count += 1
    return findings, matched, 0, missing_count, gap_idx


def embedding_gap_findings(
    prepared: PreparedTemplateMatch,
    upload_clauses: list[UploadClause],
) -> tuple[list[MissingClauseFinding], int, int, int]:
    """Embedding fallback gap detection."""
    return _findings_from_embeddings(
        prepared.check_template,
        upload_clauses,
        prepared.upload_matrix,
    )


def build_template_match_result(
    prepared: PreparedTemplateMatch,
    *,
    matched_clauses: int,
    missing_count: int,
    weak_count: int,
    method_note: str,
) -> tuple[TemplateMatchInfo, str | None]:
    high = settings.template_missing_threshold_high
    low_conf = prepared.best_sim < settings.template_doc_match_threshold
    match_info = TemplateMatchInfo(
        template_id=prepared.check_template.id,
        name=prepared.check_template.name,
        contract_type=prepared.check_template.contract_type,
        similarity=round(prepared.best_sim, 3),
        threshold=high,
        low_confidence=low_conf,
        template_clause_count=len(prepared.check_template.clauses),
        matched_clause_count=matched_clauses,
        missing_count=missing_count,
        weak_count=weak_count,
        candidates=prepared.candidates,
    )
    if missing_count or weak_count:
        gap_parts = []
        if missing_count:
            gap_parts.append(f"{missing_count} missing")
        if weak_count:
            gap_parts.append(f"{weak_count} weak")
        note = (
            f"matched '{prepared.check_template.name}' (sim {prepared.best_sim:.2f}); "
            f"{' and '.join(gap_parts)} of {len(prepared.check_template.clauses)} template clause(s) "
            f"({method_note})"
        )
    else:
        note = (
            f"matched '{prepared.check_template.name}' (sim {prepared.best_sim:.2f}); "
            f"all checklist clauses covered ({method_note})"
        )
    if low_conf:
        note += " — low-confidence match"
    return match_info, note


def _findings_from_document_coverage(
    check_template: LoadedTemplate,
    coverage_rows: list,
) -> tuple[list[MissingClauseFinding], int, int, int]:
    """Build findings from document-level LLM coverage results."""
    findings, matched, weak_count, missing_count, _ = gaps_from_coverage_rows(
        check_template, coverage_rows, gap_idx_start=0
    )
    return findings, matched, weak_count, missing_count


def embedding_gap_findings(
    prepared: TemplateMatchPrepared,
    upload_clauses: list[UploadClause],
) -> tuple[list[MissingClauseFinding], int, int, int]:
    return _findings_from_embeddings(
        prepared.check_template,
        upload_clauses,
        prepared.upload_matrix,
    )


def _findings_from_embeddings(
    check_template: LoadedTemplate,
    upload_clauses: list[UploadClause],
    upload_matrix: np.ndarray,
) -> tuple[list[MissingClauseFinding], int, int, int]:
    """Embedding three-band fallback when document-level LLM is unavailable."""
    high = settings.template_missing_threshold_high
    findings: list[MissingClauseFinding] = []
    matched_clauses = 0
    missing_count = 0
    idx = 0
    for i, clause in enumerate(check_template.clauses):
        if check_template.matrix is None or i >= len(check_template.matrix):
            continue
        sims = upload_matrix @ check_template.matrix[i]
        best_match = float(np.max(sims)) if sims.size else -1.0
        best_upload_idx = int(np.argmax(sims)) if sims.size else -1

        decision = resolve_clause_coverage(
            best_sim=best_match,
            template_heading=clause.heading,
            template_text=clause.text,
            upload_clauses=upload_clauses,
            best_upload_idx=best_upload_idx,
        )

        if decision.outcome in ("present", "weak"):
            matched_clauses += 1
            continue

        idx += 1
        label = _clause_label(clause)
        sev = "high" if idx <= max(2, len(check_template.clauses) // 3) else "medium"
        missing_count += 1

        band_note = (
            f"gray band {settings.template_missing_threshold_low:.2f}–{high:.2f}"
            if settings.template_missing_threshold_low
            <= best_match
            < high
            else f"below {settings.template_missing_threshold_low:.2f}"
        )
        rationale = (
            f"The standard template '{check_template.name}' ({check_template.contract_type}) "
            f"contains a '{label}' clause, but no clause in the uploaded document "
            f"substantively covers it (best similarity {best_match:.2f}, {band_note})."
        )
        if decision.method == "llm_absent" and decision.reason:
            rationale += f" {decision.reason}"
        recommendation = (
            f"Consider adding a clause covering '{label}', consistent with your "
            f"standard {check_template.contract_type} template."
        )

        findings.append(
            MissingClauseFinding(
                agent=_AGENT_ID,
                is_risk=True,
                severity=sev,
                rationale=rationale,
                recommendation=recommendation,
                rule_id=f"tpl-{check_template.id[:6]}-m{idx}",
                standard_reference=" ".join(clause.text.split())[:300],
                is_missing_clause=True,
                is_weak_clause=False,
            )
        )
    return findings, matched_clauses, 0, missing_count


def match_and_detect(
    upload_clauses: list[UploadClause],
    clause_vectors: dict[int, np.ndarray],
    *,
    contract_type: str | None = None,
    contract_text: str | None = None,
    contract_name: str = "uploaded contract",
    templates: list[LoadedTemplate] | None = None,
    company_id: int | None = None,
    requirements: dict[str, dict] | None = None,
    store: TemplateChromaStore | None = None,
) -> tuple[TemplateMatchInfo | None, list[MissingClauseFinding], str | None]:
    """Returns (match_info, missing_findings, status_note).

    When contract_type is set, skip multi-template scoring and check missing clauses
    against the single policy-resolved template for that type.
    """
    st = store or get_template_store()
    req = requirements or {}

    if not settings.template_matching_enabled:
        return None, [], None

    upload_matrix = _upload_matrix(clause_vectors)
    doc_centroid = _centroid(upload_matrix)
    if upload_matrix is None or doc_centroid is None:
        return None, [], "embeddings unavailable for the upload — template matching skipped"

    candidates: list[TemplateCandidate] = []

    if contract_type:
        check_template = resolve_template_for_type(contract_type, req, st)
        if check_template is None:
            return None, [], f"no embedded template for contract type '{contract_type}'"
        best_sim = float(doc_centroid @ check_template.centroid) if check_template.centroid is not None else 0.0
        best = check_template
    else:
        pool = templates if templates is not None else st.load_all_embedded(company_id=company_id)
        pool = [t for t in pool if t.embedded]
        if not pool:
            return None, [], None

        scored = _score_templates(upload_matrix, pool)
        if not scored:
            return None, [], None

        best_sim, best = scored[0]
        candidates = [
            TemplateCandidate(
                template_id=t.id,
                name=t.name,
                contract_type=t.contract_type,
                similarity=round(sim, 3),
            )
            for sim, t in scored[:5]
        ]
        check_template = _resolve_missing_template(best, company_id, req, st)

    high = settings.template_missing_threshold_high
    full_text = build_contract_text(contract_text, upload_clauses)
    coverage = assess_template_coverage(
        contract_type=check_template.contract_type,
        contract_name=contract_name,
        contract_text=full_text,
        template_name=check_template.name,
        template_clauses=check_template.clauses,
    )
    if coverage is not None:
        findings, matched_clauses, weak_count, missing_count = _findings_from_document_coverage(
            check_template, coverage
        )
        method_note = DOCUMENT_LLM_METHOD
    else:
        findings, matched_clauses, weak_count, missing_count = _findings_from_embeddings(
            check_template, upload_clauses, upload_matrix
        )
        method_note = "embedding similarity fallback"

    low_conf = best_sim < settings.template_doc_match_threshold
    match_info = TemplateMatchInfo(
        template_id=check_template.id,
        name=check_template.name,
        contract_type=check_template.contract_type,
        similarity=round(best_sim, 3),
        threshold=high,
        low_confidence=low_conf,
        template_clause_count=len(check_template.clauses),
        matched_clause_count=matched_clauses,
        missing_count=missing_count,
        weak_count=weak_count,
        candidates=candidates,
    )
    if missing_count or weak_count:
        gap_parts = []
        if missing_count:
            gap_parts.append(f"{missing_count} missing")
        if weak_count:
            gap_parts.append(f"{weak_count} weak")
        note = (
            f"matched '{check_template.name}' (sim {best_sim:.2f}); "
            f"{' and '.join(gap_parts)} of {len(check_template.clauses)} template clause(s) "
            f"({method_note})"
        )
    else:
        note = (
            f"matched '{check_template.name}' (sim {best_sim:.2f}); "
            f"all checklist clauses covered ({method_note})"
        )
    if low_conf:
        note += " — low-confidence match"
    return match_info, findings, note
