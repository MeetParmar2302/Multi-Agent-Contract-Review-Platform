"""Agentic agent layer: tool registry, runtime, and the ReAct loop.

This is the only place an agentic agent runs the LLM. The model emits a
ToolCall each turn; the runtime executes the (pure, read-only) tool and feeds
the observation back until the model calls ``finish``.
"""
from __future__ import annotations

from .loop import run_compliance_agent, run_financial_agent, run_legal_agent

__all__ = ["run_compliance_agent", "run_financial_agent", "run_legal_agent"]
