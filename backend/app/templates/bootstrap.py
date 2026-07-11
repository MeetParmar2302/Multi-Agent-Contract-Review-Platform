"""Seed builtin general clause templates from sample files."""

from __future__ import annotations

from ..config import BASE_DIR
from ..core.contract_types import BUILTIN_TEMPLATE_FILES
from .chroma_store import get_template_store
from .service import ingest_text_template

_SAMPLES_DIR = BASE_DIR / "samples" / "general_clauses"

# Stable IDs so re-seed is idempotent.
_BUILTIN_IDS = {
    "NDA": "builtin-nda",
    "MSA": "builtin-msa",
    "SaaS Agreement": "builtin-saas",
    "Employment Agreement": "builtin-employ",
    "Service Agreement": "builtin-service",
    "Lease Agreement": "builtin-lease",
    "License Agreement": "builtin-license",
    "Vendor Agreement": "builtin-vendor",
    "Sponsorship Agreement": "builtin-sponsorship",
}

_BUILTIN_NAMES = {
    "NDA": "Standard Mutual NDA",
    "MSA": "Standard MSA",
    "SaaS Agreement": "Standard SaaS Agreement",
    "Employment Agreement": "Standard Employment Agreement",
    "Service Agreement": "Standard Service Agreement",
    "Lease Agreement": "Standard Lease Agreement",
    "License Agreement": "Standard Software License",
    "Vendor Agreement": "Standard Vendor Supply",
    "Sponsorship Agreement": "Standard Sponsorship Agreement",
}


def seed_builtin_templates() -> int:
    store = get_template_store()
    seeded = 0
    for filename, contract_type in BUILTIN_TEMPLATE_FILES.items():
        existing = store.meta.builtin_for_type(contract_type)
        if existing is not None:
            loaded = store.load_template(existing["id"])
            if loaded.clauses and loaded.embedded:
                continue
        path = _SAMPLES_DIR / filename
        if not path.exists():
            print(f"[templates] sample file missing: {path}")
            continue
        text = path.read_text(encoding="utf-8")
        try:
            ingest_text_template(
                _BUILTIN_NAMES.get(contract_type, contract_type),
                contract_type,
                filename,
                text,
                is_builtin=True,
                template_id=_BUILTIN_IDS.get(contract_type),
                store=store,
            )
            seeded += 1
        except Exception as exc:
            print(f"[templates] failed to seed {contract_type}: {exc}")
    return seeded
