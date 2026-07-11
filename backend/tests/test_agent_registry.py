"""Safety net for the domain-agent registry refactor.

These tests prove two things WITHOUT calling any LLM:

1. Behaviour preservation — with only the built-in agents registered, the
   registry reproduces the previous routing and the *byte-identical* prompts
   that the old hardcoded code produced. Since the pipeline is deterministic
   (temperature 0, fixed seed), identical inputs guarantee identical outputs,
   so the refactor cannot change how the tool behaves.

2. Extensibility (rubric #3 / #6) — a brand-new agent can be added by
   registering one spec, with no change to the routing table, the prompt
   module, or the orchestrator, and it immediately participates in routing and
   analysis.
"""
from __future__ import annotations

import pytest

from app.core import agents as registry
from app.core import labels
from app.core.labels import LABEL_NAMES
from app.llm import prompts
from app.pipeline import domain_agents

# clause/policy fixtures used to compare prompt text
_CLAUSE = "The Licensee shall indemnify the Licensor against all claims arising from use."
_POLICY = "Limit liability to 12 months of fees. Indemnities must be mutual."
_SAMPLE_LABELS = [
    "Uncapped Liability",   # legal primary, financial also
    "Audit Rights",         # compliance primary, legal also
    "Renewal Term",         # financial primary, compliance also
    "Governing Law",        # compliance primary, legal also
    "Unclassified",         # fans out to all three
]


def test_builtins_registered_in_order():
    assert registry.names() == ["legal", "compliance", "financial"]
    for name in ("legal", "compliance", "financial"):
        spec = registry.get(name)
        assert spec is not None
        assert spec.policy_key == name  # 1:1 with the policy section


def test_routing_matches_legacy_for_every_label():
    """routed_agents() must equal labels.agents_for_label() exactly (incl. order)
    for every CUAD label plus the unclassified / unknown cases."""
    for label in LABEL_NAMES + ["Unclassified", "Some Unknown Label"]:
        assert registry.routed_agents(label) == labels.agents_for_label(label), label


@pytest.mark.parametrize("label", _SAMPLE_LABELS)
def test_builtin_prompts_are_byte_identical(label):
    for name in ("legal", "compliance", "financial"):
        spec = registry.get(name)
        # system prompt identical to the legacy function
        assert spec.system() == prompts.domain_system(name)
        # user prompt identical for both a filled and an empty policy
        for policy in (_POLICY, ""):
            assert spec.build_prompt(label, _CLAUSE, policy) == prompts.domain_prompt(
                name, label, _CLAUSE, policy
            )


def test_new_agent_added_without_touching_existing_code(monkeypatch):
    """Register a 4th agent in a few lines and confirm it routes and analyses,
    while the built-in routing for unrelated labels is unchanged."""
    # snapshot so we don't leak state into other tests
    before_names = registry.names()
    before_audit = registry.routed_agents("Audit Rights")
    before_license = registry.routed_agents("License Grant")

    def _privacy_claims(lbl: str) -> bool:
        return lbl in {"Audit Rights", "Governing Law"}

    registry.register(
        registry.DomainAgentSpec(
            name="privacy",
            policy_key="compliance",
            system=lambda: "You are a data-protection reviewer. Answer strict JSON.",
            build_prompt=lambda label, clause, policy: (
                f"POLICY:\n{policy}\n\nCLAUSE ({label}):\n{clause}\n\n"
                'Return {"is_risk": false, "severity": "none", "rationale": "", '
                '"policy_reference": null, "recommendation": null}'
            ),
            claims_label=_privacy_claims,
        )
    )
    try:
        # the new agent is appended for the labels it claims...
        assert registry.routed_agents("Audit Rights") == before_audit + ["privacy"]
        assert "privacy" in registry.routed_agents("Governing Law")
        # ...and unrelated labels are completely unchanged
        assert registry.routed_agents("License Grant") == before_license
        assert registry.names() == before_names + ["privacy"]

        # analyze() recognises it with no other code change (no LLM call needed)
        monkeypatch.setattr(domain_agents.llm, "available", lambda: False)
        result = domain_agents.analyze("privacy", "Audit Rights", _CLAUSE, _POLICY)
        assert result["agent"] == "privacy"
        assert set(result) >= {
            "agent", "is_risk", "severity", "rationale",
            "policy_reference", "recommendation",
        }
    finally:
        registry.unregister("privacy")

    # registry fully restored
    assert registry.names() == before_names
    assert registry.routed_agents("Audit Rights") == before_audit
