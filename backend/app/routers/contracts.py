"""Contract upload, live analysis event stream (SSE), listing and detail."""
from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..db import SessionLocal, get_db
from ..models import ChatMessage, Clause, Contract, ContractEvent, Finding, User
from ..pipeline import orchestrator
from ..pipeline.events import Event, bus
from ..pipeline.events import bus
from ..core.contract_types import CONTRACT_TYPES
from ..schemas import (
    ClauseOut,
    ConfirmTypeRequest,
    ContractDetail,
    ContractSummary,
    FindingOut,
)

router = APIRouter(prefix="/api/contracts", tags=["contracts"])

ALLOWED = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_MB = 25
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024


def run_id_for(contract_id: int) -> str:
    return f"contract-{contract_id}"


@router.post("/upload")
async def upload_contract(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    contract_type: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"Unsupported type {suffix}. Allowed: {sorted(ALLOWED)}")

    selected = (contract_type or "").strip() or None
    if selected and selected not in CONTRACT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown contract type: {selected}")

    contract = Contract(
        company_id=user.company_id,
        filename=file.filename or "contract",
        stored_path="",
        status="uploaded",
        user_selected_contract_type=selected,
    )
    db.add(contract)
    db.commit()

    data = await file.read()
    if not data:
        db.delete(contract)
        db.commit()
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        db.delete(contract)
        db.commit()
        raise HTTPException(
            status_code=400,
            detail=f"File too large ({len(data) // (1024 * 1024)} MB). Maximum is {MAX_UPLOAD_MB} MB.",
        )

    dest = settings.uploads_dir / f"{contract.id}_{uuid.uuid4().hex}{suffix}"
    dest.write_bytes(data)
    contract.stored_path = str(dest)
    db.commit()

    rid = run_id_for(contract.id)
    background_tasks.add_task(orchestrator.run_analysis, rid, contract.id)
    return {"contract_id": contract.id, "run_id": rid, "filename": contract.filename}


def _contract_id_from_run(run_id: str) -> int | None:
    try:
        return int(run_id.rsplit("-", 1)[-1])
    except (ValueError, IndexError):
        return None


def _stored_events(contract_id: int) -> list[dict]:
    """Load persisted agent-activity events for a contract, in order."""
    db = SessionLocal()
    try:
        rows = (
            db.query(ContractEvent)
            .filter(ContractEvent.contract_id == contract_id)
            .order_by(ContractEvent.seq.asc())
            .all()
        )
        return [
            {
                "type": r.type, "message": r.message, "agent": r.agent,
                "phase": r.phase, "data": r.data, "ts": r.ts, "seq": r.seq,
            }
            for r in rows
        ]
    finally:
        db.close()


