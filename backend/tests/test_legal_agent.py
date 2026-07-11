"""Legal agent: policy template, agentic tools, and severity grading."""

from __future__ import annotations

from app.agents.registry import legal_tools
from app.config import get_settings
from app.core.templates import (
    DEFAULT_TEMPLATE,
    merge_with_default,
    section_to_policy_text,
)
from app.llm import prompts
from app.pipeline.domain_agents import analyze
from app.tools.severity import grade_legal_severity


def test_merge_legal_section_has_exactly_29_fields():
    stored = {
        "legal": {
            **DEFAULT_TEMPLATE["legal"],
            "liability_cap": {"label": "Old", "value": "stale", "guidance": "", "placeholder": ""},
        },
        "compliance": DEFAULT_TEMPLATE["compliance"],
        "financial": DEFAULT_TEMPLATE["financial"],
    }
    stored["legal"]["cap_on_liability"] = {
        **DEFAULT_TEMPLATE["legal"]["cap_on_liability"],
        "value": "kept value",
    }
    merged, changed = merge_with_default(stored)
    legal = merged["legal"]
    assert changed
    assert len(legal) == 29
    assert "liability_cap" not in legal
    assert legal["cap_on_liability"]["value"] == "kept value"


def test_policy_text_includes_only_filled_values():
    section = {k: {**v, "value": ""} for k, v in DEFAULT_TEMPLATE["legal"].items()}
    section["cap_on_liability"] = {
        **DEFAULT_TEMPLATE["legal"]["cap_on_liability"],
        "value": "Custom cap policy from portal.",
    }
    text = section_to_policy_text(section)
    assert "Custom cap policy from portal." in text
    assert "uncapped" not in text.lower() or "Custom cap" in text
    assert len(text.splitlines()) == 1


def test_policy_text_empty_when_no_values():
    section = {k: {**v, "value": ""} for k, v in DEFAULT_TEMPLATE["legal"].items()}
    assert section_to_policy_text(section) == ""


def test_analyze_without_llm_returns_no_risk_stub():
    finding = analyze("legal", "Cap on Liability", "Liability is capped at fees paid.", "Our cap policy.")
    assert finding["agent"] == "legal"
    assert finding["is_risk"] is False
    assert finding["severity"] == "none"


def test_agentic_legal_defaults_to_true():
    get_settings.cache_clear()
    assert get_settings().agentic_legal is True


def test_legal_tools_include_grade_legal_severity():
    names = {t.name for t in legal_tools()}
    assert "grade_legal_severity" in names
    assert "extract_thresholds" in names
    assert "search_policy" in names
    assert "percent" not in names


def test_legal_loop_prompt_includes_protocol_and_routing():
    tools_block = prompts.render_tool_catalog(legal_tools())
    system = prompts.legal_loop_system(tools_block)
    user = prompts.legal_loop_prompt(
        "Uncapped Liability",
        "Vendor liability is unlimited for all claims.",
        "- Uncapped Liability (CUAD) [General]: No uncapped general liability.",
        "(none yet)",
    )
    assert "grade_legal_severity" in system
    assert "PRIMARY legal reviewer" in user
    assert "Uncapped Liability" in user


def test_legal_prompt_includes_determinism_rules():
    text = prompts.legal_prompt(
        "IP Ownership Assignment",
        "Vendor retains all intellectual property in deliverables.",
        "- IP Ownership Assignment (CUAD) [General]: Customer owns bespoke work product.",
    )
    assert "DETERMINISM" in text
    assert "is_risk=false" in text


def test_grade_legal_severity_walkaway_is_high():
    result = grade_legal_severity(is_risk=True, walkaway=True)
    assert result["severity"] == "high"


def test_grade_legal_severity_irreversible_is_critical():
    result = grade_legal_severity(is_risk=True, irreversible=True)
    assert result["severity"] == "critical"


def test_grade_legal_severity_no_risk_is_none():
    result = grade_legal_severity(is_risk=False, walkaway=True)
    assert result["severity"] == "none"


def test_domain_system_legal_uses_legal_system():
    assert prompts.domain_system("legal") is prompts.LEGAL_SYSTEM
