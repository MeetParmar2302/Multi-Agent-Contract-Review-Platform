"""Split extracted Markdown into clauses.

Strategy (deterministic, structure-first):
1. Break the document into paragraph blocks (the extractor emits one logical,
   reflowed paragraph per block, separated by blank lines).
2. Start a new clause at every TOP-LEVEL section marker — ``1.`` / ``1.1`` /
   ``Section 4`` / ``ARTICLE V`` / a real Markdown ``##`` heading. Sub-markers
   such as ``(a)`` / ``(i)`` / ``a.`` are NOT clause boundaries: they belong to
   the section that introduces them, so they stay attached to it.
3. Everything before the first section marker (title + recitals) becomes the
   preamble clause.
4. Any clause that is still very large AND contains several sub-markers (e.g. a
   long "Definitions" section) is sub-split on those sub-markers so it does not
   swallow the whole document.
5. Tiny fragments are merged into the preceding clause.

Fallbacks (rare — only when the document has almost no usable structure):
LLM verbatim segmentation, then a plain paragraph split.
"""
from __future__ import annotations

import re

from ..llm import client as llm
from ..llm import prompts

# A real Markdown heading line.
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")

# TOP-LEVEL clause boundaries only (decimal section numbers, Section/ARTICLE).
# Note: parenthetical / lettered enumerations like "(a)", "(i)", "a." are
# intentionally excluded here — they are sub-items, handled by _SUB_MARKER_RE.
_TOP_SECTION_RE = re.compile(
    r"""^\s{0,3}(
          (?:ARTICLE|Article)\s+(?:[IVXLCDM]+|\d+)\b   # ARTICLE V / Article 5
        | (?:SECTION|Section)\s+\d+(?:\.\d+)*\b         # Section 4 / Section 4.2
        | \d+(?:\.\d+)*\.                               # 1.  1.1  2.3.
    )\s*(?P<rest>.*)$""",
    re.X,
)

# Sub-enumeration markers used only when sub-splitting an oversized clause.
_SUB_MARKER_RE = re.compile(r"^\s*(\([a-zA-Z0-9]{1,4}\)|[a-z]\.|[ivxlcdm]+\.)\s")

MIN_CLAUSE_CHARS = 40
# A clause larger than this that is dominated by sub-markers gets sub-split.
_MAX_CLAUSE_CHARS = 4000
# Below these, the structural split is "too coarse" and we fall back.
_MIN_CLAUSES = 2
_MAX_DOMINANT_FRACTION = 0.6


def split(markdown: str) -> tuple[list[dict], str]:
    """Return (clauses, method) where each clause is {"heading", "text"}."""
    clauses = _structural_split(markdown)
    if _is_sufficient(clauses):
        return clauses, "structural"

    # Fallback to the LLM splitter for documents with little usable structure.
    if llm.available():
        data = llm.complete_json(
            prompts.SPLIT_SYSTEM, prompts.split_prompt(markdown[:24000]), name="split"
        )
        if isinstance(data, dict) and isinstance(data.get("clauses"), list):
            out = []
            for c in data["clauses"]:
                text = (c.get("text") or "").strip()
                if len(text) >= MIN_CLAUSE_CHARS:
                    out.append({"heading": c.get("heading"), "text": text})
            if out:
                return out, "llm"

    # If the structural split at least found multiple clauses, keep it rather
    # than collapsing to paragraphs.
    if len(clauses) >= _MIN_CLAUSES:
        return clauses, "structural"
    return _paragraph_split(markdown), "paragraph"


# --------------------------------------------------------------------------- #
# Structural split                                                            #
# --------------------------------------------------------------------------- #


