"""Render a Markdown contract into a formatted PDF (reportlab Platypus).

Usage: python make_pdf.py high_risk_contract.md high_risk_contract.pdf
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def build(md_path: str, pdf_path: str) -> None:
    text = Path(md_path).read_text(encoding="utf-8")
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ContractTitle", parent=styles["Title"], fontSize=16, alignment=TA_CENTER,
        spaceAfter=18,
    )
    heading_style = ParagraphStyle(
        "ClauseHeading", parent=styles["Heading2"], fontSize=11.5, spaceBefore=12,
        spaceAfter=4, textColor="#1a2a4a",
    )
    body_style = ParagraphStyle(
        "ClauseBody", parent=styles["Normal"], fontSize=10, leading=15,
        alignment=TA_JUSTIFY, spaceAfter=4,
    )

    doc = SimpleDocTemplate(
        pdf_path, pagesize=letter,
        leftMargin=0.9 * inch, rightMargin=0.9 * inch,
        topMargin=0.9 * inch, bottomMargin=0.9 * inch,
        title="Cloud Services and Technology Licensing Agreement",
    )
    story = []
    para_buf: list[str] = []

    def flush_para() -> None:
        if para_buf:
            joined = " ".join(para_buf).strip()
            if joined:
                story.append(Paragraph(_esc(joined), body_style))
            para_buf.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("# "):
            flush_para()
            story.append(Paragraph(_esc(line[2:].strip()), title_style))
        elif line.startswith("## "):
            flush_para()
            story.append(Paragraph(_esc(line[3:].strip()), heading_style))
        elif not line.strip():
            flush_para()
        else:
            para_buf.append(line.strip())
    flush_para()
    story.append(Spacer(1, 24))
    story.append(Paragraph(
        "_____________________________&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "_____________________________<br/>MegaVendor Inc.&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;Airtel Networks Limited",
        body_style,
    ))

    doc.build(story)


def _esc(s: str) -> str:
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "high_risk_contract.md"
    out = sys.argv[2] if len(sys.argv) > 2 else "high_risk_contract.pdf"
    here = Path(__file__).parent
    build(str(here / src), str(here / out))
    print("wrote", here / out)
