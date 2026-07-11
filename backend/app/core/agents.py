"""Domain-agent registry — the single place that defines which review agents
exist and how each one behaves.

Why this exists
---------------
Adding a new domain agent used to require touching several files (the routing
table, the prompt module, the orchestrator). This registry makes agents
*swappable*: a new agent is added by registering one ``DomainAgentSpec`` and
nothing else changes. The orchestrator and ``domain_agents.analyze`` iterate the
registry instead of a hardcoded list.

Behaviour preservation
-----------------------
The three built-in agents (legal, compliance, financial) are registered here as
thin wrappers around the existing prompt functions in ``app.llm.prompts`` and
the existing routing in ``app.core.labels``. With no extra agents registered,
``routed_agents`` and the built-in specs reproduce the previous behaviour
exactly (verified by ``tests/test_agent_registry.py``). Registering a new agent
only *adds* work; it never alters how the built-in three run.

Adding an agent (example — under 30 lines, no other file touched)
-----------------------------------------------------------------
    from app.core import agents
    from app.core.labels import get_label

    def _privacy_claims(label: str) -> bool:
        # review data-protection-relevant clauses
        return label in {"Audit Rights", "Governing Law"}

    agents.register(agents.DomainAgentSpec(
        name="privacy",
        policy_key="compliance",          # which Policy Portal section it reads
        system=lambda: "You are a data-protection reviewer...",
        build_prompt=lambda label, clause, policy: f"Policy:\\n{policy}\\n\\n"
            f"Clause ({label}):\\n{clause}\\n\\nReturn STRICT JSON "
            '{"is_risk": bool, "severity": "...", "rationale": "...", '
            '"policy_reference": "...", "recommendation": "..."}',
        claims_label=_privacy_claims,
    ))
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import labels
from ..llm import prompts


@dataclass(frozen=True)
class DomainAgentSpec:
    """Everything the pipeline needs to run one domain agent.

    name         unique agent id (also the Langfuse trace name `agent-<name>`)
    policy_key   which PolicyTemplate.sections key supplies this agent's policy
    system       callable returning the agent's system prompt
    build_prompt callable (label, clause_text, policy_text) -> user prompt
    claims_label callable (cuad_label) -> bool: does this agent review the clause?
    """

    name: str
    policy_key: str
    system: Callable[[], str]
    build_prompt: Callable[[str, str, str], str]
    claims_label: Callable[[str], bool]


_REGISTRY: dict[str, DomainAgentSpec] = {}
_ORDER: list[str] = []

# The agents that ship with the product. Their routing comes from
# core.labels (unchanged), so order and membership match the original behaviour.
BUILTIN_NAMES: tuple[str, ...] = ("legal", "compliance", "financial")


def register(spec: DomainAgentSpec) -> None:
    """Add (or replace) an agent. Registration order is preserved."""
    if spec.name not in _REGISTRY:
        _ORDER.append(spec.name)
    _REGISTRY[spec.name] = spec


def unregister(name: str) -> None:
    """Remove an agent (used by tests; harmless in production)."""
    if name in _REGISTRY:
        del _REGISTRY[name]
        _ORDER.remove(name)


def get(name: str) -> DomainAgentSpec | None:
    return _REGISTRY.get(name)


def names() -> list[str]:
    return list(_ORDER)


def all_specs() -> list[DomainAgentSpec]:
    return [_REGISTRY[n] for n in _ORDER]


def routed_agents(label: str) -> list[str]:
    """Agents that should review a clause carrying this CUAD label.

    The built-in routing from ``labels.agents_for_label`` is returned first and
    unchanged (same membership, same order). Any *additional* registered agents
    whose ``claims_label`` matches are appended. With only the built-ins
    registered, this equals ``labels.agents_for_label(label)`` exactly.
    """
    base = labels.agents_for_label(label)
    base_set = set(base)
    builtin = set(BUILTIN_NAMES)
    extra = [
        spec.name
        for spec in all_specs()
        if spec.name not in builtin
        and spec.name not in base_set
        and spec.claims_label(label)
    ]
    return base + extra


# --------------------------------------------------------------------------- #
# Built-in agents: thin wrappers around the existing prompt + routing logic.   #
# Lambdas are bound late via default args to capture each name correctly.      #
# --------------------------------------------------------------------------- #
def _builtin_claims(agent_name: str) -> Callable[[str], bool]:
    return lambda label, _n=agent_name: _n in labels.agents_for_label(label)


def _register_builtins() -> None:
    for name in BUILTIN_NAMES:
        register(
            DomainAgentSpec(
                name=name,
                policy_key=name,  # legal/compliance/financial map 1:1 to a section
                system=(lambda _n=name: prompts.domain_system(_n)),
                build_prompt=(
                    lambda label, clause, policy, _n=name: prompts.domain_prompt(
                        _n, label, clause, policy
                    )
                ),
                claims_label=_builtin_claims(name),
            )
        )


_register_builtins()
