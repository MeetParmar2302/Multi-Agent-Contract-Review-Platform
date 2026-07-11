"""Compliance agent determinism settings and prompt guardrails."""

from __future__ import annotations

from app.config import get_settings
from app.llm import prompts


def test_policy_analysis_defaults_are_reproducible():
    get_settings.cache_clear()
    s = get_settings()
    assert s.policy_analysis_temperature == 0.0
    assert s.policy_analysis_seed == 42


def test_compliance_prompt_includes_determinism_rules():
    text = prompts.compliance_prompt(
        "Non-Compete",
        "Employee shall not compete for 24 months worldwide.",
        "- Non-Compete / Exclusivity [General]: Max 12 months.",
    )
    assert "DETERMINISM" in text
    assert "is_risk=false" in text


def test_unclassified_compliance_routing_is_strict():
    ctx = prompts._compliance_review_context("Unclassified")
    assert "is_risk=false" in ctx
    assert "plainly appears" in ctx
