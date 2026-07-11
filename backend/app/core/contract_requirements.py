"""Per-contract-type policy configuration (use general vs custom templates)."""

from __future__ import annotations

from copy import deepcopy

from .contract_types import CONTRACT_TYPES


def blank_contract_requirements() -> dict[str, dict]:
    return {
        ct: {"use_general": True, "custom_template_id": None, "custom_text": ""}
        for ct in CONTRACT_TYPES
    }


def merge_contract_requirements(existing: dict | None) -> dict[str, dict]:
    base = blank_contract_requirements()
    if not existing:
        return base
    for ct in CONTRACT_TYPES:
        if ct in existing and isinstance(existing[ct], dict):
            base[ct].update(existing[ct])
    return base


def get_requirements(sections: dict | None) -> dict[str, dict]:
    raw = (sections or {}).get("contract_requirements") or {}
    return merge_contract_requirements(raw)
