"""Tests for three-band template clause matching."""

from __future__ import annotations

import numpy as np
import pytest

from app.templates.chroma_store import _centroid
from app.templates.clause_match import SimBand, clause_status
from app.templates.coverage import resolve_clause_coverage
from app.templates.models import LoadedTemplate, TemplateClauseRecord
from app.templates.schemas import UploadClause
from app.templates.service import (
    match_and_detect,
    resolve_contract_type_for_analysis,
    suggest_contract_type,
)


def _synthetic_msa() -> LoadedTemplate:
    matrix = np.eye(3, dtype=np.float32)
    clauses = [
        TemplateClauseRecord(heading="Confidentiality", text="keep information confidential"),
        TemplateClauseRecord(heading="Payment Terms", text="customer shall pay the fees"),
        TemplateClauseRecord(heading="Governing Law", text="governed by the laws of Delaware"),
    ]
    return LoadedTemplate(
        id="t1",
        name="Synthetic MSA",
        contract_type="MSA",
        filename="syn.txt",
        created_at="2026-01-01T00:00:00Z",
        is_builtin=True,
        clauses=clauses,
        matrix=matrix,
        centroid=_centroid(matrix),
    )


@pytest.fixture(autouse=True)
def disable_llm_and_shortcuts(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "template_llm_confirm", False)
    monkeypatch.setattr(settings, "template_llm_type_suggest", False)
    monkeypatch.setattr(settings, "template_cuad_label_confirm", False)
    monkeypatch.setattr(settings, "template_rag_confirm_low", False)


def test_clause_status_bands():
    from app.config import settings

    assert clause_status(0.80) == SimBand.present
    assert clause_status(settings.template_missing_threshold_high) == SimBand.present
    assert clause_status(0.40) == SimBand.missing
    assert clause_status(0.60) == SimBand.gray


def test_resolve_low_band_missing():
    upload = [UploadClause(id=1, text="unrelated")]
    decision = resolve_clause_coverage(
        best_sim=0.30,
        template_heading="Warranty",
        template_text="provider warrants the service",
        upload_clauses=upload,
        best_upload_idx=0,
    )
    assert decision.outcome == "missing"


def test_resolve_high_band_present():
    upload = [UploadClause(id=1, text="payment fees")]
    decision = resolve_clause_coverage(
        best_sim=0.85,
        template_heading="Payment Terms",
        template_text="customer shall pay",
        upload_clauses=upload,
        best_upload_idx=0,
    )
    assert decision.outcome == "present"
    assert decision.method == "embedding"


def test_no_templates_is_noop():
    match, findings, note = match_and_detect(
        [UploadClause(id=1, text="x")],
        {1: np.array([1, 0, 0], dtype=np.float32)},
        templates=[],
    )
    assert match is None and findings == [] and note is None


_SYNTHETIC_REQ = {"MSA": {"use_general": False}}


def test_missing_clause_detected():
    loaded = _synthetic_msa()
    upload = [
        UploadClause(id=1, text="confidential info"),
        UploadClause(id=2, text="payment fees"),
    ]
    vecs = {
        1: np.array([0.98, 0.05, 0.0], dtype=np.float32),
        2: np.array([0.04, 0.97, 0.0], dtype=np.float32),
    }
    match, findings, note = match_and_detect(
        upload, vecs, templates=[loaded], requirements=_SYNTHETIC_REQ
    )
    assert match is not None
    assert match.missing_count == 1
    assert match.weak_count == 0
    assert len(findings) == 1
    assert findings[0].is_missing_clause
    assert not findings[0].is_weak_clause
    assert "Delaware" in findings[0].standard_reference
    assert note is not None


def test_all_present_yields_no_missing():
    loaded = _synthetic_msa()
    vecs = {
        1: np.array([1.0, 0.0, 0.0], dtype=np.float32),
        2: np.array([0.0, 1.0, 0.0], dtype=np.float32),
        3: np.array([0.0, 0.0, 1.0], dtype=np.float32),
    }
    upload = [UploadClause(id=i, text=f"c{i}") for i in vecs]
    match, findings, _ = match_and_detect(
        upload, vecs, templates=[loaded], requirements=_SYNTHETIC_REQ
    )
    assert match is not None
    assert findings == []


def test_centroid():
    m = np.eye(3, dtype=np.float32)
    c = _centroid(m)
    assert c is not None
    assert abs(float(np.linalg.norm(c)) - 1.0) < 0.01


