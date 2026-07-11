"""Company policy template: view, fill, and submit."""
from __future__ import annotations

from copy import deepcopy

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..core.contract_requirements import merge_contract_requirements
from ..core.contract_types import CONTRACT_TYPES
from ..core.templates import blank_template, merge_with_default
from ..db import get_db
from ..models import PolicyTemplate, User, _now
from ..schemas import TemplateResponse, TemplateUpdateRequest, TemplateVersion
from ..templates import get_template_store, ingest_text_template
from ..templates.sample_preview import preview_builtin_clauses

router = APIRouter(prefix="/api/policy", tags=["policy"])


def _sync_custom_templates(company_id: int, sections: dict) -> dict:
    """Ingest custom_text into company templates when use_general is off."""
    reqs = sections.get("contract_requirements") or {}
    store = get_template_store()
    for ct, cfg in reqs.items():
        if not isinstance(cfg, dict) or cfg.get("use_general", True):
            continue
        text = (cfg.get("custom_text") or "").strip()
        if not text:
            continue
        tid = cfg.get("custom_template_id")
        summary = ingest_text_template(
            f"Custom {ct}",
            ct,
            f"custom_{ct.replace(' ', '_').lower()}.txt",
            text,
            company_id=company_id,
            is_builtin=False,
            template_id=tid if tid and not str(tid).startswith("builtin-") else None,
            store=store,
        )
        cfg["custom_template_id"] = summary.id
    sections = dict(sections)
    sections["contract_requirements"] = merge_contract_requirements(reqs)
    return sections


@router.get("/template/default")
def default_template() -> dict:
    return {"sections": blank_template()}


def _get_or_create(db: Session, company_id: int) -> PolicyTemplate:
    tmpl = db.query(PolicyTemplate).filter(PolicyTemplate.company_id == company_id).first()
    if tmpl is None:
        tmpl = PolicyTemplate(company_id=company_id, sections=blank_template(), status="draft")
        db.add(tmpl)
        db.commit()
    return tmpl


def _normalize_sections(sections: dict) -> dict:
    out = dict(sections or {})
    out["contract_requirements"] = merge_contract_requirements(
        out.get("contract_requirements")
    )
    return out


def _prepare_sections(raw: dict | None) -> dict:
    merged, _ = merge_with_default(raw)
    return _normalize_sections(merged)


def _persist_if_changed(tmpl: PolicyTemplate, db: Session) -> None:
    changed = False
    if tmpl.status == "submitted":
        prepared = _prepare_sections(tmpl.sections)
        if prepared != tmpl.sections:
            tmpl.sections = prepared
            changed = True
        if tmpl.draft_sections is not None:
            draft_prepared = _prepare_sections(tmpl.draft_sections)
            if draft_prepared != tmpl.draft_sections:
                tmpl.draft_sections = draft_prepared
                changed = True
    else:
        prepared = _prepare_sections(tmpl.sections)
        if prepared != tmpl.sections:
            tmpl.sections = prepared
            changed = True
    if changed:
        db.commit()


def _has_pending_draft(tmpl: PolicyTemplate) -> bool:
    return tmpl.status == "submitted" and tmpl.draft_sections is not None


def _resolve_view(tmpl: PolicyTemplate, view: str) -> str:
    if view in ("draft", "submitted"):
        return view
    if tmpl.status == "submitted":
        return "submitted"
    return "draft"


def _submitted_version(tmpl: PolicyTemplate) -> TemplateVersion | None:
    if tmpl.status != "submitted":
        return None
    return TemplateVersion(sections=deepcopy(tmpl.sections), updated_at=tmpl.updated_at)


def _draft_version(tmpl: PolicyTemplate) -> TemplateVersion | None:
    if tmpl.status == "draft":
        return TemplateVersion(sections=deepcopy(tmpl.sections), updated_at=tmpl.updated_at)
    if tmpl.draft_sections is not None:
        return TemplateVersion(
            sections=deepcopy(tmpl.draft_sections),
            updated_at=tmpl.draft_updated_at,
        )
    return None


