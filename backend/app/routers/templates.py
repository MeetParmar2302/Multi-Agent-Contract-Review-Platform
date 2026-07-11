"""Company template CRUD (company-scoped custom standards)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ..auth import get_current_user
from ..models import User
from ..templates import get_template_store, ingest_template

router = APIRouter(prefix="/api/templates", tags=["templates"])

_MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.get("")
def list_templates(user: User = Depends(get_current_user)) -> dict:
    store = get_template_store()
    builtins = [t.model_dump() for t in store.list_summaries(company_id=None)]
    customs = [
        t.model_dump()
        for t in store.list_summaries(company_id=user.company_id)
        if not t.is_builtin
    ]
    return {"templates": builtins + customs}


@router.post("")
async def create_template(
    file: UploadFile = File(...),
    name: str = Form(...),
    contract_type: str = Form(...),
    user: User = Depends(get_current_user),
) -> dict:
    filename = file.filename or "template.txt"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB).")
    try:
        summary = ingest_template(
            name, contract_type, filename, data,
            company_id=user.company_id, is_builtin=False,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Template ingest failed: {exc}") from exc
    return summary.model_dump()


@router.delete("/{template_id}")
def delete_template(template_id: str, user: User = Depends(get_current_user)) -> dict:
    store = get_template_store()
    if not store.delete_template(template_id, company_id=user.company_id):
        raise HTTPException(status_code=404, detail="Template not found or not deletable.")
    return {"deleted": template_id}