def _synthetic_saas() -> LoadedTemplate:
    matrix = np.array([[0.0, 1.0, 0.0]], dtype=np.float32)
    clauses = [TemplateClauseRecord(heading="SLA", text="service levels")]
    return LoadedTemplate(
        id="t2",
        name="Synthetic SaaS",
        contract_type="SaaS Agreement",
        filename="saas.txt",
        created_at="2026-01-01T00:00:00Z",
        is_builtin=True,
        clauses=clauses,
        matrix=matrix,
        centroid=_centroid(matrix),
    )


def test_suggest_auto_fill_when_high_confidence():
    msa = _synthetic_msa()
    saas = _synthetic_saas()
    upload = [UploadClause(id=1, text="payment")]
    vecs = {1: np.array([0.0, 1.0, 0.0], dtype=np.float32)}
    suggestion = suggest_contract_type(upload, vecs, templates=[msa, saas])
    assert suggestion is not None
    assert suggestion.contract_type == "SaaS Agreement"
    assert suggestion.needs_confirmation is False


def test_suggest_needs_confirmation_when_low_confidence():
    msa = _synthetic_msa()
    upload = [UploadClause(id=1, text="x")]
    vecs = {1: np.array([0.5, 0.5, 0.0], dtype=np.float32)}
    suggestion = suggest_contract_type(upload, vecs, templates=[msa])
    assert suggestion is not None
    assert suggestion.needs_confirmation is True


def test_resolve_always_pauses_for_confirmation():
    msa = _synthetic_msa()
    saas = _synthetic_saas()
    upload = [UploadClause(id=1, text="payment")]
    vecs = {1: np.array([0.0, 1.0, 0.0], dtype=np.float32)}
    resolution = resolve_contract_type_for_analysis(
        user_selected_type=None,
        upload_clauses=upload,
        clause_vectors=vecs,
        company_id=1,
        requirements=_SYNTHETIC_REQ,
        templates=[msa, saas],
    )
    assert resolution.needs_pause is True
    assert resolution.contract_type is None
    assert resolution.suggestion is not None
    assert resolution.suggestion.contract_type == "SaaS Agreement"


def test_upload_hint_still_requires_confirmation():
    msa = _synthetic_msa()
    upload = [UploadClause(id=1, text="x")]
    vecs = {1: np.array([0.5, 0.5, 0.0], dtype=np.float32)}
    resolution = resolve_contract_type_for_analysis(
        user_selected_type="MSA",
        upload_clauses=upload,
        clause_vectors=vecs,
        company_id=1,
        requirements=_SYNTHETIC_REQ,
        templates=[msa],
    )
    assert resolution.needs_pause is True
    assert resolution.contract_type is None


def test_single_type_match_and_detect():
    loaded = _synthetic_msa()
    req = {"MSA": {"use_general": False, "custom_template_id": "t1"}}
    vecs = {
        1: np.array([1.0, 0.0, 0.0], dtype=np.float32),
        2: np.array([0.0, 1.0, 0.0], dtype=np.float32),
    }
    upload = [UploadClause(id=i, text=f"c{i}") for i in vecs]
    match, findings, note = match_and_detect(
        upload,
        vecs,
        contract_type="MSA",
        requirements=req,
        store=_FakeStore(loaded),
    )
    assert match is not None
    assert match.contract_type == "MSA"
    assert len(findings) == 1
    assert note is not None


def test_gray_band_missing_when_llm_disabled():
    loaded = _synthetic_msa()
    upload = [UploadClause(id=1, text="partial delaware mention")]
    vecs = {1: np.array([0.0, 0.0, 0.62], dtype=np.float32)}
    match, findings, _ = match_and_detect(
        upload, vecs, templates=[loaded], requirements=_SYNTHETIC_REQ
    )
    assert match is not None
    assert len(findings) == 3
    assert all(f.is_missing_clause for f in findings)


def test_cuad_label_shortcut_in_gray_band(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "template_cuad_label_confirm", True)
    loaded = _synthetic_msa()
    upload = [
        UploadClause(id=1, text="fees", label="Minimum Commitment"),
        UploadClause(id=2, text="law", label="Governing Law"),
    ]
    vecs = {
        1: np.array([0.05, 0.62, 0.0], dtype=np.float32),
        2: np.array([0.0, 0.05, 0.62], dtype=np.float32),
    }
    match, findings, _ = match_and_detect(
        upload, vecs, templates=[loaded], requirements=_SYNTHETIC_REQ
    )
    assert match is not None
    assert match.missing_count == 1
    assert "confidential" in findings[0].standard_reference.lower()


