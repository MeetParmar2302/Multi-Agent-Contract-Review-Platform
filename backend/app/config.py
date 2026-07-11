"""Central application configuration, loaded from environment / .env."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # .../backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_secret: str = "dev-secret-change-me"
    app_debug: bool = True
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # LLM
    llm_primary: str = "ollama"  # "openai" | "ollama" | "groq" | "gemini"
    # OpenAI-compatible API (Azure / corporate gateways)
    openai_api_key: str = ""
    openai_base_url: str = ""  # e.g. https://openaiqc.gep.com/summerintern/openai/v1
    openai_model: str = "gpt-5.2"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    # Ollama (local). Set OLLAMA=true to use; otherwise Groq/Gemini are used.
    ollama: bool = False
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    # Fast local test mode: enables Ollama with a small model (e.g. llama3.2:1b).
    ollama_fast: bool = True
    ollama_fast_model: str = "llama3.2:1b"

    # dots.ocr
    dots_ocr_url: str = ""
    dots_ocr_model: str = "dots-ocr"

    # RAG
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_query_prefix: str = ""  # override auto bge/e5 query prefix
    embedding_passage_prefix: str = ""  # override auto e5 passage prefix
    chroma_dir: str = "./data/chroma"
    rag_top_k: int = 5
    rag_confidence_threshold: float = 0.60
    # Ingest the COMPLETE CUAD dataset (510 contracts, 13k+ labelled spans) into
    # the vector store. Falls back to the small seed corpus only if the dataset
    # cannot be downloaded.
    cuad_full: bool = True
    cuad_dataset: str = "theatticusproject/cuad-qa"

    # Template matching (missing-clause detection — three-band: high / gray+LLM / low)
    template_matching_enabled: bool = True
    template_missing_threshold_high: float = 0.78  # present if best_sim >= this
    template_missing_threshold_low: float = 0.48  # missing if best_sim < this (gray between)
    template_llm_confirm: bool = True  # document-level LLM template coverage
    template_llm_coverage_parallel_workers: int = 8  # parallel per-topic LLM calls
    template_llm_coverage_batch_size: int = 12  # deprecated; kept for compatibility
    template_llm_coverage_temperature: float = 0.0  # 0 = reproducible missing-clause checks
    template_llm_coverage_seed: int | None = 42  # fixed seed for repeatable coverage
    # Max contract chars per coverage LLM call (~16k tokens at 64k; gpt-5.2 supports ~400k tokens).
    template_llm_coverage_window_chars: int = 64000
    template_llm_coverage_window_overlap: int = 5000  # sliding-window overlap for long docs
    # Max standard-template topic chars per coverage call (matches clause_splitter _MAX_CLAUSE_CHARS).
    template_llm_coverage_template_chars: int = 4000
    # Domain agents (legal / compliance / financial) and clause classifier
    policy_analysis_temperature: float = 0.0  # 0 = same clause → same finding each run
    policy_analysis_seed: int | None = 42
    # Agentic (tool-using ReAct loop) mode for the financial agent. When false,
    # the financial agent uses the classic single-shot call. Behind a flag so the
    # deterministic single-shot path stays the default.
    agentic_financial: bool = False
    # Agentic (tool-using ReAct loop) mode for the compliance agent. When false,
    # the compliance agent uses the classic single-shot call.
    agentic_compliance: bool = False
    # Agentic (tool-using ReAct loop) mode for the legal agent. When false,
    # the legal agent uses the classic single-shot call.
    agentic_legal: bool = True
    # Lower budget = fewer turns = less path variance (more reproducible). The
    # fixed procedure needs ~4–6 steps before finish.
    agentic_max_steps: int = 6  # tool-call budget per clause before forced finish
    template_llm_type_suggest: bool = True  # LLM rerank embedding shortlist for contract type
    template_llm_type_min_confidence: float = 0.65  # below → needs user confirmation
    template_cuad_label_confirm: bool = True  # CUAD label shortcut in gray band
    template_rag_confirm_low: bool = True  # RAG label check before final missing in low band
    template_rag_confirm_threshold: float = 0.60
    template_doc_match_threshold: float = 0.30
    template_replaces_playbook_missing: bool = True
    template_chroma_collection: str = "contract_templates"
    template_auto_fill_min: float = 0.85
    template_close_call_gap: float = 0.05

    # Contract / general chat (GPT-5.2-sized context; 0 = no cap)
    chat_max_clauses: int = 0
    chat_clause_chars: int = 8000
    chat_max_missing_weak: int = 0
    chat_finding_rationale_chars: int = 2500
    chat_exec_summary_chars: int = 16000
    chat_policy_chars: int = 20000
    chat_policy_field_chars: int = 2000
    chat_max_history_turns: int = 20

    # Deprecated (ignored): keyword/section-aligned matching removed
    template_missing_threshold: float = 0.78
    template_hybrid_confirm: bool = False
    template_aligned_clause_floor: float = 0.55
    template_aligned_doc_sim_min: float = 0.85

    # Langfuse
    langfuse_host: str = "http://localhost:3000"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_dashboard_url: str = "http://localhost:3000"

    # Derived paths
    @property
    def data_dir(self) -> Path:
        return BASE_DIR / "data"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_path(self) -> str:
        p = self.chroma_dir
        return p if os.path.isabs(p) else str((BASE_DIR / p).resolve())

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def ollama_configured(self) -> bool:
        return (self.ollama or self.ollama_fast) and bool(self.ollama_host.strip())

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key.strip() and self.openai_base_url.strip())

    @property
    def effective_ollama_model(self) -> str:
        if self.ollama_fast:
            return self.ollama_fast_model
        return self.ollama_model

    @property
    def embedding_model_tag(self) -> str:
        """Filesystem-safe tag for Chroma collection names per embedding model."""
        tag = self.embedding_model.strip().lower()
        tag = tag.replace("/", "_").replace("\\", "_")
        tag = re.sub(r"[^a-z0-9_\-]", "_", tag)
        tag = re.sub(r"_+", "_", tag).strip("_")
        return tag[:80] or "default"

    @property
    def effective_query_prefix(self) -> str:
        if self.embedding_query_prefix:
            return self.embedding_query_prefix
        model = self.embedding_model.lower()
        if "bge" in model:
            return "Represent this sentence for searching relevant passages: "
        if "e5" in model:
            return "query: "
        return ""

    @property
    def effective_passage_prefix(self) -> str:
        if self.embedding_passage_prefix:
            return self.embedding_passage_prefix
        model = self.embedding_model.lower()
        if "e5" in model:
            return "passage: "
        return ""

    @property
    def langfuse_dashboard_url_resolved(self) -> str:
        return (self.langfuse_dashboard_url or self.langfuse_host).rstrip("/")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.uploads_dir.mkdir(parents=True, exist_ok=True)
    Path(s.chroma_path).mkdir(parents=True, exist_ok=True)
    return s


settings = get_settings()
