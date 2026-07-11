"""FastAPI application entrypoint."""
from __future__ import annotations

from . import bootstrap

bootstrap.install()  # must run before networked libs (truststore for TLS)

import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings, settings
from .db import init_db
from .routers import auth, chat, contracts, observability, policies, templates

app = FastAPI(title="Contract Review Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(policies.router)
app.include_router(templates.router)
app.include_router(contracts.router)
app.include_router(chat.router)
app.include_router(chat.general_router)
app.include_router(observability.router)


@app.on_event("startup")
def on_startup() -> None:
    get_settings.cache_clear()
    init_db()

    def _warm() -> None:
        try:
            from .templates import seed_builtin_templates

            n = seed_builtin_templates()
            if n:
                print(f"[startup] seeded {n} builtin template(s)")
        except Exception as exc:
            print(f"[startup] builtin template seed failed: {exc}")

        try:
            from .rag import store

            store.ensure_seeded()
        except Exception as exc:
            print(f"[startup] CUAD vector store seed failed: {exc}")

    threading.Thread(target=_warm, daemon=True).start()


@app.get("/api/health")
def health() -> dict:
    from .llm import client as llm

    get_settings.cache_clear()
    cfg = get_settings()
    return {
        "status": "ok",
        "llm_provider": llm.active_provider(),
        "llm_primary": cfg.llm_primary,
        "openai_model": cfg.openai_model,
        "openai_base_url": cfg.openai_base_url,
        "openai_configured": cfg.openai_configured,
        "groq_configured": bool((cfg.groq_api_key or "").strip()),
        "ollama_configured": cfg.ollama_configured,
        "langfuse": cfg.langfuse_enabled,
        "langfuse_dashboard_url": cfg.langfuse_dashboard_url_resolved,
    }