def test_gray_llm_absent_is_missing_even_when_sim_high(monkeypatch):
    from app.templates.coverage import resolve_clause_coverage

    def fake_absent(*_a, **_k):
        return "absent"

    monkeypatch.setattr("app.templates.coverage.adjudicate_coverage", fake_absent)
    upload = [UploadClause(id=1, text="personal data processing", heading="8. DATA")]
    decision = resolve_clause_coverage(
        best_sim=0.74,
        template_heading="5. DATA PROTECTION",
        template_text="Provider shall process personal data with security measures.",
        upload_clauses=upload,
        best_upload_idx=0,
    )
    assert decision.outcome == "missing"
    assert decision.method == "llm_absent"


def test_gray_llm_absent_stays_missing_when_sim_low(monkeypatch):
    from app.templates.coverage import resolve_clause_coverage

    def fake_absent(*_a, **_k):
        return "absent"

    monkeypatch.setattr("app.templates.coverage.adjudicate_coverage", fake_absent)
    upload = [UploadClause(id=1, text="vague mention", heading="Misc")]
    decision = resolve_clause_coverage(
        best_sim=0.56,
        template_heading="6. CONFIDENTIALITY",
        template_text="Each party shall protect confidential information.",
        upload_clauses=upload,
        best_upload_idx=0,
    )
    assert decision.outcome == "missing"
    assert decision.method == "llm_absent"


def test_llm_rerank_overrides_embedding_top(monkeypatch):
    from app.config import settings
    from app.templates.llm_type_suggest import TypeRerankResult

    monkeypatch.setattr(settings, "template_llm_type_suggest", True)

    def fake_rerank(**kwargs):
        return TypeRerankResult(
            contract_type="MSA",
            confidence=0.91,
            reason="Master services framework with recurring professional services.",
        )

    monkeypatch.setattr("app.templates.service.rerank_contract_type", fake_rerank)

    msa = _synthetic_msa()
    saas = _synthetic_saas()
    upload = [UploadClause(id=1, text="payment subscription cloud")]
    vecs = {1: np.array([0.0, 1.0, 0.0], dtype=np.float32)}
    suggestion = suggest_contract_type(upload, vecs, templates=[msa, saas])
    assert suggestion is not None
    assert suggestion.contract_type == "MSA"
    assert suggestion.suggest_method == "llm_rerank"
    assert suggestion.llm_reason is not None
    assert suggestion.close_call is True


def test_llm_rerank_low_confidence_needs_confirmation(monkeypatch):
    from app.config import settings
    from app.templates.llm_type_suggest import TypeRerankResult

    monkeypatch.setattr(settings, "template_llm_type_suggest", True)
    monkeypatch.setattr(settings, "template_llm_type_min_confidence", 0.80)

    def fake_rerank(**kwargs):
        return TypeRerankResult(
            contract_type="SaaS Agreement",
            confidence=0.55,
            reason="Thin excerpt; leaning SaaS from subscription language.",
        )

    monkeypatch.setattr("app.templates.service.rerank_contract_type", fake_rerank)

    msa = _synthetic_msa()
    saas = _synthetic_saas()
    upload = [UploadClause(id=1, text="payment")]
    vecs = {1: np.array([0.0, 1.0, 0.0], dtype=np.float32)}
    suggestion = suggest_contract_type(upload, vecs, templates=[msa, saas])
    assert suggestion is not None
    assert suggestion.needs_confirmation is True
    assert suggestion.llm_confidence == 0.55


def test_document_llm_coverage_path(monkeypatch):
    from app.templates.llm_template_coverage import TemplateClauseCoverage

    loaded = _synthetic_msa()

    def fake_assess(**kwargs):
        return [
            TemplateClauseCoverage(
                template_heading="Confidentiality",
                template_text="keep information confidential",
                status="present",
                severity="none",
                contract_sections=["1"],
            ),
            TemplateClauseCoverage(
                template_heading="Payment Terms",
                template_text="customer shall pay the fees",
                status="present",
                severity="none",
                contract_sections=["2"],
            ),
            TemplateClauseCoverage(
                template_heading="Governing Law",
                template_text="governed by the laws of Delaware",
                status="absent",
                severity="high",
                contract_sections=[],
                evidence=None,
                gap_note="No governing law clause found.",
                recommendation="Add governing law.",
            ),
        ]

    monkeypatch.setattr("app.templates.service.assess_template_coverage", fake_assess)

    upload = [UploadClause(id=1, text="confidential info")]
    vecs = {1: np.array([1.0, 0.0, 0.0], dtype=np.float32)}
    match, findings, note = match_and_detect(
        upload,
        vecs,
        contract_type="MSA",
        contract_text="Full contract text here.",
        contract_name="test.pdf",
        requirements={"MSA": {"use_general": False, "custom_template_id": "t1"}},
        store=_FakeStore(loaded),
    )
    assert match is not None
    assert match.missing_count == 1
    assert match.matched_clause_count == 2
    assert len(findings) == 1
    assert findings[0].is_missing_clause
    assert findings[0].coverage_evidence is None
    assert findings[0].contract_sections == []
    assert "document-level LLM" in (note or "")


