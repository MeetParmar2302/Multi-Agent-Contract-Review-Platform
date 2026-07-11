"""End-to-end contract analysis orchestration."""
from __future__ import annotations

import asyncio

import numpy as np
from sqlalchemy.orm import Session

from ..config import settings
from ..core import observability as obs
from ..core import agents as agent_registry
from ..core.contract_requirements import get_requirements
from ..core.labels import get_label, METADATA
from ..core.templates import section_to_policy_text
from ..db import SessionLocal
from ..llm import client as llm
from ..models import Clause, Contract, ContractEvent, Finding, PolicyTemplate
from ..rag import store as rag_store
from ..templates import resolve_active_templates
from ..templates.service import resolve_contract_type_for_analysis
from ..templates.schemas import UploadClause
from . import clause_agent, domain_agents, executive, missing_clause_agent
from .clause_splitter import split as split_clauses
from .events import Event, bus
from ..ocr import extractor

_tasks: dict[int, asyncio.Task] = {}
_cancelled: set[int] = set()

TERMINAL = frozenset({"done", "error", "cancelled", "awaiting_type"})


def _short_args(args) -> str:
    """Compact one-line rendering of a tool call's args for thought messages."""
    if not isinstance(args, dict) or not args:
        return ""
    parts = [f"{k}={str(v)[:40]}" for k, v in list(args.items())[:4]]
    return ", ".join(parts)


def _format_step_message(agent: str, clause_idx: int, n: int, step: dict) -> str:
    """Human-readable one-liner for a single agent reasoning step."""
    action = step.get("action") or "(none)"
    obs = step.get("observation")
    if action == "finish":
        return f"Clause {clause_idx + 1} ({agent}): deciding — {step.get('thought') or 'finalising'}"
    obs_preview = str(obs)[:160] if obs is not None else ""
    return (
        f"Clause {clause_idx + 1} ({agent}) step {n}: "
        f"{step.get('thought') or ''} → {action}({_short_args(step.get('args'))})"
        + (f" ⇒ {obs_preview}" if obs_preview else "")
    )


def cancel(contract_id: int) -> None:
    """Stop an in-flight analysis run."""
    _cancelled.add(contract_id)
    task = _tasks.pop(contract_id, None)
    if task and not task.done():
        task.cancel()


