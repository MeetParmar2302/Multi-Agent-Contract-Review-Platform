"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class SignupRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    company_name: str
    company_id: int
    template_status: str


# --- Policy template ---
class TemplateVersion(BaseModel):
    sections: dict[str, Any]
    updated_at: datetime | None = None


class TemplateResponse(BaseModel):
    sections: dict[str, Any]
    status: str
    updated_at: datetime | None = None
    view: str = "draft"
    has_pending_draft: bool = False
    submitted: TemplateVersion | None = None
    draft: TemplateVersion | None = None


class TemplateUpdateRequest(BaseModel):
    sections: dict[str, Any]
    submit: bool = False


# --- Contracts ---
class ContractSummary(BaseModel):
    id: int
    filename: str
    status: str
    extraction_method: str | None = None
    created_at: datetime
    overall_risk: str | None = None
    total_risks: int | None = None


class ClauseOut(BaseModel):
    id: int
    idx: int
    heading: str | None
    text: str
    label: str | None
    label_confidence: float | None
    label_method: str | None
    routed_agents: list[str] | None


class FindingOut(BaseModel):
    id: int
    clause_id: int | None
    agent: str
    is_risk: bool
    is_missing_clause: bool = False
    is_weak_clause: bool = False
    severity: str | None
    rationale: str
    policy_reference: str | None
    recommendation: str | None
    rule_id: str | None = None
    standard_reference: str | None = None
    coverage_evidence: str | None = None
    contract_sections: list[str] | None = None


class ConfirmTypeRequest(BaseModel):
    contract_type: str = Field(min_length=1)


class ContractDetail(BaseModel):
    id: int
    filename: str
    status: str
    extraction_method: str | None
    error: str | None
    executive_summary: dict | None
    contract_type: str | None = None
    user_selected_contract_type: str | None = None
    suggested_contract_type: str | None = None
    type_confirmation_required: bool | None = None
    template_match_id: str | None = None
    template_match_name: str | None = None
    template_similarity: float | None = None
    template_match_low_confidence: bool | None = None
    clauses: list[ClauseOut]
    findings: list[FindingOut]
    created_at: datetime | None = None


# --- Chat ---
class ChatTurn(BaseModel):
    role: str = Field(pattern=r"^(user|assistant)$")
    text: str = Field(min_length=1)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)


class GeneralChatRequest(BaseModel):
    question: str = Field(min_length=1)
    session_id: str | None = None
    history: list[ChatTurn] = Field(default_factory=list)


class ChatSessionSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