@router.get("/{contract_id}/events_log")
def events_log(
    contract_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Non-streaming: the full persisted activity log for a contract."""
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    return _stored_events(contract_id)


@router.get("/events/{run_id}")
async def stream_events(run_id: str, user: User = Depends(get_current_user)):
    contract_id = _contract_id_from_run(run_id)
    # Subscribe live-only first (so we don't miss events emitted while we read
    # the DB), then replay the persisted history, then tail live with dedupe.
    queue = await bus.subscribe(run_id, replay=False)

    async def gen():
        try:
            yield ": connected\n\n"
            max_seq = 0
            terminal_seen = False
            if contract_id is not None:
                for ev in _stored_events(contract_id):
                    max_seq = max(max_seq, ev.get("seq") or 0)
                    if ev["type"] in ("done", "error"):
                        terminal_seen = True
                    yield f"data: {json.dumps(ev)}\n\n"
            # If the run already finished, the replay above is the whole story.
            if terminal_seen or bus.is_done(run_id):
                return
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    if bus.is_done(run_id):
                        break
                    continue
                if event.seq is not None and event.seq <= max_seq:
                    continue  # already replayed from the DB
                yield f"data: {json.dumps(event.to_dict())}\n\n"
                if event.type in ("done", "error"):
                    break
        finally:
            bus.unsubscribe(run_id, queue)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("", response_model=list[ContractSummary])
def list_contracts(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ContractSummary]:
    rows = (
        db.query(Contract)
        .filter(Contract.company_id == user.company_id)
        .order_by(Contract.created_at.desc())
        .all()
    )
    out = []
    for c in rows:
        summary = c.executive_summary or {}
        out.append(
            ContractSummary(
                id=c.id,
                filename=c.filename,
                status=c.status,
                extraction_method=c.extraction_method,
                created_at=c.created_at,
                overall_risk=summary.get("overall_risk"),
                total_risks=summary.get("total_risks"),
            )
        )
    return out


@router.get("/{contract_id}", response_model=ContractDetail)
def get_contract(
    contract_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContractDetail:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    clauses = sorted(c.clauses, key=lambda x: x.idx)
    return ContractDetail(
        id=c.id,
        filename=c.filename,
        status=c.status,
        extraction_method=c.extraction_method,
        error=c.error,
        executive_summary=c.executive_summary,
        contract_type=c.contract_type,
        user_selected_contract_type=c.user_selected_contract_type,
        suggested_contract_type=c.suggested_contract_type,
        type_confirmation_required=c.type_confirmation_required,
        template_match_id=c.template_match_id,
        template_match_name=c.template_match_name,
        template_similarity=c.template_similarity,
        template_match_low_confidence=c.template_match_low_confidence,
        clauses=[
            ClauseOut(
                id=cl.id, idx=cl.idx, heading=cl.heading, text=cl.text,
                label=cl.label, label_confidence=cl.label_confidence,
                label_method=cl.label_method, routed_agents=cl.routed_agents,
            )
            for cl in clauses
        ],
        findings=[
            FindingOut(
                id=f.id, clause_id=f.clause_id, agent=f.agent, is_risk=f.is_risk,
                is_missing_clause=f.is_missing_clause or False,
                is_weak_clause=f.is_weak_clause or False,
                severity=f.severity, rationale=f.rationale,
                policy_reference=f.policy_reference, recommendation=f.recommendation,
                rule_id=f.rule_id, standard_reference=f.standard_reference,
                coverage_evidence=f.coverage_evidence,
                contract_sections=f.contract_sections,
            )
            for f in c.findings
        ],
        created_at=c.created_at,
    )


_TERMINAL = frozenset({"done", "error", "cancelled", "awaiting_type"})


@router.post("/{contract_id}/kick")
async def kick_analysis(
    contract_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Start analysis if a contract is stuck at uploaded with no events."""
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    if c.status != "uploaded":
        return {"contract_id": contract_id, "skipped": True, "reason": c.status}
    n = db.query(ContractEvent).filter(ContractEvent.contract_id == contract_id).count()
    if n > 0:
        return {"contract_id": contract_id, "skipped": True, "reason": "has_events"}
    if orchestrator.is_running(contract_id):
        return {"contract_id": contract_id, "skipped": True, "reason": "already_running"}
    rid = run_id_for(contract_id)
    background_tasks.add_task(orchestrator.run_analysis, rid, contract_id)
    return {"contract_id": contract_id, "started": True, "run_id": rid}


@router.post("/{contract_id}/cancel")
async def cancel_contract(
    contract_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    if c.status in _TERMINAL:
        raise HTTPException(status_code=409, detail=f"Contract already {c.status}")
    rid = run_id_for(contract_id)
    orchestrator.cancel(contract_id)
    c.status = "cancelled"
    c.error = "Cancelled by user"
    db.commit()
    await bus.publish(
        rid,
        Event(type="error", agent="system", message="Analysis stopped by user."),
    )
    bus.force_done(rid)
    return {"contract_id": contract_id, "status": "cancelled"}


@router.post("/{contract_id}/reanalyze")
async def reanalyze(
    contract_id: int,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    # Clear prior derived data.
    db.query(Finding).filter(Finding.contract_id == contract_id).delete()
    db.query(Clause).filter(Clause.contract_id == contract_id).delete()
    db.query(ContractEvent).filter(ContractEvent.contract_id == contract_id).delete()
    c.executive_summary = None
    c.status = "uploaded"
    c.error = None
    c.contract_type = None
    c.user_selected_contract_type = None
    c.suggested_contract_type = None
    c.type_confirmation_required = None
    c.template_match_id = None
    c.template_match_name = None
    c.template_similarity = None
    c.template_match_low_confidence = None
    db.commit()
    rid = run_id_for(contract_id)
    background_tasks.add_task(orchestrator.run_analysis, rid, contract_id)
    return {"contract_id": contract_id, "run_id": rid}


@router.post("/{contract_id}/confirm-type")
async def confirm_contract_type(
    contract_id: int,
    body: ConfirmTypeRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    if c.status != "awaiting_type":
        raise HTTPException(status_code=409, detail="Contract is not awaiting type confirmation")
    ct = body.contract_type.strip()
    if ct not in CONTRACT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown contract type: {ct}")
    c.user_selected_contract_type = ct
    c.contract_type = ct
    c.type_confirmation_required = False
    c.status = "split"
    db.commit()
    rid = run_id_for(contract_id)
    background_tasks.add_task(orchestrator.run_analysis, rid, contract_id, resume_from="classify")
    return {"contract_id": contract_id, "run_id": rid, "contract_type": ct}


@router.delete("/{contract_id}")
def delete_contract(
    contract_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    if orchestrator.is_running(contract_id):
        orchestrator.cancel(contract_id)
    if c.stored_path:
        try:
            Path(c.stored_path).unlink(missing_ok=True)
        except OSError:
            pass
    db.query(ChatMessage).filter(ChatMessage.contract_id == contract_id).delete()
    db.query(Finding).filter(Finding.contract_id == contract_id).delete()
    db.query(Clause).filter(Clause.contract_id == contract_id).delete()
    db.query(ContractEvent).filter(ContractEvent.contract_id == contract_id).delete()
    db.delete(c)
    db.commit()
    return {"deleted": True, "contract_id": contract_id}
