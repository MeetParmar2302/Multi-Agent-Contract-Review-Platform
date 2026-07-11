"""Chroma-backed template clause storage + SQLite template metadata."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from functools import lru_cache
from uuid import uuid4

import numpy as np

from ..config import BASE_DIR, settings
from ..rag import store as rag_store
from .models import LoadedTemplate, TemplateClauseRecord, TemplateSummary

_META_DB = BASE_DIR / "data" / "template_meta.db"
_META_SCHEMA = """
CREATE TABLE IF NOT EXISTS template_meta (
    id              TEXT PRIMARY KEY,
    created_at      TEXT NOT NULL,
    name            TEXT NOT NULL,
    contract_type   TEXT NOT NULL,
    filename        TEXT NOT NULL,
    clause_count    INTEGER NOT NULL,
    company_id      INTEGER,
    is_builtin      INTEGER NOT NULL DEFAULT 0,
    centroid_json   TEXT NOT NULL,
    clauses_json    TEXT NOT NULL DEFAULT '[]'
);
"""


class TemplateMetaStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()
        _META_DB.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_META_SCHEMA)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(template_meta)")}
            if "clauses_json" not in cols:
                conn.execute(
                    "ALTER TABLE template_meta ADD COLUMN clauses_json TEXT NOT NULL DEFAULT '[]'"
                )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save_meta(
        self,
        *,
        template_id: str,
        name: str,
        contract_type: str,
        filename: str,
        clause_count: int,
        company_id: int | None,
        is_builtin: bool,
        centroid: np.ndarray | None,
        clauses_json: str = "[]",
    ) -> None:
        centroid_json = json.dumps(centroid.astype(float).tolist()) if centroid is not None else "[]"
        created_at = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO template_meta
                (id, created_at, name, contract_type, filename, clause_count,
                 company_id, is_builtin, centroid_json, clauses_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    template_id,
                    created_at,
                    name,
                    contract_type,
                    filename,
                    clause_count,
                    company_id,
                    1 if is_builtin else 0,
                    centroid_json,
                    clauses_json,
                ),
            )

    def delete_meta(self, template_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM template_meta WHERE id = ?", (template_id,))
            return cur.rowcount > 0

    def get_meta(self, template_id: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute("SELECT * FROM template_meta WHERE id = ?", (template_id,)).fetchone()

    def list_meta(
        self,
        *,
        company_id: int | None = None,
        contract_type: str | None = None,
        builtins_only: bool = False,
        company_custom_only: bool = False,
    ) -> list[sqlite3.Row]:
        q = "SELECT * FROM template_meta WHERE 1=1"
        params: list = []
        if builtins_only:
            q += " AND is_builtin = 1"
        if company_custom_only and company_id is not None:
            q += " AND company_id = ? AND is_builtin = 0"
            params.append(company_id)
        if contract_type:
            q += " AND contract_type = ?"
            params.append(contract_type)
        q += " ORDER BY created_at DESC"
        with self._connect() as conn:
            return conn.execute(q, params).fetchall()

    def count_builtins(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM template_meta WHERE is_builtin = 1").fetchone()
        return int(row["n"]) if row else 0

    def builtin_for_type(self, contract_type: str) -> sqlite3.Row | None:
        rows = self.list_meta(contract_type=contract_type, builtins_only=True)
        return rows[0] if rows else None


def _normalize(vec: np.ndarray) -> np.ndarray | None:
    norm = float(np.linalg.norm(vec))
    if norm == 0.0:
        return None
    return (vec / norm).astype(np.float32)


def _centroid(matrix: np.ndarray | None) -> np.ndarray | None:
    if matrix is None or matrix.size == 0:
        return None
    return _normalize(matrix.mean(axis=0))


class TemplateChromaStore:
    def __init__(self) -> None:
        self.meta = TemplateMetaStore(str(_META_DB))

    def _col(self):
        return rag_store.get_template_collection()

    def save_template(
        self,
        *,
        name: str,
        contract_type: str,
        filename: str,
        clauses: list[TemplateClauseRecord],
        company_id: int | None = None,
        is_builtin: bool = False,
        template_id: str | None = None,
    ) -> LoadedTemplate:
        template_id = template_id or uuid4().hex[:12]
        texts = [c.text for c in clauses if c.text.strip()]
        matrix: np.ndarray | None = None
        if texts:
            try:
                vecs = rag_store.embed(texts)
                matrix = np.asarray(vecs, dtype=np.float32)
            except Exception as exc:
                print(f"[templates] embedding failed for '{name}': {exc}")
        centroid = _centroid(matrix)
        created_at = datetime.now(timezone.utc).isoformat()
        clauses_json = json.dumps(
            [{"heading": c.heading, "text": c.text} for c in clauses],
            ensure_ascii=False,
        )

        # Remove old chroma rows for this template id
        self._delete_chroma_clauses(template_id)

        if matrix is not None:
            col = self._col()
            ids = [f"{template_id}-{i}" for i in range(len(clauses))]
            metadatas = [
                {
                    "template_id": template_id,
                    "contract_type": contract_type,
                    "company_id": company_id if company_id is not None else -1,
                    "is_builtin": is_builtin,
                    "clause_index": i,
                    "heading": (c.heading or "")[:200],
                }
                for i, c in enumerate(clauses)
            ]
            col.add(
                ids=ids,
                documents=[c.text for c in clauses],
                embeddings=matrix.tolist(),
                metadatas=metadatas,
            )

        self.meta.save_meta(
            template_id=template_id,
            name=name,
            contract_type=contract_type,
            filename=filename,
            clause_count=len(clauses),
            company_id=company_id,
            is_builtin=is_builtin,
            centroid=centroid,
            clauses_json=clauses_json,
        )
        return LoadedTemplate(
            id=template_id,
            name=name,
            contract_type=contract_type,
            filename=filename,
            created_at=created_at,
            company_id=company_id,
            is_builtin=is_builtin,
            clauses=clauses,
            matrix=matrix,
            centroid=centroid,
        )

    def _delete_chroma_clauses(self, template_id: str) -> None:
        col = self._col()
        try:
            existing = col.get(where={"template_id": template_id})
            if existing and existing.get("ids"):
                col.delete(ids=existing["ids"])
        except Exception:
            pass

    def delete_template(self, template_id: str, company_id: int | None = None) -> bool:
        row = self.meta.get_meta(template_id)
        if row is None:
            return False
        if company_id is not None and row["is_builtin"]:
            return False
        if company_id is not None and row["company_id"] != company_id:
            return False
        self._delete_chroma_clauses(template_id)
        return self.meta.delete_meta(template_id)

    def load_template(self, template_id: str) -> LoadedTemplate | None:
        row = self.meta.get_meta(template_id)
        if row is None:
            return None
        return self._row_to_loaded(row)

    def _row_to_loaded(self, row: sqlite3.Row) -> LoadedTemplate:
        template_id = row["id"]
        col = self._col()
        raw_centroid = json.loads(row["centroid_json"] or "[]")
        centroid = np.asarray(raw_centroid, dtype=np.float32) if raw_centroid else None
        clauses: list[TemplateClauseRecord] = []
        matrix: np.ndarray | None = None
        try:
            res = col.get(where={"template_id": template_id}, include=["embeddings", "documents", "metadatas"])
            if res and res.get("ids"):
                docs = res.get("documents") or []
                metas = res.get("metadatas") or []
                embs = res.get("embeddings")
                order = sorted(range(len(docs)), key=lambda i: (metas[i] or {}).get("clause_index", i))
                clauses = [
                    TemplateClauseRecord(
                        heading=(metas[i] or {}).get("heading") or None,
                        text=docs[i] or "",
                    )
                    for i in order
                ]
                if embs is not None and len(embs):
                    matrix = np.asarray([embs[i] for i in order], dtype=np.float32)
        except Exception:
            pass
        if not clauses:
            raw = row["clauses_json"] if "clauses_json" in row.keys() else "[]"
            for item in json.loads(raw or "[]"):
                clauses.append(
                    TemplateClauseRecord(
                        heading=item.get("heading") or None,
                        text=item.get("text") or "",
                    )
                )
        return LoadedTemplate(
            id=template_id,
            name=row["name"],
            contract_type=row["contract_type"],
            filename=row["filename"],
            created_at=row["created_at"],
            company_id=row["company_id"],
            is_builtin=bool(row["is_builtin"]),
            clauses=clauses,
            matrix=matrix,
            centroid=centroid,
        )

    def load_all_embedded(
        self,
        *,
        company_id: int | None = None,
        include_builtins: bool = True,
        include_company_custom: bool = True,
    ) -> list[LoadedTemplate]:
        rows = self.meta.list_meta()
        out: list[LoadedTemplate] = []
        for row in rows:
            is_builtin = bool(row["is_builtin"])
            cid = row["company_id"]
            if is_builtin and not include_builtins:
                continue
            if not is_builtin:
                if not include_company_custom:
                    continue
                if company_id is not None and cid != company_id:
                    continue
            loaded = self._row_to_loaded(row)
            if loaded.embedded:
                out.append(loaded)
        return out

    def reembed_all(self) -> int:
        """Re-embed every stored template (builtin + custom) into the active
        embedding model's collection, refreshing chroma vectors and centroids.

        Reads clause text from the meta DB's clauses_json, so it works even when
        the previous collection used a different (incompatible) vector dimension.
        """
        rows = self.meta.list_meta()
        done = 0
        for row in rows:
            raw = row["clauses_json"] if "clauses_json" in row.keys() else "[]"
            items = json.loads(raw or "[]")
            clauses = [
                TemplateClauseRecord(
                    heading=it.get("heading") or None, text=it.get("text") or ""
                )
                for it in items
            ]
            if not clauses:
                continue
            self.save_template(
                name=row["name"],
                contract_type=row["contract_type"],
                filename=row["filename"],
                clauses=clauses,
                company_id=row["company_id"],
                is_builtin=bool(row["is_builtin"]),
                template_id=row["id"],
            )
            done += 1
        return done

    def list_summaries(self, company_id: int | None = None) -> list[TemplateSummary]:
        out: list[TemplateSummary] = []
        seen: set[str] = set()
        for row in self.meta.list_meta(builtins_only=True):
            loaded = self._row_to_loaded(row)
            out.append(loaded.summary())
            seen.add(row["id"])
        if company_id is not None:
            for row in self.meta.list_meta(company_id=company_id, company_custom_only=True):
                if row["id"] in seen:
                    continue
                loaded = self._row_to_loaded(row)
                out.append(loaded.summary())
        return out


@lru_cache(maxsize=1)
def get_template_store() -> TemplateChromaStore:
    return TemplateChromaStore()
