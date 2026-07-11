from .bootstrap import seed_builtin_templates
from .chroma_store import get_template_store
from .models import LoadedTemplate, TemplateClauseRecord, TemplateSummary
from .resolve import resolve_active_templates
from .service import (
    ingest_template,
    ingest_text_template,
    match_and_detect,
    resolve_contract_type_for_analysis,
    resolve_template_for_type,
    suggest_contract_type,
)

__all__ = [
    "LoadedTemplate",
    "TemplateClauseRecord",
    "TemplateSummary",
    "get_template_store",
    "ingest_template",
    "ingest_text_template",
    "match_and_detect",
    "resolve_active_templates",
    "resolve_contract_type_for_analysis",
    "resolve_template_for_type",
    "seed_builtin_templates",
    "suggest_contract_type",
]
