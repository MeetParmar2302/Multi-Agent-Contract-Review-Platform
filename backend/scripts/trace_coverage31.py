"""Trace Data Protection coverage decision for contract 31."""
import sqlite3
import numpy as np

from app.config import get_settings
from app.templates.chroma_store import get_template_store
from app.templates.clause_match import clause_status, SimBand
from app.templates.coverage import resolve_clause_coverage
from app.templates.llm_confirm import adjudicate_coverage
from app.templates.schemas import UploadClause
from app.rag import store as rag_store

get_settings.cache_clear()
settings = get_settings()

conn = sqlite3.connect("data/app.db")
conn.row_factory = sqlite3.Row
contract = conn.execute(
    "SELECT contract_type FROM contracts WHERE id=31"
).fetchone()
rows = conn.execute(
    "SELECT id, idx, heading, label, text FROM clauses WHERE contract_id=31 ORDER BY idx"
).fetchall()
upload = [
    UploadClause(id=r["id"], text=r["text"], heading=r["heading"], label=r["label"])
    for r in rows
]
vectors = rag_store.embed([u.text for u in upload])
clause_vectors = {u.id: np.asarray(v, dtype=np.float32) for u, v in zip(upload, vectors)}
upload_matrix = np.vstack(list(clause_vectors.values()))

store = get_template_store()
tpl = store.meta.builtin_for_type(contract["contract_type"])
loaded = store.load_template(tpl["id"])

# Find Data Protection template clause
for i, clause in enumerate(loaded.clauses):
    if clause.heading and "data protection" in clause.heading.lower():
        sims = upload_matrix @ loaded.matrix[i]
        best_match = float(np.max(sims))
        best_idx = int(np.argmax(sims))
        band = clause_status(best_match)
        best = upload[best_idx]
        print("=== Data Protection trace ===")
        print(f"best_sim={best_match:.3f} band={band}")
        print(f"best upload: id={best.id} {best.heading} label={best.label}")
        print(f"upload text: {best.text[:300]}")
        print(f"LLM_PRIMARY={settings.llm_primary} ollama={settings.ollama}")
        print(f"template_llm_confirm={settings.template_llm_confirm}")
        from app.llm import client as llm

        print(f"llm.available()={llm.available()} active={llm.active_provider()}")
        llm_out = adjudicate_coverage(
            clause.heading, clause.text, best.heading, best.text, best.label
        )
        print(f"LLM raw result: {llm_out}")
        decision = resolve_clause_coverage(
            best_sim=best_match,
            template_heading=clause.heading,
            template_text=clause.text,
            upload_clauses=upload,
            best_upload_idx=best_idx,
        )
        print(f"final decision: {decision}")
        break
