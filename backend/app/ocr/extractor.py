"""Contract extraction to Markdown.

Primary path: a self-hosted dots.ocr server (set DOTS_OCR_URL). dots.ocr is a
vision-language OCR model that returns layout-aware Markdown.

Fallback path (default): a dependency-light local extractor using PyMuPDF for
PDFs and python-docx for Word files. It reconstructs headings from font-size /
bold heuristics so the downstream clause splitter has structure to work with.
"""
from __future__ import annotations

import base64
import re
import unicodedata
from pathlib import Path

import httpx

from ..config import settings

# Section markers that begin a new logical paragraph during PDF reflow. Covers
# top-level numbering ("1.", "1.1", "Section 4", "ARTICLE V") and sub-items
# ("(a)", "(i)", "(1)") so each item starts cleanly on its own line.
_SECTION_MARKER_RE = re.compile(
    r"""^\s{0,3}(
          (?:ARTICLE|Article)\s+(?:[IVXLCDM]+|\d+)\b
        | (?:SECTION|Section)\s+\d+(?:\.\d+)*\b
        | \d+(?:\.\d+)*\.(?=\s)
        | \([a-zA-Z0-9]{1,4}\)
    )""",
    re.X,
)


class ExtractionResult:
    def __init__(self, markdown: str, method: str):
        self.markdown = markdown
        self.method = method


def extract(path: str | Path) -> ExtractionResult:
    path = Path(path)
    if settings.dots_ocr_url:
        try:
            md = _extract_dots_ocr(path)
            if md.strip():
                return ExtractionResult(md, "dots.ocr")
        except Exception:
            # fall through to the local extractor
            pass
    try:
        return ExtractionResult(_extract_local(path), "local-fallback")
    except Exception as e:
        # Surface a clear, user-facing reason instead of a raw stack trace.
        raise ValueError(
            f"Could not read '{path.name}'. The file may be corrupt or password-protected ({e})."
        ) from e


# --------------------------------------------------------------------------- #
# dots.ocr HTTP adapter                                                        #
# --------------------------------------------------------------------------- #


def _extract_dots_ocr(path: Path) -> str:
    """Call a dots.ocr-compatible server.

    Sends the raw document as base64 and asks for layout-aware Markdown. The
    exact wire shape is kept simple/configurable so it can match common
    vLLM/FastAPI deployments of dots.ocr.
    """
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    payload = {
        "model": settings.dots_ocr_model,
        "file_name": path.name,
        "file_base64": data,
        "output_format": "markdown",
        "prompt": "Extract the full document as layout-aware Markdown, preserving "
        "headings and clause numbering.",
    }
    url = settings.dots_ocr_url.rstrip("/") + "/v1/ocr"
    with httpx.Client(timeout=300) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        body = resp.json()
    # Accept a few common response shapes.
    for key in ("markdown", "text", "content", "output"):
        if isinstance(body, dict) and body.get(key):
            return str(body[key])
    if isinstance(body, str):
        return body
    raise ValueError("dots.ocr response did not contain markdown/text")


# --------------------------------------------------------------------------- #
# Local fallback                                                               #
# --------------------------------------------------------------------------- #


def _extract_local(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf_to_markdown(path)
    if suffix in (".docx",):
        return _docx_to_markdown(path)
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore")
    # Last resort: try PDF, then raw bytes as text.
    try:
        return _pdf_to_markdown(path)
    except Exception:
        return path.read_text(encoding="utf-8", errors="ignore")


def _pdf_to_markdown(path: Path) -> str:
    """Reflow a PDF into clean, blank-line-separated logical paragraphs.

    Legal contracts in this corpus are body text in a uniform font; their real
    structure comes from section numbering ("1.", "2.", "(i)") — not font size.
    The old per-line + max-font-size heuristic mis-promoted random wrapped lines
    to headings (a single stray large glyph at a line end was enough), which
    shattered clauses into fragments. Instead we:

    * pick the dominant body font size by character count (robust to outliers);
    * walk lines in reading order and JOIN wrapped lines into one paragraph;
    * start a new paragraph at a section/sub-section marker, a genuinely larger
      heading line, or a clear vertical gap between lines.

    The clause splitter then segments these paragraphs on top-level markers.
    """
    import fitz  # PyMuPDF
    from collections import Counter

    doc = fitz.open(path)

    # Dominant body size, weighted by characters (ignores stray large glyphs).
    size_chars: Counter = Counter()
    for page in doc:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    t = span["text"].strip()
                    if t:
                        size_chars[round(span["size"], 1)] += len(t)
    body_size = size_chars.most_common(1)[0][0] if size_chars else 11.0
    heading_size = body_size + 1.5

    paragraphs: list[str] = []
    buf: list[str] = []
    buf_is_heading = False
    prev_bottom: float | None = None

    def flush() -> None:
        nonlocal buf, buf_is_heading
        if buf:
            text = re.sub(r"[ \t]{2,}", " ", " ".join(buf)).strip()
            if text:
                paragraphs.append(f"## {text}" if buf_is_heading else text)
        buf = []
        buf_is_heading = False

    for page in doc:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                text = "".join(s["text"] for s in spans).strip()
                if not text:
                    continue
                # Dominant size of THIS line by char count (ignore outliers).
                line_sizes: Counter = Counter()
                for s in spans:
                    t = s["text"].strip()
                    if t:
                        line_sizes[round(s["size"], 1)] += len(t)
                dom = line_sizes.most_common(1)[0][0] if line_sizes else body_size

                top, bottom = line["bbox"][1], line["bbox"][3]
                big_gap = prev_bottom is not None and (top - prev_bottom) > 0.8 * (bottom - top)
                is_marker = bool(_SECTION_MARKER_RE.match(text))
                is_heading = dom >= heading_size and len(text) < 100

                if is_marker or is_heading or big_gap:
                    flush()
                    buf = [text]
                    buf_is_heading = is_heading
                else:
                    buf.append(text)
                prev_bottom = bottom
    flush()
    doc.close()
    return _normalize_text("\n\n".join(paragraphs))


def _docx_to_markdown(path: Path) -> str:
    import docx  # python-docx

    document = docx.Document(str(path))
    out: list[str] = []
    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "").lower()
        if style.startswith("heading") or style == "title":
            out.append(f"## {text}")
        else:
            out.append(text)
    return _normalize_text("\n\n".join(out))


# --------------------------------------------------------------------------- #
# helpers                                                                      #
# --------------------------------------------------------------------------- #


_SMART_MAP = {
    "“": '"', "”": '"', "‘": "'", "’": "'",
    "–": "-", "—": "-", " ": " ", "…": "...",
}


def _normalize_text(text: str) -> str:
    """Light normalization: smart punctuation -> ASCII, collapse blank runs.

    Keeps embeddings and display consistent across documents without altering
    the substance of any clause.
    """
    text = unicodedata.normalize("NFKC", text)
    for src, dst in _SMART_MAP.items():
        text = text.replace(src, dst)
    # Collapse 3+ newlines into a single blank line (paragraph separator).
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
