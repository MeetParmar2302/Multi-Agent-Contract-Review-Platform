"""Tool layer for agentic agents.

Every tool is a PURE, READ-ONLY function: given JSON-able args (and an optional
read-only context dict) it returns a JSON-able observation. Tools never call the
LLM, never write to the DB, and never touch the network beyond the local vector
store. This keeps the agent loop grounded, testable, and as deterministic as the
underlying data.
"""
from __future__ import annotations

from . import compute, policy, retrieval, severity

__all__ = ["compute", "policy", "retrieval", "severity"]
