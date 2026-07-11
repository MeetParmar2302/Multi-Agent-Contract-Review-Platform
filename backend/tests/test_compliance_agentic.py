"""Compliance agentic tools and prompt wiring."""

from __future__ import annotations

from app.agents.registry import compliance_tools
from app.config import get_settings
from app.llm import prompts
from app.tools import compliance


def test_agentic_compliance_defaults_off():
    get_settings.cache_clear()
    s = get_settings()
    assert s.agentic_compliance is False


def test_compliance_tools_include_domain_helpers():
    names = {t.name for t in compliance_tools()}
    assert "get_policy_field" in names
    assert "parse_clause_durations" in names
    assert "search_cuad" in names
    assert "grade_compliance_severity" in names
    assert "grade_compliance_severity" not in {t.name for t in __import__(
        "app.agents.registry", fromlist=["financial_tools"]
    ).financial_tools()}


def test_get_policy_field_matches_label():
    policy = "- Non-Compete / Exclusivity [General]: Max 12 months.\n- Audit Rights [General]: Once per year."
    out = compliance.get_policy_field(policy, "Non-Compete / Exclusivity")
    assert out["found"] is True
    assert "12 months" in out["lines"][0]


def test_parse_clause_durations_extracts_months_and_scope():
    out = compliance.parse_clause_durations(
        "Employee shall not compete for 24 months worldwide."
    )
    assert out["months_total"] == 24.0
    assert out["scope"] == "worldwide"


def test_grade_compliance_severity_critical_for_sanctions_gap():
    out = compliance.grade_compliance_severity(is_risk=True, sanctions_gap=True)
    assert out["severity"] == "critical"


def test_compare_duration_against_policy_limit():
    clause = compliance.parse_clause_durations("Notice period of 30 days required.")
    assert clause["max_days"] == 30.0
    sev = compliance.grade_compliance_severity(
        is_risk=True,
        exceeds_ratio=30 / 60,
        partial_gap=True,
    )
    assert sev["severity"] == "medium"


def test_compliance_loop_system_includes_fixed_procedure():
    tools = compliance_tools()
    text = prompts.compliance_loop_system(prompts.render_tool_catalog(tools))
    assert "get_policy_field" in text
    assert "search_cuad" in text
    assert "Unclassified" in text
    assert "grade_compliance_severity" in text
    assert "COMPLIANCE POLICY" not in text  # system only; clause goes in user prompt


def test_compliance_loop_prompt_includes_routing():
    text = prompts.compliance_loop_prompt(
        "Non-Compete",
        "Employee shall not compete for 24 months.",
        "- Non-Compete / Exclusivity [General]: Max 12 months.",
        "(none yet)",
    )
    assert "Non-Compete" in text
    assert "DETERMINISM" not in text  # lives in system prompt
