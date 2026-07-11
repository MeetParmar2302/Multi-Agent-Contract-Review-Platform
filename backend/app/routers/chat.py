"""Contract-scoped and general workspace chat agents.

Contract chat answers questions strictly about a single uploaded contract,
grounded on its clauses, labels, company policy, and risk findings. General
chat (no contract attached) helps with platform guidance and submitted company
policy.

Both stream token by token over SSE. Contract chat and general chat sessions
persist turns to the database.
"""
from __future__ import annotations

import asyncio
import json
import threading
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import get_settings
from ..db import SessionLocal, get_db
from ..llm import client as llm
from ..llm import prompts
from ..models import ChatMessage, ChatSession, Company, Contract, Finding, PolicyTemplate, User
from ..schemas import ChatRequest, ChatSessionSummary, GeneralChatRequest

router = APIRouter(prefix="/api/contracts", tags=["chat"])
general_router = APIRouter(prefix="/api/chat", tags=["chat"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slice_limit(items: list, limit: int) -> list:
    """limit <= 0 means no cap."""
    return items if limit <= 0 else items[:limit]


def _truncate(text: str, limit: int) -> str:
    if limit <= 0 or len(text) <= limit:
        return text
    return text[:limit]


def _policy_summary(sections: dict, *, max_chars: int, field_chars: int) -> str:
    lines: list[str] = []
    total = 0
    for _section_name, fields in sections.items():
        if not isinstance(fields, dict):
            continue
        for field_key, field in fields.items():
            if not isinstance(field, dict):
                continue
            val = (field.get("value") or "").strip()
            if not val:
                continue
            label = field.get("label") or field_key
            line = f"- {label}: {_truncate(val, field_chars)}"
            total += len(line) + 1
            if max_chars > 0 and total > max_chars:
                return "\n".join(lines)[:max_chars]
            lines.append(line)
    return "\n".join(lines) if lines else "(no policy fields filled yet)"


def _policy_block(db: Session, company_id: int) -> str | None:
    cfg = get_settings()
    tmpl = (
        db.query(PolicyTemplate)
        .filter(PolicyTemplate.company_id == company_id)
        .first()
    )
    if tmpl is None or tmpl.status != "submitted":
        return "POLICY STATUS: draft — complete Policy Portal before policy-grounded answers."
    summary = _policy_summary(
        tmpl.sections,
        max_chars=cfg.chat_policy_chars,
        field_chars=cfg.chat_policy_field_chars,
    )
    if not summary:
        return "POLICY STATUS: submitted (no filled fields yet)"
    return f"COMPANY POLICY (submitted):\n{summary}"


def _build_context(contract: Contract, db: Session) -> str:
    cfg = get_settings()
    parts: list[str] = [f"CONTRACT: {contract.filename}"]

    policy = _policy_block(db, contract.company_id)
    if policy:
        parts.append(policy)

    if contract.executive_summary:
        parts.append(
            "EXECUTIVE SUMMARY:\n"
            + _truncate(json.dumps(contract.executive_summary), cfg.chat_exec_summary_chars)
        )

    findings_by_clause: dict[int, list[Finding]] = {}
    missing_findings: list[Finding] = []
    weak_findings: list[Finding] = []
    for f in contract.findings:
        if f.clause_id is None:
            if f.is_risk and f.is_missing_clause:
                missing_findings.append(f)
            elif f.is_risk and f.is_weak_clause:
                weak_findings.append(f)
            continue
        findings_by_clause.setdefault(f.clause_id, []).append(f)

    clauses = sorted(contract.clauses, key=lambda c: c.idx)
    risky = [c for c in clauses if any(f.is_risk for f in findings_by_clause.get(c.id, []))]
    rest = [c for c in clauses if c not in risky]
    chosen = risky + rest
    chosen = _slice_limit(chosen, cfg.chat_max_clauses)
    chosen.sort(key=lambda c: c.idx)

    rat_cap = cfg.chat_finding_rationale_chars
    parts.append("CLAUSES:")
    for c in chosen:
        head = c.heading or f"Clause {c.idx + 1}"
        block = [
            f"[{c.idx + 1}] {head} — label: {c.label}",
            _truncate(c.text, cfg.chat_clause_chars),
        ]
        for f in findings_by_clause.get(c.id, []):
            if f.is_risk:
                block.append(
                    f"  ! {f.agent} risk [{f.severity}]: {_truncate(f.rationale, rat_cap)}"
                )
        parts.append("\n".join(block))

    missing_show = _slice_limit(missing_findings, cfg.chat_max_missing_weak)
    if missing_show:
        parts.append("MISSING CLAUSES (not present in the document):")
        for f in missing_show:
            line = f"- [{f.severity}] {_truncate(f.rationale, rat_cap)}"
            if f.contract_sections:
                line += f"\n  Sections searched: {', '.join(f.contract_sections)}"
            if f.coverage_evidence:
                line += f"\n  Evidence: {_truncate(f.coverage_evidence, rat_cap)}"
            if f.standard_reference:
                line += f"\n  Expected: {_truncate(f.standard_reference, rat_cap)}"
            parts.append(line)

    weak_show = _slice_limit(weak_findings, cfg.chat_max_missing_weak)
    if weak_show:
        parts.append("WEAK COVERAGE (topic present but thin vs standard):")
        for f in weak_show:
            line = f"- [{f.severity}] {_truncate(f.rationale, rat_cap)}"
            if f.contract_sections:
                line += f"\n  Sections: {', '.join(f.contract_sections)}"
            if f.coverage_evidence:
                line += f"\n  Evidence: {_truncate(f.coverage_evidence, rat_cap)}"
            if f.standard_reference:
                line += f"\n  Standard: {_truncate(f.standard_reference, rat_cap)}"
            parts.append(line)
    return "\n\n".join(parts)


def _build_general_context(db: Session, user: User) -> str:
    company = db.get(Company, user.company_id)
    company_name = company.name if company else "Unknown"
    parts = [
        f"COMPANY: {company_name}",
        (
            "PLATFORM: Contract review app — upload PDF/DOCX/TXT/MD, then legal, "
            "compliance, and financial agents analyze it against company policy."
        ),
        "No contract is attached to this chat session yet.",
    ]
    policy = _policy_block(db, user.company_id)
    if policy:
        parts.append(policy)
    return "\n\n".join(parts)


def _general_session_meta(db: Session, user: User) -> tuple[str, bool]:
    company = db.get(Company, user.company_id)
    company_name = company.name if company else "your company"
    tmpl = (
        db.query(PolicyTemplate)
        .filter(PolicyTemplate.company_id == user.company_id)
        .first()
    )
    policy_submitted = tmpl is not None and tmpl.status == "submitted"
    return company_name, policy_submitted


def _history_dicts(rows: list[ChatMessage], *, max_turns: int) -> list[dict[str, str]]:
    pairs = [{"role": r.role, "text": r.content} for r in rows if r.content.strip()]
    if max_turns > 0:
        pairs = pairs[-(max_turns * 2) :]
    return pairs


def _contract_history(db: Session, contract_id: int) -> list[dict[str, str]]:
    cfg = get_settings()
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.contract_id == contract_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return _history_dicts(rows, max_turns=cfg.chat_max_history_turns)


def _session_history(db: Session, session_id: str) -> list[dict[str, str]]:
    cfg = get_settings()
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return _history_dicts(rows, max_turns=cfg.chat_max_history_turns)


def _session_title_from_question(question: str) -> str:
    q = question.strip()
    if not q:
        return "Text chat"
    return q[:48] + ("…" if len(q) > 48 else "")


def _get_user_session(db: Session, user: User, session_id: str) -> ChatSession:
    row = db.get(ChatSession, session_id)
    if row is None or row.company_id != user.company_id or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return row


def _create_session(db: Session, user: User, question: str) -> ChatSession:
    row = ChatSession(
        id=str(uuid.uuid4()),
        company_id=user.company_id,
        user_id=user.id,
        title=_session_title_from_question(question),
        created_at=_now(),
        updated_at=_now(),
    )
    db.add(row)
    db.flush()
    return row


def _touch_session(db: Session, session: ChatSession) -> None:
    session.updated_at = _now()


def _save_session_turns(
    db: Session,
    session: ChatSession,
    user_text: str,
    assistant_text: str,
) -> None:
    db.add(ChatMessage(session_id=session.id, role="user", content=user_text))
    db.add(ChatMessage(session_id=session.id, role="assistant", content=assistant_text))
    _touch_session(db, session)
    db.commit()


def _stream_fixed_sse(
    text: str,
    *,
    persist_answer: Callable[[], None] | None = None,
    done_extra: dict | None = None,
) -> StreamingResponse:
    """Stream a pre-written reply (welcome template) with the same SSE shape as LLM chat."""

    async def gen():
        yield ": connected\n\n"
        for para in text.split("\n\n"):
            chunk = para + "\n\n"
            yield f"data: {json.dumps({'type': 'token', 'text': chunk})}\n\n"
        if persist_answer:
            persist_answer()
        payload: dict = {"type": "done"}
        if done_extra:
            payload.update(done_extra)
        yield f"data: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _stream_chat_sse(
    system: str,
    prompt: str,
    *,
    temperature: float = 0.2,
    persist_answer: Callable[[str], None] | None = None,
    done_extra: dict | None = None,
) -> StreamingResponse:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    _SENTINEL = object()

    def produce() -> None:
        try:
            for chunk in llm.stream(system, prompt, temperature=temperature):
                loop.call_soon_threadsafe(queue.put_nowait, chunk)
        except Exception as e:
            loop.call_soon_threadsafe(queue.put_nowait, f"\n[error: {e}]")
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, _SENTINEL)

    threading.Thread(target=produce, daemon=True).start()

    async def gen():
        yield ": connected\n\n"
        collected: list[str] = []
        while True:
            item = await queue.get()
            if item is _SENTINEL:
                answer = "".join(collected).strip()
                if answer and persist_answer:
                    persist_answer(answer)
                payload: dict = {"type": "done"}
                if done_extra:
                    payload.update(done_extra)
                yield f"data: {json.dumps(payload)}\n\n"
                break
            collected.append(item)
            yield f"data: {json.dumps({'type': 'token', 'text': item})}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{contract_id}/chat/history")
