"""One-shot re-embed: rebuild the CUAD vector store and all templates with the
currently configured embedding model.

Run this after changing `embedding_model` (e.g. to BAAI/bge-large-en-v1.5):

    cd backend
    python reembed.py

Collections are model-tagged, so this is safe to re-run and never corrupts a
collection built with a different model. The first run downloads the model
(bge-large is ~1.3 GB) and re-embeds the full CUAD corpus, which takes a while.
"""
from __future__ import annotations

import time


def main() -> None:
    from app import bootstrap

    bootstrap.install()  # OS trust store, telemetry muting

    from app.config import settings
    from app.rag import store
    from app.templates.chroma_store import get_template_store

    print(f"Embedding model : {settings.embedding_model}")
    print(f"Collection tag  : {settings.embedding_model_tag}")
    qp = settings.effective_query_prefix or "(none)"
    pp = settings.effective_passage_prefix or "(none)"
    print(f"Query prefix    : {qp!r}")
    print(f"Passage prefix  : {pp!r}")

    # Quick dimension probe.
    dim = len(store.embed(["dimension probe"])[0])
    print(f"Vector dimension: {dim}\n")

    t0 = time.time()
    print("[1/2] Rebuilding CUAD vector store…")
    n = store.reset_and_reseed()
    print(f"      CUAD: {n} clauses indexed in {time.time() - t0:.1f}s\n")

    t1 = time.time()
    print("[2/2] Re-embedding templates…")
    tstore = get_template_store()
    # Ensure builtins exist, then refresh every template's vectors/centroid.
    from app.templates import seed_builtin_templates

    seed_builtin_templates()
    m = tstore.reembed_all()
    print(f"      Templates: {m} re-embedded in {time.time() - t1:.1f}s\n")

    print(f"Done in {time.time() - t0:.1f}s. New collections are live.")


if __name__ == "__main__":
    main()