def _structural_split(markdown: str) -> list[dict]:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", markdown) if b.strip()]
    raw: list[dict] = []
    cur: dict | None = None

    for blk in blocks:
        is_boundary, heading = _classify_block(blk)
        body = _strip_heading(blk)
        if is_boundary or cur is None:
            if cur and cur["parts"]:
                raw.append(cur)
            cur = {"heading": heading, "parts": [body]}
        else:
            cur["parts"].append(body)
    if cur and cur["parts"]:
        raw.append(cur)

    built = []
    for c in raw:
        text = "\n".join(p for p in c["parts"] if p).strip()
        if text:
            built.append({"heading": c["heading"], "text": text})

    built = _subsplit_oversized(built)
    return _merge_small(built)


def _classify_block(block: str) -> tuple[bool, str | None]:
    """Return (is_clause_boundary, heading) for a paragraph block."""
    line = block.lstrip()
    hm = _HEADING_RE.match(line)
    if hm:
        return True, hm.group(1).strip()
    m = _TOP_SECTION_RE.match(line)
    if m:
        rest = m.group("rest").lstrip()
        # Guard against mid-sentence references that happen to start a line,
        # e.g. "Section 4.3 with respect to…". A genuine heading continues with
        # a capital letter, a quote, a digit, or nothing on the line.
        if (not rest) or rest[0].isupper() or rest[0] in "\"'“”(0123456789":
            return True, _short_heading(line)
    return False, None


def _strip_heading(block: str) -> str:
    line = block.lstrip()
    hm = _HEADING_RE.match(line)
    return hm.group(1).strip() if hm else block.strip()


def _short_heading(line: str) -> str:
    """Derive a compact heading like '2. Advertising and Other Benefits.'."""
    m = re.match(
        r"^\s*((?:ARTICLE|Article|SECTION|Section)\s+\S+|[0-9IVXLCivxlc.]+\.?)"
        r"\s+([^.\n]{1,70}\.)",
        line,
    )
    if m:
        return f"{m.group(1)} {m.group(2)}".strip()
    return line.split("\n", 1)[0][:80].strip()


def _subsplit_oversized(clauses: list[dict]) -> list[dict]:
    """Split a long, sub-marker-heavy clause (e.g. a big Definitions section)
    into its individual sub-items so it doesn't dominate the document."""
    total = sum(len(c["text"]) for c in clauses) or 1
    out: list[dict] = []
    for c in clauses:
        text = c["text"]
        if len(text) > _MAX_CLAUSE_CHARS and len(text) / total > 0.25:
            subs = _split_on_sub_markers(text)
            if len(subs) >= 3:
                for s in subs:
                    out.append({"heading": _short_heading(s), "text": s})
                continue
        out.append(c)
    return out


def _split_on_sub_markers(text: str) -> list[str]:
    out: list[str] = []
    cur: list[str] = []
    for ln in text.split("\n"):
        if _SUB_MARKER_RE.match(ln) or _TOP_SECTION_RE.match(ln):
            if cur:
                out.append("\n".join(cur).strip())
            cur = [ln]
        else:
            cur.append(ln)
    if cur:
        out.append("\n".join(cur).strip())
    return [o for o in out if o]


def _merge_small(clauses: list[dict]) -> list[dict]:
    out: list[dict] = []
    for c in clauses:
        if len(c["text"]) < MIN_CLAUSE_CHARS and out:
            out[-1]["text"] = (out[-1]["text"] + "\n" + c["text"]).strip()
            continue
        out.append(c)
    return out


# --------------------------------------------------------------------------- #
# Fallbacks                                                                   #
# --------------------------------------------------------------------------- #


def _paragraph_split(markdown: str) -> list[dict]:
    blocks = re.split(r"\n\s*\n", markdown)
    out = []
    for b in blocks:
        text = b.strip()
        if len(text) >= MIN_CLAUSE_CHARS:
            out.append({"heading": None, "text": text})
    return out or [{"heading": None, "text": markdown.strip()}]


def _is_sufficient(clauses: list[dict]) -> bool:
    if len(clauses) < _MIN_CLAUSES:
        return False
    total = sum(len(c["text"]) for c in clauses) or 1
    biggest = max(len(c["text"]) for c in clauses)
    return biggest / total < _MAX_DOMINANT_FRACTION
