"""Vector store for CUAD clause retrieval.

Local sentence-transformers embeddings + persistent ChromaDB. We compute
embeddings ourselves (cosine space) and seed the collection from the CUAD seed
corpus on first use.
"""
from __future__ import annotations

import threading

from ..config import settings
from . import cuad

_lock = threading.Lock()
_model = None
_collection = None
_template_collection = None


def get_template_collection():
    """Chroma collection for standard contract template clause embeddings."""
    global _template_collection
    if _template_collection is None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        client = chromadb.PersistentClient(
            path=settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        _template_collection = client.get_or_create_collection(
            name=f"{settings.template_chroma_collection}__{settings.embedding_model_tag}",
            metadata={"hnsw:space": "cosine"},
        )
    return _template_collection


def _get_model():
    global _model
    if _model is None:
        import os

        from .. import bootstrap

        bootstrap.install()  # ensure OS trust store is active before HF download
        # Avoid corrupted XET downloads on some Windows setups.
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(settings.embedding_model)
    return _model


def embed(texts: list[str], *, is_query: bool = False) -> list[list[float]]:
    """Embed texts (normalized for cosine).

    Passages are embedded unprefixed; queries get the model's query-instruction
    prefix (e.g. bge: "Represent this sentence for searching relevant passages:").
    This asymmetry is what instruction-tuned retrievers like bge / e5 are trained
    for, and it materially improves retrieval quality over a bare model.
    """
    prefix = settings.effective_query_prefix if is_query else settings.effective_passage_prefix
    payload = [f"{prefix}{t}" for t in texts] if prefix else texts
    model = _get_model()
    vecs = model.encode(payload, normalize_embeddings=True, convert_to_numpy=True)
    return [v.tolist() for v in vecs]


def embed_query(texts: list[str]) -> list[list[float]]:
    """Embed search queries (applies the query-instruction prefix)."""
    return embed(texts, is_query=True)


def _collection_name() -> str:
    # Separate collections per mode AND per embedding model, so switching either
    # never mixes corpora or mismatched vector dimensions.
    base = "cuad_full" if settings.cuad_full else "cuad_seed"
    return f"{base}__{settings.embedding_model_tag}"


def _get_collection():
    global _collection
    if _collection is None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        client = chromadb.PersistentClient(
            path=settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        _collection = client.get_or_create_collection(
            name=_collection_name(), metadata={"hnsw:space": "cosine"}
        )
    return _collection


def _load_documents() -> tuple[list[dict], str]:
    """Return (docs, source). Tries full CUAD when enabled, else the seed."""
    if settings.cuad_full:
        try:
            from .. import bootstrap

            bootstrap.install()  # TLS trust store for the dataset download
            docs = cuad.load_full_cuad(settings.cuad_dataset)
            if docs:
                return docs, "cuad-full"
        except Exception as e:
            print(f"[rag] full CUAD load failed, falling back to seed: {e}")
    return cuad.seed_documents(), "seed"


def ensure_seeded() -> int:
    """Populate the collection if empty. Ingests the full CUAD dataset (or the
    seed corpus as fallback), embedding and inserting in batches. Returns count."""
    with _lock:
        col = _get_collection()
        if col.count() > 0:
            return col.count()
        docs, source = _load_documents()
        if not docs:
            return 0
        print(f"[rag] seeding '{_collection_name()}' with {len(docs)} docs from {source}…")
        batch = 256
        for start in range(0, len(docs), batch):
            chunk = docs[start : start + batch]
            embeddings = embed([d["text"] for d in chunk])
            col.add(
                ids=[d["id"] for d in chunk],
                documents=[d["text"] for d in chunk],
                embeddings=embeddings,
                metadatas=[{"label": d["label"]} for d in chunk],
            )
        total = col.count()
        print(f"[rag] seeding complete: {total} clauses indexed.")
        return total


def reset_and_reseed() -> int:
    """Drop the current model's CUAD collection and re-embed it from scratch.

    Used by the re-embed script after switching embedding models. Collections
    are model-tagged, so this only affects the active model's collection.
    """
    global _collection
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    with _lock:
        client = chromadb.PersistentClient(
            path=settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        try:
            client.delete_collection(_collection_name())
        except Exception:
            pass
        _collection = None
    return ensure_seeded()


def query(text: str, top_k: int | None = None) -> list[dict]:
    """Return top-k similar CUAD clauses as
    [{"label", "text", "score"}] with score in 0..1 (cosine similarity)."""
    top_k = top_k or settings.rag_top_k
    ensure_seeded()
    col = _get_collection()
    q_emb = embed_query([text])
    res = col.query(query_embeddings=q_emb, n_results=top_k)
    out: list[dict] = []
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    dists = res.get("distances", [[]])[0]
    for doc, meta, dist in zip(docs, metas, dists):
        # cosine distance -> similarity
        score = max(0.0, 1.0 - float(dist))
        out.append({"label": meta.get("label"), "text": doc, "score": score})
    return out
