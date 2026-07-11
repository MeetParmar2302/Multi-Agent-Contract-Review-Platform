"""ORM models for companies, users, policy templates, contracts and findings."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    users: Mapped[list["User"]] = relationship(back_populates="company")
    template: Mapped["PolicyTemplate"] = relationship(
        back_populates="company", uselist=False
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    company: Mapped["Company"] = relationship(back_populates="users")


class PolicyTemplate(Base):
    """One per company. `sections` holds the filled legal/compliance/financial
    policy text the company submits; findings are evaluated against it."""

    __tablename__ = "policy_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), unique=True)
    # {"legal": {...}, "compliance": {...}, "financial": {...}}
    sections: Mapped[dict] = mapped_column(JSON, default=dict)
    draft_sections: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft")  # draft|submitted
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    draft_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="template")


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(32), default="uploaded")
    # uploaded -> extracting -> split -> classified -> analyzing -> done -> error
    markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    executive_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_selected_contract_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suggested_contract_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    type_confirmation_required: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    template_match_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    template_match_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    template_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    template_match_low_confidence: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    clauses: Mapped[list["Clause"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan"
    )


class Clause(Base):
    __tablename__ = "clauses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    idx: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str | None] = mapped_column(String(512), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    label_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # "rag+llm" | "llm-direct" | "rag-only"
    label_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    routed_agents: Mapped[list | None] = mapped_column(JSON, nullable=True)

    contract: Mapped["Contract"] = relationship(back_populates="clauses")
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="clause", cascade="all, delete-orphan"
    )


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    clause_id: Mapped[int | None] = mapped_column(ForeignKey("clauses.id"), index=True, nullable=True)
    agent: Mapped[str] = mapped_column(String(32))  # legal|compliance|financial|missing_clause
    is_risk: Mapped[bool] = mapped_column(Boolean, default=False)
    is_missing_clause: Mapped[bool] = mapped_column(Boolean, default=False)
    is_weak_clause: Mapped[bool] = mapped_column(Boolean, default=False)
    severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # critical|high|medium|low|none
    rationale: Mapped[str] = mapped_column(Text, default="")
    policy_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    standard_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    coverage_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_sections: Mapped[list | None] = mapped_column(JSON, nullable=True)

    contract: Mapped["Contract"] = relationship(back_populates="findings")
    clause: Mapped["Clause | None"] = relationship(back_populates="findings")


class ContractEvent(Base):
    """A persisted agent-activity event, so the live 'thought stream' can be
    replayed after a restart or for an already-completed contract."""

    __tablename__ = "contract_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)  # ordering within a run
    type: Mapped[str] = mapped_column(String(32))
    agent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    phase: Mapped[str | None] = mapped_column(String(32), nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ts: Mapped[float] = mapped_column(Float)


class ChatSession(Base):
    """Pre-upload (general) workspace chat — server-persisted per user."""

    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="Text chat")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ChatMessage(Base):
    """Persisted chat turns (contract Q&A or general workspace session)."""

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int | None] = mapped_column(
        ForeignKey("contracts.id"), index=True, nullable=True
    )
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_sessions.id"), index=True, nullable=True
    )
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    content: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    session: Mapped["ChatSession | None"] = relationship(back_populates="messages")