def chat_history(
    contract_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    c = db.get(Contract, contract_id)
    if c is None or c.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.contract_id == contract_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return [{"role": r.role, "text": r.content} for r in rows]


@router.post("/{contract_id}/chat")
async def chat(
    contract_id: int,
    req: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contract = db.get(Contract, contract_id)
    if contract is None or contract.company_id != user.company_id:
        raise HTTPException(status_code=404, detail="Contract not found")

    history = _contract_history(db, contract_id)
    context = _build_context(contract, db)
    system = prompts.CHAT_SYSTEM
    prompt = prompts.chat_prompt(context, req.question, history)

    db.add(ChatMessage(contract_id=contract_id, role="user", content=req.question))
    db.commit()

    def persist_answer(answer: str) -> None:
        s = SessionLocal()
        try:
            s.add(ChatMessage(contract_id=contract_id, role="assistant", content=answer))
            s.commit()
        finally:
            s.close()

    return _stream_chat_sse(system, prompt, persist_answer=persist_answer)


@general_router.get("/sessions", response_model=list[ChatSessionSummary])
def list_chat_sessions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSessionSummary]:
    rows = (
        db.query(ChatSession)
        .filter(
            ChatSession.company_id == user.company_id,
            ChatSession.user_id == user.id,
        )
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return [
        ChatSessionSummary(id=r.id, title=r.title, created_at=r.created_at, updated_at=r.updated_at)
        for r in rows
    ]


@general_router.get("/sessions/{session_id}/history")
def general_chat_history(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    _get_user_session(db, user, session_id)
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return [{"role": r.role, "text": r.content} for r in rows]


@general_router.delete("/sessions/{session_id}")
def delete_chat_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    row = _get_user_session(db, user, session_id)
    db.delete(row)
    db.commit()
    return {"ok": True}


@general_router.post("")
async def general_chat(
    req: GeneralChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    created_session = False
    if req.session_id:
        session = _get_user_session(db, user, req.session_id)
    else:
        session = _create_session(db, user, req.question)
        db.commit()
        created_session = True

    done_extra = {"session_id": session.id} if created_session else None
    company_name, policy_submitted = _general_session_meta(db, user)

    if prompts.should_use_welcome_template(req.question):
        reply = prompts.general_welcome_reply(
            company_name, policy_submitted=policy_submitted
        )

        def persist_welcome() -> None:
            s = SessionLocal()
            try:
                row = s.get(ChatSession, session.id)
                if row is None:
                    return
                _save_session_turns(s, row, req.question, reply)
            finally:
                s.close()

        return _stream_fixed_sse(
            reply, persist_answer=persist_welcome, done_extra=done_extra
        )

    if req.session_id:
        history = _session_history(db, session.id)
    elif req.history:
        history = [{"role": t.role, "text": t.text} for t in req.history]
    else:
        history = []

    context = _build_general_context(db, user)
    system = prompts.GENERAL_CHAT_SYSTEM
    prompt = prompts.general_chat_prompt(context, req.question, history)

    db.add(ChatMessage(session_id=session.id, role="user", content=req.question))
    _touch_session(db, session)
    db.commit()

    def persist_answer(answer: str) -> None:
        s = SessionLocal()
        try:
            row = s.get(ChatSession, session.id)
            if row is None:
                return
            s.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
            _touch_session(s, row)
            s.commit()
        finally:
            s.close()

    return _stream_chat_sse(
        system,
        prompt,
        persist_answer=persist_answer,
        done_extra=done_extra,
    )