def test_document_llm_thin_coverage_not_flagged(monkeypatch):
    from app.templates.llm_template_coverage import TemplateClauseCoverage

    loaded = _synthetic_msa()

    def fake_assess(**kwargs):
        return [
            TemplateClauseCoverage(
                template_heading="Confidentiality",
                template_text="keep information confidential",
                status="present",
                severity="none",
                contract_sections=["Section 4"],
                evidence="Brief confidentiality mention only.",
            ),
            TemplateClauseCoverage(
                template_heading="Payment Terms",
                template_text="customer shall pay the fees",
                status="present",
                severity="none",
                contract_sections=["2"],
            ),
            TemplateClauseCoverage(
                template_heading="Governing Law",
                template_text="governed by the laws of Delaware",
                status="present",
                severity="none",
                contract_sections=["3"],
            ),
        ]

    monkeypatch.setattr("app.templates.service.assess_template_coverage", fake_assess)

    upload = [UploadClause(id=1, text="confidential info")]
    vecs = {1: np.array([1.0, 0.0, 0.0], dtype=np.float32)}
    match, findings, _ = match_and_detect(
        upload,
        vecs,
        contract_type="MSA",
        contract_text="contract",
        requirements={"MSA": {"use_general": False, "custom_template_id": "t1"}},
        store=_FakeStore(loaded),
    )
    assert match is not None
    assert match.weak_count == 0
    assert match.missing_count == 0
    assert len(findings) == 0


def test_normalize_coverage_decision_weak_becomes_present():
    from app.templates.llm_template_coverage import (
        TemplateClauseCoverage,
        _normalize_coverage_decision,
    )

    row = TemplateClauseCoverage(
        template_heading="6. DATA PROTECTION",
        template_text="process personal data",
        status="present",
        severity="medium",
        contract_sections=["4.1"],
        gap_note="thin",
    )
    out = _normalize_coverage_decision(row)
    assert out.status == "present"
    assert out.gap_note is None


def test_normalize_coverage_decision_absent_with_sections_becomes_present():
    from app.templates.llm_template_coverage import (
        TemplateClauseCoverage,
        _normalize_coverage_decision,
    )

    row = TemplateClauseCoverage(
        template_heading="9. LIMITATION OF LIABILITY",
        template_text="cap liability",
        status="absent",
        severity="high",
        contract_sections=["Section 3"],
        gap_note=None,
    )
    out = _normalize_coverage_decision(row)
    assert out.status == "present"
    assert out.contract_sections == ["Section 3"]


def test_assess_single_clause_parses_item_response(monkeypatch):
    from app.templates.llm_template_coverage import assess_single_clause

    clause = TemplateClauseRecord(
        heading="14. DISPUTE RESOLUTION",
        text="Disputes go to arbitration.",
    )

    def fake_complete_json(system, prompt, **kwargs):
        return {
            "template_heading": "14. DISPUTE RESOLUTION",
            "status": "present",
            "severity": "none",
            "contract_sections": ["8.8"],
            "evidence": "Section 8.8 requires arbitration in Denver.",
            "gap_note": None,
            "recommendation": None,
        }

    monkeypatch.setattr("app.templates.llm_template_coverage.llm.complete_json", fake_complete_json)

    result = assess_single_clause(
        contract_type="Employment Agreement",
        contract_name="test.pdf",
        contract_text="8.8 All disputes shall be arbitrated in Denver.",
        template_name="Standard Employment Agreement",
        template_clause=clause,
        item_index=14,
        item_total=19,
    )

    assert result.status == "present"
    assert result.contract_sections == ["8.8"]


def test_sliding_windows_splits_long_contract():
    from app.config import get_settings
    from app.templates.llm_template_coverage import _sliding_windows

    cfg = get_settings()
    window = cfg.template_llm_coverage_window_chars
    overlap = cfg.template_llm_coverage_window_overlap

    text = "x" * 150000
    windows = _sliding_windows(text)
    assert len(windows) == 3
    assert len(windows[0]) == window
    assert len(windows[1]) == window
    assert len(windows[2]) == 150000 - (window - overlap) * 2
    assert windows[0][-overlap:] == windows[1][:overlap]