class Orchestrator:
    def __init__(self, run_id: str, contract_id: int):
        self.run_id = run_id
        self.contract_id = contract_id
        self._seq = self._load_last_seq()
        self._db_for_events = SessionLocal()

    def _load_last_seq(self) -> int:
        db = SessionLocal()
        try:
            row = (
                db.query(ContractEvent)
                .filter(ContractEvent.contract_id == self.contract_id)
                .order_by(ContractEvent.seq.desc())
                .first()
            )
            return row.seq if row else 0
        finally:
            db.close()

    async def emit(self, **kwargs) -> None:
        self._seq += 1
        event = Event(seq=self._seq, **kwargs)
        try:
            row = ContractEvent(
                contract_id=self.contract_id,
                seq=event.seq,
                type=event.type,
                agent=event.agent,
                phase=event.phase,
                message=event.message,
                data=event.data,
                ts=event.ts,
            )
            self._db_for_events.add(row)
            self._db_for_events.commit()
        except Exception:
            self._db_for_events.rollback()
        await bus.publish(self.run_id, event)

    async def _stop_if_cancelled(self, db: Session) -> bool:
        if self.contract_id not in _cancelled:
            return False
        contract = db.get(Contract, self.contract_id)
        if contract and contract.status not in TERMINAL:
            contract.status = "cancelled"
            contract.error = "Cancelled by user"
            db.commit()
        await self.emit(type="error", agent="system", message="Analysis cancelled.")
        return True

    async def run(self, resume_from: str | None = None) -> None:
        db: Session = SessionLocal()
        try:
            obs.start_trace(
                name="contract-analysis",
                metadata={"contract_id": self.contract_id, "provider": llm.active_provider()},
            )
            contract = db.get(Contract, self.contract_id)
            if contract is None:
                await self.emit(type="error", agent="system", message="Contract not found")
                return
            if await self._stop_if_cancelled(db):
                return

            if resume_from == "classify":
                await self.emit(
                    type="status",
                    agent="system",
                    phase="resume",
                    message=f"Resuming analysis of “{contract.filename}” after type confirmation…",
                )
                if not contract.markdown:
                    await self.emit(type="error", agent="system", message="No extracted text to resume from")
                    return
                clauses, method = await asyncio.to_thread(split_clauses, contract.markdown)
                await self.emit(
                    type="status", agent="system", phase="split",
                    message=f"Re-split {len(clauses)} clauses (method: {method}).",
                    data={"count": len(clauses), "method": method},
                )
            else:
                await self.emit(
                    type="status",
                    agent="system",
                    phase="start",
                    message=f"Starting analysis of “{contract.filename}” "
                    f"(LLM: {llm.active_provider()})",
                )

                # 1) EXTRACTION
                await self.emit(type="thought", agent="system", phase="extract",
                                message="Extracting the document with dots.ocr / fallback…")
                result = await asyncio.to_thread(extractor.extract, contract.stored_path)
                contract.markdown = result.markdown
                contract.extraction_method = result.method
                if not (result.markdown or "").strip():
                    contract.status = "error"
                    contract.error = (
                        "No readable text could be extracted. The file may be a scanned "
                        "image or empty — upload a text-based PDF/DOCX, or enable dots.ocr."
                    )
                    db.commit()
                    await self.emit(type="error", agent="system", phase="extract",
                                    message=contract.error)
                    return
                contract.status = "split"
                db.commit()
                await self.emit(type="status", agent="system", phase="extract",
                                message=f"Extracted {len(result.markdown):,} chars via {result.method}.")

                # 2) SPLIT
                await self.emit(type="thought", agent="system", phase="split",
                                message="Splitting the contract into clauses…")
                clauses, method = await asyncio.to_thread(split_clauses, result.markdown)
                await self.emit(type="status", agent="system", phase="split",
                                message=f"Found {len(clauses)} clauses (method: {method}).",
                                data={"count": len(clauses), "method": method})

            # 2b) HYBRID CONTRACT TYPE (before classify — saves CUAD cost when pausing)
            if settings.template_matching_enabled and not contract.contract_type:
                paused = await self._resolve_contract_type(db, contract, clauses)
                if paused:
                    return

            # 3) CLASSIFY
            contract.status = "classified"
            db.commit()
            stored_clauses: list[Clause] = []
            for i, c in enumerate(clauses):
                if await self._stop_if_cancelled(db):
                    return
                await self.emit(type="thought", agent="classifier", phase="classify",
                                message=f"Clause {i+1}/{len(clauses)}: searching CUAD…",
                                data={"index": i, "heading": c.get("heading")})
                cls = await asyncio.to_thread(clause_agent.classify, c["text"])
                routed = agent_registry.routed_agents(cls["label"])
                spec = get_label(cls["label"])
                is_metadata = bool(spec and spec.primary == METADATA)

                clause_row = Clause(
                    contract_id=self.contract_id,
                    idx=i,
                    heading=c.get("heading"),
                    text=c["text"],
                    label=cls["label"],
                    label_confidence=cls["confidence"],
                    label_method=cls["method"],
                    routed_agents=routed,
                )
                db.add(clause_row)
                db.commit()
                stored_clauses.append(clause_row)

                await self.emit(
                    type="clause", agent="classifier", phase="classify",
                    message=f"Clause {i+1} → “{cls['label']}” "
                            f"(conf {cls['confidence']:.2f}, {cls['method']})"
                            + (" — metadata" if is_metadata else f" → {', '.join(routed) or 'none'}"),
                    data={
                        "clause_id": clause_row.id,
                        "index": i,
                        "heading": c.get("heading"),
                        "label": cls["label"],
                        "confidence": cls["confidence"],
                        "method": cls["method"],
                        "routed_agents": routed,
                        "top_candidates": cls["candidates"][:3],
                        "preview": c["text"][:240],
                    },
                )

            # 3b) EMBED upload clauses for template matching
            clause_vectors: dict[int, np.ndarray] = {}
            if stored_clauses:
                await self.emit(
                    type="thought",
                    agent=missing_clause_agent.AGENT,
                    phase="embed",
                    message="Embedding clauses for template matching…",
                )
                vectors = await asyncio.to_thread(
                    rag_store.embed, [c.text for c in stored_clauses]
                )
                for cr, vec in zip(stored_clauses, vectors):
                    clause_vectors[cr.id] = np.asarray(vec, dtype=np.float32)

            # 4) ANALYSE + TEMPLATE MATCH (parallel)
            if await self._stop_if_cancelled(db):
                return
            contract.status = "analyzing"
            db.commit()
            template = (
                db.query(PolicyTemplate)
                .filter(PolicyTemplate.company_id == contract.company_id)
                .first()
            )
            sections = (template.sections if template else {}) or {}
            effective_type = contract.contract_type or contract.user_selected_contract_type
            policy_text = {
                spec.name: section_to_policy_text(
                    sections.get(spec.policy_key), contract_type=effective_type
                )
                for spec in agent_registry.all_specs()
            }
            requirements = get_requirements(sections)
            template_pool = resolve_active_templates(contract.company_id, sections)

            tasks = []
            for clause_row in stored_clauses:
                for agent in (clause_row.routed_agents or []):
                    tasks.append(self._analyze_one(db, clause_row, agent, policy_text[agent]))

            upload = [
                UploadClause(id=c.id, text=c.text, heading=c.heading, label=c.label)
                for c in stored_clauses
            ]
            missing_ctx = missing_clause_agent.MissingClauseContext(
                contract=contract,
                upload_clauses=upload,
                clause_vectors=clause_vectors,
                template_pool=template_pool,
                requirements=requirements,
            )

            async def _run_missing_clause_agent() -> None:
                await missing_clause_agent.run(missing_ctx, db=db, emit=self.emit)

            if tasks:
                await self.emit(type="status", agent="system", phase="analyze",
                                message=f"Running {len(tasks)} domain analyses + missing-clause agent…")
                await asyncio.gather(asyncio.gather(*tasks), _run_missing_clause_agent())
            else:
                await self.emit(type="status", agent="system", phase="analyze",
                                message="No risk-bearing clauses; running missing-clause agent…")
                await _run_missing_clause_agent()

            # 5) EXECUTIVE SUMMARY
            if await self._stop_if_cancelled(db):
                return
            await self.emit(type="thought", agent="executive", phase="summary",
                            message="Merging all findings into an executive summary…")
            findings = db.query(Finding).filter(Finding.contract_id == self.contract_id).all()
            findings_payload = []
            for f in findings:
                label = None
                if f.clause_id:
                    cl = db.get(Clause, f.clause_id)
                    label = cl.label if cl else None
                findings_payload.append({
                    "agent": f.agent,
                    "label": label,
                    "is_risk": f.is_risk,
                    "is_missing_clause": f.is_missing_clause,
                    "is_weak_clause": f.is_weak_clause,
                    "severity": f.severity,
                    "rationale": f.rationale,
                })
            summary = await asyncio.to_thread(
                executive.summarize,
                contract.filename,
                findings_payload,
                contract_type=contract.contract_type,
                template_name=contract.template_match_name,
            )
            contract.executive_summary = summary
            contract.status = "done"
            db.commit()

            await self.emit(type="summary", agent="executive", phase="summary",
                            message="Executive summary ready.", data=summary)
            await self.emit(type="done", agent="system", phase="done",
                            message="Analysis complete.",
                            data={"contract_id": self.contract_id})
        except asyncio.CancelledError:
            try:
                contract = db.get(Contract, self.contract_id)
                if contract and contract.status not in TERMINAL:
                    contract.status = "cancelled"
                    contract.error = "Cancelled by user"
                    db.commit()
            except Exception:
                pass
            await self.emit(type="error", agent="system", message="Analysis cancelled.")
            raise
        except Exception as e:
            try:
                contract = db.get(Contract, self.contract_id)
                if contract:
                    contract.status = "error"
                    contract.error = str(e)
                    db.commit()
            except Exception:
                pass
            await self.emit(type="error", agent="system", message=f"Analysis failed: {e}")
        finally:
            obs.flush()
            db.close()
            self._db_for_events.close()

    async def _resolve_contract_type(
        self, db: Session, contract: Contract, clauses: list[dict]
    ) -> bool:
        """Suggest contract type and pause for user confirmation. Returns True to stop run."""
        template = (
            db.query(PolicyTemplate)
            .filter(PolicyTemplate.company_id == contract.company_id)
            .first()
        )
        sections = (template.sections if template else {}) or {}
        requirements = get_requirements(sections)
        template_pool = resolve_active_templates(contract.company_id, sections)

        substantive = [c for c in clauses if (c.get("text") or "").strip()]
        if not substantive:
            return False

        await self.emit(
            type="thought",
            agent=missing_clause_agent.AGENT,
            phase="type_suggest",
            message="Suggesting contract type (embeddings + LLM)…",
        )
        preview_upload = [
            UploadClause(id=i + 1, text=c["text"], heading=c.get("heading"))
            for i, c in enumerate(substantive)
        ]
        vectors = await asyncio.to_thread(
            rag_store.embed, [u.text for u in preview_upload]
        )
        clause_vectors = {
            u.id: np.asarray(vec, dtype=np.float32) for u, vec in zip(preview_upload, vectors)
        }

        resolution = await asyncio.to_thread(
            resolve_contract_type_for_analysis,
            user_selected_type=contract.user_selected_contract_type,
            upload_clauses=preview_upload,
            clause_vectors=clause_vectors,
            company_id=contract.company_id,
            requirements=requirements,
            templates=template_pool,
        )
        suggestion = resolution.suggestion

        contract.status = "awaiting_type"
        contract.type_confirmation_required = True
        if suggestion:
            contract.suggested_contract_type = suggestion.contract_type
            contract.template_similarity = suggestion.similarity
        db.commit()

        upload_hint = contract.user_selected_contract_type
        if suggestion:
            pct = int(suggestion.similarity * 100 + 0.5)
            msg = f"Suggested: {suggestion.contract_type} ({pct}%) — confirm or change before continuing."
            if suggestion.suggest_method == "llm_rerank" and suggestion.llm_reason:
                msg += f" {suggestion.llm_reason}"
            if upload_hint and upload_hint != suggestion.contract_type:
                msg += f" You indicated {upload_hint} on upload."
        elif upload_hint:
            msg = f"No embedding match — please confirm type (you indicated {upload_hint} on upload)."
        else:
            msg = "Could not determine contract type — please select one."

        await self.emit(
            type="type_suggestion",
            agent=missing_clause_agent.AGENT,
            phase="type_suggest",
            message=msg,
            data={
                "suggested_contract_type": suggestion.contract_type if suggestion else None,
                "similarity": suggestion.similarity if suggestion else None,
                "needs_confirmation": True,
                "close_call": suggestion.close_call if suggestion else False,
                "candidates": [c.__dict__ for c in (suggestion.candidates if suggestion else [])],
                "user_selected_contract_type": upload_hint,
                "llm_reason": suggestion.llm_reason if suggestion else None,
                "llm_confidence": suggestion.llm_confidence if suggestion else None,
                "suggest_method": suggestion.suggest_method if suggestion else None,
            },
        )
        return True

    async def _analyze_one(self, db: Session, clause_row: Clause, agent: str, policy_text: str) -> None:
        await self.emit(type="thought", agent=agent, phase="analyze",
                        message=f"Reviewing clause {clause_row.idx+1} "
                                f"(“{clause_row.label}”) against {agent} policy…",
                        data={"clause_id": clause_row.id})
        agentic = (
            (agent == "legal" and settings.agentic_legal)
            or (agent == "financial" and settings.agentic_financial)
            or (agent == "compliance" and settings.agentic_compliance)
        )
        # Stream each reasoning step live: the agent loop runs in a worker thread
        # (asyncio.to_thread), so we schedule the emit coroutine back onto this
        # event loop from that thread as each step is produced.
        loop = asyncio.get_running_loop()
        step_counter = {"n": 0}

        def _on_step(step: dict) -> None:
            step_counter["n"] += 1
            n = step_counter["n"]
            msg = _format_step_message(agent, clause_row.idx, n, step)
            data = {
                "clause_id": clause_row.id,
                "step": n,
                "action": step.get("action") or "(none)",
                "args": step.get("args"),
                "observation": step.get("observation"),
            }
            asyncio.run_coroutine_threadsafe(
                self.emit(type="thought", agent=agent, phase="analyze", message=msg, data=data),
                loop,
            )

        finding = await asyncio.to_thread(
            domain_agents.analyze, agent, clause_row.label or "Unclassified",
            clause_row.text, policy_text,
            on_step=_on_step if agentic else None,
        )
        row = Finding(
            contract_id=self.contract_id,
            clause_id=clause_row.id,
            agent=agent,
            is_risk=finding["is_risk"],
            severity=finding["severity"],
            rationale=finding["rationale"],
            policy_reference=finding["policy_reference"],
            recommendation=finding["recommendation"],
        )
        db.add(row)
        db.commit()
        verdict = (f"RISK · {finding['severity'].upper()}" if finding["is_risk"]
                   else "no risk")
        await self.emit(
            type="finding", agent=agent, phase="analyze",
            message=f"Clause {clause_row.idx+1} ({agent}): {verdict}",
            data={
                "finding_id": row.id,
                "clause_id": clause_row.id,
                "clause_index": clause_row.idx,
                "label": clause_row.label,
                "agent": agent,
                "is_risk": finding["is_risk"],
                "severity": finding["severity"],
                "rationale": finding["rationale"],
                "policy_reference": finding["policy_reference"],
                "recommendation": finding["recommendation"],
            },
        )


