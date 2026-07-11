"""Lightweight result types for template matching."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class UploadClause:
    id: int
    text: str
    heading: str | None = None
    label: str | None = None


@dataclass
class TemplateCandidate:
    template_id: str
    name: str
    contract_type: str
    similarity: float


@dataclass
class TemplateMatchInfo:
    template_id: str
    name: str
    contract_type: str
    similarity: float
    threshold: float
    low_confidence: bool
    template_clause_count: int
    matched_clause_count: int
    missing_count: int
    weak_count: int = 0
    candidates: list[TemplateCandidate] = field(default_factory=list)


@dataclass
class MissingClauseFinding:
    agent: str
    is_risk: bool
    severity: str
    rationale: str
    recommendation: str
    rule_id: str
    standard_reference: str
    is_missing_clause: bool = True
    is_weak_clause: bool = False
    coverage_evidence: str | None = None
    contract_sections: list[str] | None = None


@dataclass
class TypeSuggestion:
    contract_type: str
    template_id: str
    template_name: str
    similarity: float
    candidates: list[TemplateCandidate] = field(default_factory=list)
    needs_confirmation: bool = False
    close_call: bool = False
    llm_reason: str | None = None
    llm_confidence: float | None = None
    suggest_method: str = "embedding"  # embedding | llm_rerank


@dataclass
class TypeResolution:
    contract_type: str | None
    needs_pause: bool
    suggestion: TypeSuggestion | None = None
