"""Clause-classification accuracy benchmark (rubric #1 evidence).

Runs the labelled CUAD seed clauses through the real ``clause_agent.classify``
and reports how often the predicted label matches the gold label, broken down by
method (``rag+llm`` / ``llm-direct`` / ``rag-only``). This gives a concrete
accuracy number for the "high accuracy" part of the intent/classification
rubric, instead of relying on anecdote.

It is read-only and additive; it never runs or changes the pipeline.

Caveat: the seed clauses are part of the RAG corpus, so this is an *in-corpus*
sanity benchmark (an upper bound on retrieval), not held-out generalisation.
Use ``--shuffle``/``--limit`` to spot-check, and treat the number as "does the
classifier reliably map clause text to the right label", not field accuracy.

Usage (from backend/, with the venv):

    .\.venv\Scripts\python.exe -m app.eval.classify_accuracy            # 40 samples
    .\.venv\Scripts\python.exe -m app.eval.classify_accuracy --all
    .\.venv\Scripts\python.exe -m app.eval.classify_accuracy --limit 60 --md acc.md

With no LLM configured it evaluates the retrieval-only (`rag-only`) path, which
runs fully offline.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

from .. import bootstrap

bootstrap.install()

from ..llm import client as llm
from ..pipeline import clause_agent
from ..rag import cuad
from ..rag import store


def _gold_set(limit: int | None, shuffle: bool) -> list[dict]:
    docs = cuad.seed_documents()  # [{id, label, text}]
    if shuffle:
        # deterministic, seed-free shuffle: sort by a stable hash of the id
        docs = sorted(docs, key=lambda d: hash(d["id"]) & 0xFFFFFFFF)
    if limit:
        docs = docs[:limit]
    return docs


def run(limit: int | None, shuffle: bool) -> dict:
    store.ensure_seeded()
    gold = _gold_set(limit, shuffle)

    total = len(gold)
    correct = 0
    by_method = Counter()
    correct_by_method = Counter()
    misses: list[tuple[str, str, str]] = []  # (gold, predicted, text)

    for d in gold:
        res = clause_agent.classify(d["text"])
        pred = res["label"]
        method = res["method"]
        by_method[method] += 1
        if pred == d["label"]:
            correct += 1
            correct_by_method[method] += 1
        else:
            misses.append((d["label"], pred, d["text"][:80]))

    return {
        "total": total,
        "correct": correct,
        "accuracy": (correct / total) if total else 0.0,
        "by_method": dict(by_method),
        "correct_by_method": dict(correct_by_method),
        "misses": misses,
        "provider": llm.active_provider() if llm.available() else "rag-only (no LLM)",
    }


def build_report(r: dict) -> str:
    lines = []
    out = lines.append
    out("=" * 72)
    out("  CLAUSE CLASSIFICATION ACCURACY  (CUAD seed clauses, in-corpus)")
    out(f"  path: {r['provider']}")
    out("=" * 72)
    out(f"  Accuracy: {r['correct']}/{r['total']} = {r['accuracy'] * 100:.1f}%")
    out("")
    out("  By method:")
    for m, n in r["by_method"].items():
        c = r["correct_by_method"].get(m, 0)
        pct = (c / n * 100) if n else 0.0
        out(f"    {m:<12} {c}/{n}  ({pct:.0f}%)")
    if r["misses"]:
        out("")
        out(f"  Misclassified ({len(r['misses'])}):")
        for goldl, pred, text in r["misses"][:15]:
            out(f"    gold={goldl!r}  pred={pred!r}")
            out(f"        “{text}…”")
        if len(r["misses"]) > 15:
            out(f"    … and {len(r['misses']) - 15} more")
    out("=" * 72)
    out("  Note: seed clauses are in the RAG corpus, so this is an upper-bound")
    out("  sanity benchmark, not held-out accuracy.")
    out("=" * 72)
    return "\n".join(lines)


def build_markdown(r: dict) -> str:
    rows = "\n".join(
        f"| {m} | {r['correct_by_method'].get(m, 0)}/{n} |"
        for m, n in r["by_method"].items()
    )
    return (
        f"# Clause classification accuracy ({r['provider']})\n\n"
        f"**{r['correct']}/{r['total']} = {r['accuracy'] * 100:.1f}%** on the CUAD seed clauses.\n\n"
        f"| Method | Correct |\n|---|---|\n{rows}\n\n"
        f"_In-corpus sanity benchmark (seed clauses are in the RAG store); "
        f"treat as an upper bound, not held-out accuracy._\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Clause classification accuracy benchmark.")
    ap.add_argument("--limit", type=int, default=40, help="number of seed clauses to test (default 40)")
    ap.add_argument("--all", action="store_true", help="test every seed clause")
    ap.add_argument("--shuffle", action="store_true", help="deterministically shuffle before sampling")
    ap.add_argument("--md", metavar="PATH", help="also write a markdown report")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the table")
    args = ap.parse_args()

    r = run(None if args.all else args.limit, args.shuffle)
    if args.json:
        printable = {k: v for k, v in r.items() if k != "misses"}
        printable["misses"] = [{"gold": g, "pred": p} for g, p, _ in r["misses"]]
        print(json.dumps(printable, indent=2))
    else:
        print(build_report(r))
    if args.md:
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write(build_markdown(r))
        print(f"\nMarkdown report written to {args.md}")


if __name__ == "__main__":
    main()
