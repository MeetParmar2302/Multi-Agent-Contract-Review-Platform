"""Observability info for the admin UI (Langfuse dashboard embed + LLM status)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..config import get_settings
from ..llm import client as llm
from ..models import User

router = APIRouter(prefix="/api/observability", tags=["observability"])


@router.get("/traces")
def traces(_: User = Depends(get_current_user)) -> dict:
    """Recent Langfuse traces + aggregate metrics, fetched via API so the tool
    renders its own dashboard (Langfuse Cloud can't be shown in an iframe)."""
    get_settings.cache_clear()
    if not get_settings().langfuse_enabled:
        return {"enabled": False, "traces": [], "stats": {}, "error": None}
    from ..core import observability as obs

    result = obs.fetch_dashboard(30, 200)
    return {"enabled": True, **result}


@router.get("/traces/{trace_id}")
def trace_detail(trace_id: str, _: User = Depends(get_current_user)) -> dict:
    """Observations for one trace (drill-down)."""
    get_settings.cache_clear()
    if not get_settings().langfuse_enabled:
        return {"observations": [], "error": "Langfuse not configured"}
    from ..core import observability as obs

    return obs.fetch_trace_observations(trace_id)


@router.get("/info")
def info(_: User = Depends(get_current_user)) -> dict:
    get_settings.cache_clear()
    cfg = get_settings()
    return {
        "langfuse_enabled": cfg.langfuse_enabled,
        "langfuse_dashboard_url": cfg.langfuse_dashboard_url_resolved,
        "llm_primary": cfg.llm_primary,
        "llm_active_provider": llm.active_provider(),
        "openai_model": cfg.openai_model,
        "openai_base_url": cfg.openai_base_url,
        "openai_configured": cfg.openai_configured,
        "groq_model": cfg.groq_model,
        "gemini_model": cfg.gemini_model,
        "ollama_enabled": cfg.ollama,
        "ollama_fast": cfg.ollama_fast,
        "ollama_model": cfg.ollama_model,
        "ollama_fast_model": cfg.ollama_fast_model,
        "effective_ollama_model": cfg.effective_ollama_model,
        "ollama_host": cfg.ollama_host,
        "groq_configured": bool(cfg.groq_api_key),
        "gemini_configured": bool(cfg.gemini_api_key),
        "ollama_configured": cfg.ollama_configured,
        "dots_ocr_configured": bool(cfg.dots_ocr_url),
        "embedding_model": cfg.embedding_model,
        "template_llm_coverage_window_chars": cfg.template_llm_coverage_window_chars,
        "template_llm_coverage_window_overlap": cfg.template_llm_coverage_window_overlap,
        "rag_top_k": cfg.rag_top_k,
        "rag_confidence_threshold": cfg.rag_confidence_threshold,
    }
