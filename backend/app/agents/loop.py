"""Domain agent ReAct loops (legal, compliance, and financial).

Thought -> Action(tool) -> Observation, repeated until the model emits a
``finish`` action (or the step budget is exhausted, at which point we force a
final answer). Returns the same finding dict shape the single-shot agent
returns, so ``domain_agents.analyze`` can normalise it unchanged.
"""
from __future__ import annotations

import json
from collections.abc import Callable

from ..config import settings
from ..llm import client as llm
from ..llm import prompts
from . import registry, runtime

_FINDING_FIELDS = ("is_risk", "severity", "rationale", "policy_reference", "recommendation")


def _finalize(args: dict | None) -> dict | None:
    if not isinstance(args, dict):
        return None
    return {k: args.get(k) for k in _FINDING_FIELDS}


def _render_transcript(transcript: list[dict]) -> str:
    if not transcript:
        return "(none yet)"
    out = []
    for i, step in enumerate(transcript, 1):
        action = step.get("action", "(none)")
        args = step.get("args", {})
        try:
            args_s = json.dumps(args, default=str)
        except Exception:
            args_s = str(args)
        try:
            obs_s = json.dumps(step.get("observation", {}), default=str)
        except Exception:
            obs_s = str(step.get("observation"))
        thought = step.get("thought") or ""
        out.append(
            f"Step {i}:\n"
            f"  thought: {thought}\n"
            f"  action: {action}({args_s})\n"
            f"  observation: {obs_s}"
        )
    return "\n".join(out)


def _run_tool_agent(
    *,
    label: str,
    clause_text: str,
    policy_text: str,
    trace: list[dict] | None,
    tools: list,
    system: str,
    prompt_builder: Callable[..., str],
    llm_name: str,
    grade_action: str,
    on_step: Callable[[dict], None] | None = None,
) -> dict | None:
    """Shared ReAct loop for tool-using domain agents.

    ``on_step`` (when provided) is invoked with each step dict the moment it is
    produced, so callers can stream the agent's reasoning live instead of only
    after the whole loop finishes.
    """
    tindex = registry.tool_index(tools)
    ctx = {"label": label, "clause_text": clause_text, "policy_text": policy_text}

    transcript: list[dict] = []
    cache: dict[str, dict] = {}
    seen: set[str] = set()
    max_steps = max(1, int(settings.agentic_max_steps))
    graded: dict[str, str | None] = {"severity": None}

    def _record(step: dict) -> None:
        if trace is not None:
            trace.append(step)
        if on_step is not None:
            try:
                on_step(step)
            except Exception:
                pass

    def _call(*, must_finish: bool) -> dict | None:
        prompt = prompt_builder(
            label, clause_text, policy_text,
            _render_transcript(transcript),
            must_finish=must_finish,
        )
        data = llm.complete_json(
            system, prompt,
            name=llm_name,
            temperature=settings.policy_analysis_temperature,
            seed=settings.policy_analysis_seed,
        )
        return data if isinstance(data, dict) else None

    def _finish(args: dict | None) -> dict | None:
        finding = _finalize(args)
        if finding and graded["severity"] and finding.get("is_risk"):
            finding["severity"] = graded["severity"]
        return finding

    for _ in range(max_steps):
        data = _call(must_finish=False)
        if data is None:
            step = {"action": "(parse-error)", "args": {},
                    "observation": {"error": "model did not return JSON"}}
            transcript.append(step)
            _record(step)
            continue

        action = (data.get("action") or "").strip()
        args = data.get("args") if isinstance(data.get("args"), dict) else {}

        if action == "finish":
            _record({"thought": data.get("thought"), "action": "finish",
                     "args": args, "observation": None})
            return _finish(args)

        key = runtime.cache_key(action, args)
        if key in seen:
            step = {"thought": data.get("thought"), "action": action,
                    "args": args, "observation": {"note": "duplicate call — finishing"}}
            transcript.append(step)
            _record(step)
            break
        seen.add(key)

        observation = runtime.execute(tindex, action, args, ctx, cache)
        if action == grade_action and isinstance(observation, dict):
            sev = observation.get("severity")
            if sev:
                graded["severity"] = sev
        step = {
            "thought": data.get("thought"),
            "action": action or "(missing)",
            "args": args,
            "observation": observation,
        }
        transcript.append(step)
        _record(step)

    data = _call(must_finish=True)
    if data is None:
        return None
    if (data.get("action") or "").strip() == "finish":
        _record({"thought": data.get("thought"), "action": "finish",
                 "args": data.get("args") or {}, "observation": None})
        return _finish(data.get("args"))
    _record({"thought": data.get("thought"), "action": "finish",
             "args": data, "observation": None})
    return _finish(data)


def run_financial_agent(
    label: str,
    clause_text: str,
    policy_text: str,
    *,
    trace: list[dict] | None = None,
    on_step: Callable[[dict], None] | None = None,
) -> dict | None:
    """Run the tool-using financial agent. Returns a finding dict or None."""
    tools = registry.financial_tools()
    system = prompts.financial_loop_system(prompts.render_tool_catalog(tools))
    return _run_tool_agent(
        label=label,
        clause_text=clause_text,
        policy_text=policy_text,
        trace=trace,
        tools=tools,
        system=system,
        prompt_builder=prompts.financial_loop_prompt,
        llm_name="agent-financial",
        grade_action="grade_severity",
        on_step=on_step,
    )


def run_compliance_agent(
    label: str,
    clause_text: str,
    policy_text: str,
    *,
    trace: list[dict] | None = None,
    on_step: Callable[[dict], None] | None = None,
) -> dict | None:
    """Run the tool-using compliance agent. Returns a finding dict or None."""
    tools = registry.compliance_tools()
    system = prompts.compliance_loop_system(prompts.render_tool_catalog(tools))
    return _run_tool_agent(
        label=label,
        clause_text=clause_text,
        policy_text=policy_text,
        trace=trace,
        tools=tools,
        system=system,
        prompt_builder=prompts.compliance_loop_prompt,
        llm_name="agent-compliance",
        grade_action="grade_compliance_severity",
        on_step=on_step,
    )


def run_legal_agent(
    label: str,
    clause_text: str,
    policy_text: str,
    *,
    trace: list[dict] | None = None,
    on_step: Callable[[dict], None] | None = None,
) -> dict | None:
    """Run the tool-using legal agent. Returns a finding dict or None."""
    tools = registry.legal_tools()
    system = prompts.legal_loop_system(prompts.render_tool_catalog(tools))
    return _run_tool_agent(
        label=label,
        clause_text=clause_text,
        policy_text=policy_text,
        trace=trace,
        tools=tools,
        system=system,
        prompt_builder=prompts.legal_loop_prompt,
        llm_name="agent-legal",
        grade_action="grade_legal_severity",
        on_step=on_step,
    )