def test_assess_single_clause_sliding_window_stops_on_present(monkeypatch):
    from app.templates.llm_template_coverage import assess_single_clause

    clause = TemplateClauseRecord(
        heading="14. DISPUTE RESOLUTION",
        text="Disputes go to arbitration.",
    )
    calls: list[str] = []

    def fake_complete_json(system, prompt, **kwargs):
        if "MARKER-PRESENT" in prompt:
            calls.append("present")
            return {
                "template_heading": "14. DISPUTE RESOLUTION",
                "status": "present",
                "severity": "none",
                "contract_sections": ["12.1"],
                "evidence": "Section 12.1 requires arbitration.",
                "gap_note": None,
                "recommendation": None,
            }
        calls.append("absent")
        return {
            "template_heading": "14. DISPUTE RESOLUTION",
            "status": "absent",
            "severity": "medium",
            "contract_sections": [],
            "evidence": "Not found in this window.",
            "gap_note": "Missing arbitration clause.",
            "recommendation": "Add arbitration.",
        }

    monkeypatch.setattr("app.templates.llm_template_coverage.llm.complete_json", fake_complete_json)

    from app.config import get_settings

    window = get_settings().template_llm_coverage_window_chars
    filler = "a" * window
    contract_text = filler + "MARKER-PRESENT arbitration clause in Denver."

    result = assess_single_clause(
        contract_type="Employment Agreement",
        contract_name="long.pdf",
        contract_text=contract_text,
        template_name="Standard Employment Agreement",
        template_clause=clause,
    )

    assert result.status == "present"
    assert calls == ["absent", "present"]
    assert result.contract_sections == ["12.1"]


def test_assess_single_clause_sliding_window_all_absent(monkeypatch):
    from app.templates.llm_template_coverage import assess_single_clause

    clause = TemplateClauseRecord(
        heading="14. DISPUTE RESOLUTION",
        text="Disputes go to arbitration.",
    )
    calls = {"n": 0}

    def fake_complete_json(system, prompt, **kwargs):
        calls["n"] += 1
        return {
            "template_heading": "14. DISPUTE RESOLUTION",
            "status": "absent",
            "severity": "medium",
            "contract_sections": [],
            "evidence": "Not found.",
            "gap_note": "Missing arbitration clause.",
            "recommendation": "Add arbitration.",
        }

    monkeypatch.setattr("app.templates.llm_template_coverage.llm.complete_json", fake_complete_json)

    contract_text = "b" * 150000

    result = assess_single_clause(
        contract_type="Employment Agreement",
        contract_name="long.pdf",
        contract_text=contract_text,
        template_name="Standard Employment Agreement",
        template_clause=clause,
    )

    assert result.status == "absent"
    assert calls["n"] == 3


def test_assess_template_coverage_parallel(monkeypatch):
    from app.templates.llm_template_coverage import assess_template_coverage

    clauses = [
        TemplateClauseRecord(heading="12. TERMINATION", text="Either party may terminate."),
        TemplateClauseRecord(heading="13. SURVIVAL", text="Confidentiality survives."),
    ]
    calls = {"n": 0}

    def fake_assess_single_clause(**kwargs):
        calls["n"] += 1
        clause = kwargs["template_clause"]
        from app.templates.llm_template_coverage import TemplateClauseCoverage

        if "TERMINATION" in (clause.heading or ""):
            return TemplateClauseCoverage(
                template_heading=clause.heading or "",
                template_text=clause.text,
                status="present",
                severity="none",
                contract_sections=["4. Termination"],
            )
        return TemplateClauseCoverage(
            template_heading=clause.heading or "",
            template_text=clause.text,
            status="absent",
            severity="medium",
            contract_sections=[],
        )

    monkeypatch.setattr(
        "app.templates.llm_template_coverage.assess_single_clause",
        fake_assess_single_clause,
    )
    monkeypatch.setattr("app.templates.llm_template_coverage.llm.available", lambda: True)
    monkeypatch.setattr(
        "app.templates.llm_template_coverage.settings.template_llm_confirm",
        True,
    )

    results = assess_template_coverage(
        contract_type="Employment Agreement",
        contract_name="test.pdf",
        contract_text="Section 4 covers termination.",
        template_name="Standard Employment Agreement",
        template_clauses=clauses,
    )

    assert results is not None
    assert len(results) == 2
    assert calls["n"] == 2
    assert results[0].status == "present"
    assert results[1].status == "absent"


class _FakeStore:
    def __init__(self, template: LoadedTemplate):
        self._template = template

    def load_template(self, template_id: str):
        if template_id == self._template.id:
            return self._template
        return None