def _sections_for_view(tmpl: PolicyTemplate, view: str) -> tuple[dict, datetime | None]:
    if view == "submitted":
        if tmpl.status != "submitted":
            raise HTTPException(status_code=404, detail="No submitted policy")
        return deepcopy(tmpl.sections), tmpl.updated_at
    if tmpl.status == "draft":
        return deepcopy(tmpl.sections), tmpl.updated_at
    if tmpl.draft_sections is not None:
        return deepcopy(tmpl.draft_sections), tmpl.draft_updated_at
    if tmpl.status == "submitted":
        return deepcopy(tmpl.sections), tmpl.updated_at
    return deepcopy(tmpl.sections), tmpl.updated_at


def _build_response(tmpl: PolicyTemplate, view: str) -> TemplateResponse:
    resolved = _resolve_view(tmpl, view)
    sections, updated_at = _sections_for_view(tmpl, resolved)
    submitted = _submitted_version(tmpl)
    draft = _draft_version(tmpl)
    return TemplateResponse(
        sections=sections,
        status=tmpl.status,
        updated_at=updated_at,
        view=resolved,
        has_pending_draft=_has_pending_draft(tmpl),
        submitted=submitted,
        draft=draft,
    )


@router.get("/template", response_model=TemplateResponse)
def get_template(
    view: str = Query("auto"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemplateResponse:
    tmpl = _get_or_create(db, user.company_id)
    _persist_if_changed(tmpl, db)
    db.refresh(tmpl)
    return _build_response(tmpl, view)


@router.put("/template", response_model=TemplateResponse)
def update_template(
    req: TemplateUpdateRequest,
    view: str = Query("draft"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemplateResponse:
    tmpl = _get_or_create(db, user.company_id)
    merged, _ = merge_with_default(req.sections)
    sections = _normalize_sections(merged)
    sections = _sync_custom_templates(user.company_id, sections)
    now = _now()

    if req.submit:
        tmpl.sections = sections
        tmpl.draft_sections = None
        tmpl.draft_updated_at = None
        tmpl.status = "submitted"
        tmpl.updated_at = now
    elif tmpl.status == "submitted":
        tmpl.draft_sections = sections
        tmpl.draft_updated_at = now
    else:
        tmpl.sections = sections
        tmpl.updated_at = now

    db.commit()
    db.refresh(tmpl)
    return _build_response(tmpl, view if view in ("draft", "submitted") else "draft")


@router.delete("/template/draft", response_model=TemplateResponse)
def discard_draft(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemplateResponse:
    tmpl = _get_or_create(db, user.company_id)
    if tmpl.status != "submitted" or tmpl.draft_sections is None:
        raise HTTPException(status_code=400, detail="No pending draft to discard")
    tmpl.draft_sections = None
    tmpl.draft_updated_at = None
    db.commit()
    db.refresh(tmpl)
    return _build_response(tmpl, "submitted")


@router.get("/contract-types")
def list_contract_types() -> dict:
    return {"types": list(CONTRACT_TYPES)}


@router.get("/contract-types/{contract_type}/clauses")
def builtin_clauses(contract_type: str) -> dict:
    if contract_type not in CONTRACT_TYPES:
        raise HTTPException(status_code=404, detail="Unknown contract type")
    store = get_template_store()
    row = store.meta.builtin_for_type(contract_type)
    if row is not None:
        loaded = store.load_template(row["id"])
        if loaded and loaded.clauses:
            return {
                "contract_type": contract_type,
                "template_id": loaded.id,
                "name": loaded.name,
                "clauses": [
                    {"index": i, "heading": c.heading, "text": c.text[:400]}
                    for i, c in enumerate(loaded.clauses)
                ],
            }
    preview = preview_builtin_clauses(contract_type)
    if preview is None:
        raise HTTPException(status_code=404, detail="No builtin template for this type")
    return preview
