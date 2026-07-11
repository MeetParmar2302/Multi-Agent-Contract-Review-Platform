"""Read builtin clause previews directly from sample files (no embeddings)."""

from __future__ import annotations

from ..config import BASE_DIR
from ..core.contract_types import BUILTIN_TEMPLATE_FILES, CONTRACT_TYPES
from ..pipeline.clause_splitter import split as split_clauses
from .bootstrap import _BUILTIN_IDS, _BUILTIN_NAMES

_SAMPLES_DIR = BASE_DIR / "samples" / "general_clauses"


def preview_builtin_clauses(contract_type: str) -> dict | None:
    """Return clause list for a contract type from on-disk sample templates."""
    if contract_type not in CONTRACT_TYPES:
        return None
    for filename, ct in BUILTIN_TEMPLATE_FILES.items():
        if ct != contract_type:
            continue
        path = _SAMPLES_DIR / filename
        if not path.exists():
            return None
        text = path.read_text(encoding="utf-8")
        clauses_raw, _ = split_clauses(text)
        return {
            "contract_type": contract_type,
            "template_id": _BUILTIN_IDS.get(contract_type, f"preview-{contract_type}"),
            "name": _BUILTIN_NAMES.get(contract_type, contract_type),
            "clauses": [
                {
                    "index": i,
                    "heading": c.get("heading"),
                    "text": (c.get("text") or "")[:400],
                }
                for i, c in enumerate(clauses_raw)
                if (c.get("text") or "").strip()
            ],
            "source": "sample_file",
        }
    return None