def is_running(contract_id: int) -> bool:
    task = _tasks.get(contract_id)
    return task is not None and not task.done()


def launch(run_id: str, contract_id: int, resume_from: str | None = None) -> None:
    """Schedule analysis on the running event loop (dev/scripts)."""
    loop = asyncio.get_running_loop()
    loop.create_task(
        run_analysis(run_id, contract_id, resume_from=resume_from),
        name=f"analysis-{contract_id}",
    )


async def run_analysis(run_id: str, contract_id: int, resume_from: str | None = None) -> None:
    """Run one contract analysis to completion."""
    existing = _tasks.get(contract_id)
    if existing is not None and not existing.done():
        return

    _cancelled.discard(contract_id)
    bus.reset_run(run_id)
    orch = Orchestrator(run_id, contract_id)
    task = asyncio.current_task()
    if task is not None:
        _tasks[contract_id] = task

    def _done(t: asyncio.Task) -> None:
        _tasks.pop(contract_id, None)
        if contract_id in _cancelled and not t.cancelled():
            _cancelled.discard(contract_id)
        exc = t.exception()
        if exc is not None:
            print(f"[orchestrator] contract {contract_id} failed: {exc!r}")

    if task is not None:
        task.add_done_callback(_done)

    try:
        await orch.run(resume_from=resume_from)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        print(f"[orchestrator] contract {contract_id} error: {exc!r}")
        raise
