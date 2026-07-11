"""Document-level LLM assessment of standard template coverage."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Literal

from ..config import settings
from ..llm import client as llm
from ..llm import prompts
from .models import TemplateClauseRecord
from .schemas import UploadClause

CoverageStatus = Literal["present", "absent"]

DOCUMENT_LLM_METHOD = "document-level LLM (per topic)"


@dataclass
class TemplateClauseCoverage:
    template_heading: str
    template_text: str
    status: CoverageStatus
    severity: str
    contract_sections: list[str]
    evidence: str | None = None
    gap_note: str | None = None
    recommendation: str | None = None


def build_contract_text(
    contract_text: str | None,
    upload_clauses: list[UploadClause],
) -> str:
    if contract_text and contract_text.strip():
        return contract_text.strip()
    parts: list[str] = []
    for clause in upload_clauses:
        text = (clause.text or "").strip()
        if not text:
            continue
        heading = (clause.heading or "").strip()
        parts.append(f"{heading}\n{text}" if heading else text)
    return "\n\n".join(parts)


def _parse_clause_row(
    row: dict,
    template_clause: TemplateClauseRecord,
) -> TemplateClauseCoverage | None:
    if not isinstance(row, dict):
        return None
    status = (row.get("status") or "").strip().lower()
    if status == "weak":
        status = "present"
    if status not in ("present", "absent"):
        return None
    severity = (row.get("severity") or "medium").strip().lower()
    if status == "present":
        severity = "none"
    elif severity not in ("high", "medium", "low"):
        severity = "medium"
    sections = row.get("contract_sections") or []
    if not isinstance(sections, list):
        sections = []
    return TemplateClauseCoverage(
        template_heading=(row.get("template_heading") or template_clause.heading or "").strip()
        or _fallback_heading(template_clause),
        template_text=template_clause.text,
        status=status,  # type: ignore[arg-type]
        severity=severity,
        contract_sections=[str(s) for s in sections if s],
        evidence=(row.get("evidence") or None),
        gap_note=(row.get("gap_note") or None),
        recommendation=(row.get("recommendation") or None),
    )


def _fallback_heading(clause: TemplateClauseRecord) -> str:
    words = clause.text.split()
    return " ".join(words[:8]) + ("…" if len(words) > 8 else "")


def _default_absent(clause: TemplateClauseRecord) -> TemplateClauseCoverage:
    label = clause.heading or _fallback_heading(clause)
    return TemplateClauseCoverage(
        template_heading=label,
        template_text=clause.text,
        status="absent",
        severity="medium",
        contract_sections=[],
        gap_note="Template coverage could not be confirmed for this item.",
        recommendation=f"Review whether '{label}' is covered in the uploaded contract.",
    )


def _extract_clause_row(data: dict | list | None) -> dict | None:
    if isinstance(data, dict):
        nested = data.get("clause")
        if isinstance(nested, dict):
            return nested
        if any(k in data for k in ("status", "template_heading")):
            return data
        clauses = data.get("clauses")
        if isinstance(clauses, list) and clauses and isinstance(clauses[0], dict):
            return clauses[0]
    return None


def _sliding_windows(
    text: str,
    *,
    window_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    window_size = window_size or settings.template_llm_coverage_window_chars
    overlap = overlap or settings.template_llm_coverage_window_overlap
    """Split long contract text into overlapping windows for coverage LLM calls."""
    payload = text.strip()
    if len(payload) <= window_size:
        return [payload]
    stride = window_size - overlap
    windows: list[str] = []
    start = 0
    while start < len(payload):
        end = min(start + window_size, len(payload))
        windows.append(payload[start:end])
        if end >= len(payload):
            break
        start += stride
    return windows


def _normalize_coverage_decision(
    parsed: TemplateClauseCoverage,
) -> TemplateClauseCoverage:
    """Binary present/absent: any cited operative language → present."""
    if parsed.status == "weak":
        parsed.status = "present"
    has_sections = bool(parsed.contract_sections)
    if parsed.status == "absent" and has_sections:
        parsed.status = "present"
        parsed.severity = "none"
        parsed.gap_note = None
        parsed.recommendation = None
    elif parsed.status == "present":
        parsed.severity = "none"
        parsed.gap_note = None
        parsed.recommendation = None
    return parsed


def _assess_single_window(
    *,
    contract_type: str,
    contract_name: str,
    contract_text: str,
    template_name: str,
    template_clause: TemplateClauseRecord,
    item_index: int | None = None,
    item_total: int | None = None,
) -> TemplateClauseCoverage:
    """Run one coverage LLM call against a contract text window."""
    data = llm.complete_json(
        prompts.TEMPLATE_COVERAGE_SYSTEM,
        prompts.template_coverage_item_prompt(
            contract_type=contract_type,
            contract_name=contract_name,
            contract_text=contract_text,
            template_name=template_name,
            template_heading=template_clause.heading,
            template_text=template_clause.text,
            item_index=item_index,
            item_total=item_total,
        ),
        name="template-coverage-item",
        temperature=settings.template_llm_coverage_temperature,
        seed=settings.template_llm_coverage_seed,
    )
    row = _extract_clause_row(data)
    parsed = _parse_clause_row(row, template_clause) if row else None
    if parsed is None:
        return _default_absent(template_clause)
    return _normalize_coverage_decision(parsed)


def assess_single_clause(
    *,
    contract_type: str,
    contract_name: str,
    contract_text: str,
    template_name: str,
    template_clause: TemplateClauseRecord,
    item_index: int | None = None,
    item_total: int | None = None,
) -> TemplateClauseCoverage:
    """Evaluate one standard template topic against the uploaded contract.

    Contracts at or below the coverage window size use one full-doc LLM call.
    Longer contracts are scanned in overlapping windows; the first present
    window wins; absent is returned only when every window is absent.
    """
    windows = _sliding_windows(contract_text)
    if len(windows) == 1:
        return _assess_single_window(
            contract_type=contract_type,
            contract_name=contract_name,
            contract_text=windows[0],
            template_name=template_name,
            template_clause=template_clause,
            item_index=item_index,
            item_total=item_total,
        )

    last: TemplateClauseCoverage | None = None
    for window in windows:
        result = _assess_single_window(
            contract_type=contract_type,
            contract_name=contract_name,
            contract_text=window,
            template_name=template_name,
            template_clause=template_clause,
            item_index=item_index,
            item_total=item_total,
        )
        if result.status == "present":
            return result
        last = result
    return last if last is not None else _default_absent(template_clause)


def assess_template_coverage(
    *,
    contract_type: str,
    contract_name: str,
    contract_text: str,
    template_name: str,
    template_clauses: list[TemplateClauseRecord],
) -> list[TemplateClauseCoverage] | None:
    """Compare full contract text against every standard template topic in parallel."""
    if not settings.template_llm_confirm:
        return None
    if not llm.available():
        return None
    if not template_clauses:
        return []

    total = len(template_clauses)
    workers = max(1, min(settings.template_llm_coverage_parallel_workers, total))
    results: list[TemplateClauseCoverage | None] = [None] * total

    def _run(index: int, clause: TemplateClauseRecord) -> tuple[int, TemplateClauseCoverage]:
        return index, assess_single_clause(
            contract_type=contract_type,
            contract_name=contract_name,
            contract_text=contract_text,
            template_name=template_name,
            template_clause=clause,
            item_index=index + 1,
            item_total=total,
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run, i, clause) for i, clause in enumerate(template_clauses)]
        for fut in as_completed(futures):
            index, coverage = fut.result()
            results[index] = coverage

    if any(r is None for r in results):
        return None
    return [r for r in results if r is not None]


def document_llm_coverage_enabled() -> bool:
    return bool(settings.template_llm_confirm and llm.available())


# Backward-compatible aliases (orchestrator streaming path)
assess_coverage_clause = assess_single_clause
document_coverage_enabled = document_llm_coverage_enabled
