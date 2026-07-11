"""Tool registry: declarative catalog the agent can call.

Each Tool wraps a pure function from ``app.tools``. The ``fn`` signature is
``fn(args: dict, ctx: dict) -> dict`` where ``ctx`` is read-only context
(clause text, policy text, label). Tools pull what they need from ``args`` and
``ctx`` so the model only has to supply the data it actually knows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..tools import compliance, compute, policy, retrieval, severity


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: dict[str, str]  # arg name -> short description (for the catalog)
    fn: Callable[[dict, dict], dict]
    required: tuple[str, ...] = field(default_factory=tuple)


# --- tool wrappers: (args, ctx) -> observation dict ------------------------- #

def _percent(args: dict, ctx: dict) -> dict:
    return compute.percent(args.get("part"), args.get("whole"))


def _compare(args: dict, ctx: dict) -> dict:
    return compute.compare(args.get("value"), args.get("threshold"), args.get("op", "gt"))


def _date_diff(args: dict, ctx: dict) -> dict:
    return compute.date_diff(args.get("start"), args.get("end"))


def _search_cuad(args: dict, ctx: dict) -> dict:
    return retrieval.search_cuad(args.get("query", ""), args.get("k", 3))


def _search_policy(args: dict, ctx: dict) -> dict:
    return retrieval.search_policy(args.get("query", ""), ctx.get("policy_text", ""))


def _extract_thresholds(args: dict, ctx: dict) -> dict:
    return policy.extract_thresholds(ctx.get("policy_text", ""))


def _grade_severity(args: dict, ctx: dict) -> dict:
    return severity.grade_severity(
        is_risk=args.get("is_risk", True),
        walkaway=args.get("walkaway", False),
        exposure_unbounded=args.get("exposure_unbounded", False),
        exceeds_ratio=args.get("exceeds_ratio"),
        partial_gap=args.get("partial_gap", False),
        minor=args.get("minor", False),
    )


def _grade_legal_severity(args: dict, ctx: dict) -> dict:
    return severity.grade_legal_severity(
        is_risk=args.get("is_risk", True),
        walkaway=args.get("walkaway", False),
        irreversible=args.get("irreversible", False),
        material_breach=args.get("material_breach", False),
        exceeds_ratio=args.get("exceeds_ratio"),
        partial_gap=args.get("partial_gap", False),
        minor=args.get("minor", False),
    )


# --- financial agent's tool set --------------------------------------------- #

FINANCIAL_TOOLS: list[Tool] = [
    Tool(
        name="percent",
        description="Compute part/whole as a ratio and percentage (e.g. upfront % of total fee).",
        args={"part": "numerator amount", "whole": "denominator amount"},
        required=("part", "whole"),
        fn=_percent,
    ),
    Tool(
        name="compare",
        description="Compare a value against a threshold. op is one of gt, ge, lt, le, eq.",
        args={"value": "number", "threshold": "number", "op": "comparison operator"},
        required=("value", "threshold"),
        fn=_compare,
    ),
    Tool(
        name="date_diff",
        description="Days between two dates (end - start); accepts 'February 1, 2010' or YYYY-MM-DD.",
        args={"start": "start date", "end": "end date"},
        required=("start", "end"),
        fn=_date_diff,
    ),
    Tool(
        name="extract_thresholds",
        description="List the concrete numeric limits (%, days, months, multipliers) stated in the financial policy block.",
        args={},
        fn=_extract_thresholds,
    ),
    Tool(
        name="search_policy",
        description="Return the financial-policy lines that mention the given terms (re-read the real policy).",
        args={"query": "keywords to find in the policy"},
        required=("query",),
        fn=_search_policy,
    ),
    Tool(
        name="search_cuad",
        description="Retrieve up to k similar labelled CUAD clauses for context.",
        args={"query": "text to search for", "k": "number of results (1-5)"},
        required=("query",),
        fn=_search_cuad,
    ),
    Tool(
        name="grade_severity",
        description=(
            "Deterministically map your grounded signals to a severity. Call this "
            "right before finish and copy its 'severity' into your finish args."
        ),
        args={
            "is_risk": "true if this is a risk",
            "walkaway": "true if the clause matches a policy walk-away trigger",
            "exposure_unbounded": "true if exposure is uncapped/irreversible",
            "exceeds_ratio": "value/limit ratio when a numeric limit is exceeded (e.g. 1.87), else omit",
            "partial_gap": "true if modest deviation / ambiguous / partially-missing protection",
            "minor": "true if a minor deviation with small cash impact",
        },
        required=("is_risk",),
        fn=_grade_severity,
    ),
]


def financial_tools() -> list[Tool]:
    return list(FINANCIAL_TOOLS)


# --- compliance agent tool wrappers ----------------------------------------- #

def _extract_compliance_limits(args: dict, ctx: dict) -> dict:
    return compliance.extract_compliance_limits(ctx.get("policy_text", ""))


def _get_policy_field(args: dict, ctx: dict) -> dict:
    return compliance.get_policy_field(ctx.get("policy_text", ""), args.get("field_label", ""))


def _parse_clause_durations(args: dict, ctx: dict) -> dict:
    return compliance.parse_clause_durations(ctx.get("clause_text", ""))


def _check_keywords(args: dict, ctx: dict) -> dict:
    return compliance.check_keywords(ctx.get("clause_text", ""), args.get("keywords", []))


def _policy_has_forbidden(args: dict, ctx: dict) -> dict:
    return compliance.policy_has_forbidden(ctx.get("policy_text", ""))


def _grade_compliance_severity(args: dict, ctx: dict) -> dict:
    return compliance.grade_compliance_severity(
        is_risk=args.get("is_risk", True),
        regulatory_breach=args.get("regulatory_breach", False),
        prohibited_transfer=args.get("prohibited_transfer", False),
        sanctions_gap=args.get("sanctions_gap", False),
        walkaway=args.get("walkaway", False),
        far_beyond_limit=args.get("far_beyond_limit", False),
        exceeds_ratio=args.get("exceeds_ratio"),
        partial_gap=args.get("partial_gap", False),
        minor=args.get("minor", False),
    )


COMPLIANCE_TOOLS: list[Tool] = [
    Tool(
        name="get_policy_field",
        description=(
            "Return the compliance-policy line(s) for a named Policy Portal field "
            "(e.g. 'Non-Compete / Exclusivity', 'Audit Rights')."
        ),
        args={"field_label": "exact policy field label from the compliance tab"},
        required=("field_label",),
        fn=_get_policy_field,
    ),
    Tool(
        name="extract_compliance_limits",
        description=(
            "List concrete numeric limits in the compliance policy (notice days, "
            "covenant months, percents, multipliers)."
        ),
        args={},
        fn=_extract_compliance_limits,
    ),
    Tool(
        name="parse_clause_durations",
        description=(
            "Extract months, days, years, geographic scope, and audit mentions "
            "from the clause text."
        ),
        args={},
        fn=_parse_clause_durations,
    ),
    Tool(
        name="compare",
        description="Compare a clause value against a policy limit. op is one of gt, ge, lt, le, eq.",
        args={"value": "number", "threshold": "number", "op": "comparison operator"},
        required=("value", "threshold"),
        fn=_compare,
    ),
    Tool(
        name="date_diff",
        description="Days between two dates (end - start); accepts 'February 1, 2010' or YYYY-MM-DD.",
        args={"start": "start date", "end": "end date"},
        required=("start", "end"),
        fn=_date_diff,
    ),
    Tool(
        name="check_keywords",
        description=(
            "Check whether required terms (from policy) appear in the clause — "
            "for missing DPA, anti-corruption, or sanctions obligations."
        ),
        args={"keywords": "list of terms, or comma-separated string"},
        required=("keywords",),
        fn=_check_keywords,
    ),
    Tool(
        name="search_policy",
        description="Return compliance-policy lines that mention the given terms.",
        args={"query": "keywords to find in the policy"},
        required=("query",),
        fn=_search_policy,
    ),
    Tool(
        name="search_cuad",
        description=(
            "Retrieve up to k similar labelled CUAD clauses for compliance context "
            "(Unclassified labels only — when the applicable policy field is unclear)."
        ),
        args={"query": "text to search for", "k": "number of results (1-5)"},
        required=("query",),
        fn=_search_cuad,
    ),
    Tool(
        name="policy_has_forbidden",
        description=(
            "Detect walk-away / prohibited / must-not language in the policy block "
            "for the applicable field."
        ),
        args={},
        fn=_policy_has_forbidden,
    ),
    Tool(
        name="grade_compliance_severity",
        description=(
            "Deterministically map grounded compliance signals to a severity. Call "
            "right before finish and copy its 'severity' into your finish args."
        ),
        args={
            "is_risk": "true if this is a compliance risk",
            "regulatory_breach": "true for material regulatory breach",
            "prohibited_transfer": "true for prohibited cross-border data transfer",
            "sanctions_gap": "true if sanctions / FCPA warranty is missing or breached",
            "walkaway": "true if clause matches a policy walk-away / reject trigger",
            "far_beyond_limit": "true if covenant scope/duration far exceeds policy",
            "exceeds_ratio": "clause value ÷ policy limit when exceeded (e.g. 24÷12=2.0)",
            "partial_gap": "true for modest deviation / ambiguous / partial breach",
            "minor": "true for minor deviation unlikely to cause breach",
        },
        required=("is_risk",),
        fn=_grade_compliance_severity,
    ),
]


def compliance_tools() -> list[Tool]:
    return list(COMPLIANCE_TOOLS)


# --- legal agent's tool set ------------------------------------------------- #

LEGAL_TOOLS: list[Tool] = [
    Tool(
        name="extract_thresholds",
        description="List the concrete numeric limits (%, days, months) stated in the legal policy block.",
        args={},
        fn=_extract_thresholds,
    ),
    Tool(
        name="compare",
        description="Compare a clause value against a policy threshold. op is one of gt, ge, lt, le, eq.",
        args={"value": "number", "threshold": "number", "op": "comparison operator"},
        required=("value", "threshold"),
        fn=_compare,
    ),
    Tool(
        name="date_diff",
        description="Days between two dates (end - start); accepts 'February 1, 2010' or YYYY-MM-DD.",
        args={"start": "start date", "end": "end date"},
        required=("start", "end"),
        fn=_date_diff,
    ),
    Tool(
        name="search_policy",
        description="Return the legal-policy lines that mention the given terms (re-read the real policy).",
        args={"query": "keywords to find in the policy"},
        required=("query",),
        fn=_search_policy,
    ),
    Tool(
        name="search_cuad",
        description="Retrieve up to k similar labelled CUAD clauses for legal context.",
        args={"query": "text to search for", "k": "number of results (1-5)"},
        required=("query",),
        fn=_search_cuad,
    ),
    Tool(
        name="grade_legal_severity",
        description=(
            "Deterministically map your grounded legal signals to a severity. Call this "
            "right before finish and copy its 'severity' into your finish args."
        ),
        args={
            "is_risk": "true if this is a legal risk",
            "walkaway": "true if the clause matches a policy walk-away trigger",
            "irreversible": "true for uncapped liability, vendor-owned bespoke IP, broad covenant not to sue",
            "material_breach": "true for a clear conflict with a stated policy rule",
            "exceeds_ratio": "clause value / policy limit when a numeric limit is exceeded, else omit",
            "partial_gap": "true if ambiguous wording or partially-missing legal protection",
            "minor": "true if a minor deviation with limited legal impact",
        },
        required=("is_risk",),
        fn=_grade_legal_severity,
    ),
]


def legal_tools() -> list[Tool]:
    return list(LEGAL_TOOLS)


def tool_index(tools: list[Tool]) -> dict[str, Tool]:
    return {t.name: t for t in tools}
