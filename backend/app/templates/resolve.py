"""Resolve which templates participate in matching for a company."""

from __future__ import annotations

from ..core.contract_requirements import get_requirements
from .chroma_store import TemplateChromaStore, get_template_store
from .models import LoadedTemplate


def resolve_active_templates(
    company_id: int,
    sections: dict | None,
    store: TemplateChromaStore | None = None,
) -> list[LoadedTemplate]:
    """Builtins always in pool; company customs included when configured."""
    st = store or get_template_store()
    req = get_requirements(sections)
    pool = st.load_all_embedded(
        company_id=company_id,
        include_builtins=True,
        include_company_custom=True,
    )
    # Ensure custom templates for types with use_general=False are present
    custom_ids = {
        r.get("custom_template_id")
        for r in req.values()
        if not r.get("use_general", True) and r.get("custom_template_id")
    }
    existing = {t.id for t in pool}
    for tid in custom_ids:
        if tid and tid not in existing:
            loaded = st.load_template(tid)
            if loaded and loaded.embedded:
                pool.append(loaded)
    return pool
